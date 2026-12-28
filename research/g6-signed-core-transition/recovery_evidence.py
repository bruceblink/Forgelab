"""Read-only, research-only evidence for a single lost-response transition.

No returned value authorizes a checkpoint or Git update. The supplied historical
verification time is an assertion to be independently reviewed, not proof of
when the receipt was accepted or when a merge took place.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys

from replay_store import outside
import transition_store as transitions
import verify as v


def _open(root, path):
    path = outside(root, path)
    v.require(path.is_file(), "missing snapshot")
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True,
                         isolation_level=None, timeout=1)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        return db
    except BaseException:
        db.close()
        raise


def _rows(db):
    v.require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
              "database integrity check failed")
    schema = db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema "
                        "WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    expected_schema = sorted([
        ("table", "state", "state", transitions.SCHEMA[0]),
        ("table", "transitions", "transitions", transitions.SCHEMA[1]),
        ("index", "one_prepared", "transitions", transitions.SCHEMA[2]),
    ], key=lambda row: row[1])
    v.require(schema == expected_schema, "unexpected ledger schema")
    state = db.execute("SELECT id,repository,key_sha256,current_base,next_sequence "
                       "FROM state ORDER BY id").fetchall()
    rows = db.execute("SELECT sequence,receipt_sha256,status,base,candidate,candidate_tree,"
                      "new_manifest_sha256,review_id,actual_main FROM transitions "
                      "ORDER BY sequence").fetchall()
    v.require(len(state) == 1 and state[0][0] == 1, "invalid ledger state")
    for index, row in enumerate(rows):
        seq, _, status, base, _, _, _, _, actual = row
        v.require(type(seq) is int and seq > 0, "invalid ledger sequence")
        if index:
            previous = rows[index-1]
            v.require(seq == previous[0] + 1 and previous[2] == "FINALIZED"
                      and base == previous[8], "invalid ledger history")
        v.require((status == "FINALIZED" and actual is not None) or
                  (status == "PREPARED" and actual is None and index == len(rows)-1),
                  "invalid ledger transition")
    if rows:
        last = rows[-1]
        expected = (last[3], last[0]) if last[2] == "PREPARED" else (last[8], last[0]+1)
        v.require((state[0][3], state[0][4]) == expected, "ledger state differs from history")
    return state[0], rows


def _file_id(path):
    info = path.stat()
    return info.st_dev, info.st_ino


def inspect(root, old_snapshot, current_db, old_anchor, *, candidate, encoded,
            signature, public, trust, asserted_time):
    """Compare one transition against an externally trusted old snapshot.

    All trust inputs, including candidate, old anchor and asserted time, are
    supplied independently. The asserted time is not authenticated here.
    SQLite snapshots are held in read transactions until the report is built.
    """
    anchor = transitions._anchor(old_anchor)
    oldpath, newpath = outside(root, old_snapshot), outside(root, current_db)
    v.require(oldpath != newpath and oldpath.is_file() and newpath.is_file()
              and not oldpath.samefile(newpath), "distinct existing snapshots required")
    file_ids = (_file_id(oldpath), _file_id(newpath))
    main_before = transitions.main(root)
    old = _open(root, oldpath)
    try:
        current = _open(root, newpath)
        try:
            old_checkpoint = transitions._ledger_checkpoint(old)
            v.require(old_checkpoint == anchor, "old checkpoint mismatch")
            oldstate, oldrows = _rows(old)
            new_checkpoint = transitions._ledger_checkpoint(current)
            newstate, newrows = _rows(current)
            expected_state = (1, trust["repository"], trust["key_sha256"],
                              trust["current_base"], trust["next_sequence"])
            v.require(oldstate == expected_state, "external trust does not match snapshot")
            v.require(type(asserted_time) is int, "asserted historical time required")
            key = public if hasattr(public, "read_bytes") else Path(public)
            result = v.verify(root, candidate, encoded, signature, key, trust,
                              asserted_time)
            base, seq, receipt = trust["current_base"], trust["next_sequence"], v.sha(encoded)
            v.require(transitions.parent(root, candidate) == base, "single-parent candidate required")
            prepared = (seq, receipt, "PREPARED", base, candidate, result["candidate_tree"],
                        result["new_manifest_sha256"], trust["review_id"], None)
            pending = [row for row in oldrows if row[2] == "PREPARED"]
            if not pending:
                v.require(newstate == oldstate and newrows == oldrows + [prepared],
                          "not a single prepare transition")
                v.require(main_before == base, "main differs from prepared base")
                case = "PREPARED"
                actual_main = None
            else:
                v.require(pending == [prepared] and oldrows[-1] == prepared,
                          "old pending record differs from external evidence")
                v.require(main_before != base and transitions.parent(root, main_before) == base,
                          "actual main parent mismatch")
                actual_tree, actual_rows = v.tree(root, main_before)
                v.require(actual_tree == result["candidate_tree"] and
                          v.core_manifest(root, actual_rows) == result["new_manifest_sha256"],
                          "actual main tree or manifest mismatch")
                finalized = prepared[:2] + ("FINALIZED",) + prepared[3:8] + (main_before,)
                expected_new_state = oldstate[:3] + (main_before, seq + 1)
                v.require(newstate == expected_new_state and newrows == oldrows[:-1] + [finalized],
                          "not a single finalize transition")
                case = "FINALIZED"
                actual_main = main_before
            v.require(transitions.main(root) == main_before, "main changed during inspection")
            # Read the live ledger on a second connection while the first read
            # transaction remains open. This is a detection check, not a lock
            # on the Git ref or an independently authenticated observation.
            for path, expected, expected_rows, label in (
                (oldpath, old_checkpoint, (oldstate, oldrows), "old snapshot"),
                (newpath, new_checkpoint, (newstate, newrows), "ledger"),
            ):
                fresh = _open(root, path)
                try:
                    v.require(_rows(fresh) == expected_rows, label + " changed during inspection")
                    v.require(transitions._ledger_checkpoint(fresh) == expected,
                              label + " changed during inspection")
                finally:
                    fresh.close()
            v.require(transitions.main(root) == main_before, "main changed during inspection")
            v.require((_file_id(oldpath), _file_id(newpath)) == file_ids,
                      "snapshot file replaced during inspection")
            return {"status": "RESEARCH_MANUAL_REVIEW_ONLY", "case": case,
                    "old_checkpoint": old_checkpoint, "observed_checkpoint": new_checkpoint,
                    "receipt_sha256": receipt, "candidate": candidate, "base": base,
                    "repository": trust["repository"], "key_sha256": trust["key_sha256"],
                    "review_id": trust["review_id"], "sequence": seq,
                    "allowed_paths": sorted(trust["allowed_paths"]),
                    "candidate_tree": result["candidate_tree"],
                    "new_manifest_sha256": result["new_manifest_sha256"],
                    "actual_main": actual_main, "asserted_historical_time": asserted_time,
                    "limitations": "Historical event time, independent approval, Git ref authority, "
                                   "and checkpoint update are not authenticated or authorized. "
                                   "Snapshot and reference observations cannot rule out transient changes."}
        finally:
            current.close()
    finally:
        old.close()


def _bounded(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        v.require(stat.S_ISREG(info.st_mode), "input must be a regular file")
        v.require(info.st_size <= limit, "input exceeds size limit")
        data = source.read(limit + 1)
    v.require(len(data) <= limit, "input exceeds size limit")
    return data


def _trust(data):
    record = json.loads(data, object_pairs_hook=v.unique)
    required = {"repository", "key_sha256", "current_base", "next_sequence",
                "review_id", "allowed_paths"}
    v.require(type(record) is dict and set(record) == required, "trust schema")
    repository = record["repository"]
    v.require(type(repository) is str and len(repository) <= 200 and
              re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository),
              "invalid repository")
    v.require(type(record["key_sha256"]) is str and
              re.fullmatch(r"[0-9a-f]{64}", record["key_sha256"]), "invalid trust key digest")
    v.require(type(record["current_base"]) is str and
              v.OID.fullmatch(record["current_base"]), "invalid trusted base")
    sequence = record["next_sequence"]
    v.require(type(sequence) is int and 0 < sequence < 2**63-1, "invalid sequence")
    review = record["review_id"]
    v.require(type(review) is str and 0 < len(review) <= 256 and
              all(32 <= ord(char) < 127 for char in review), "invalid review identity")
    paths = record["allowed_paths"]
    v.require(type(paths) is list and 0 < len(paths) <= 1024 and
              all(type(path) is str and 0 < len(path.encode("utf-8")) <= 4096
                  for path in paths), "invalid allowed paths")
    for path in paths:
        v.safe_path(path)
    v.require(len(set(paths)) == len(paths), "duplicate allowed path")
    return record


class _KeySnapshot:
    def __init__(self, contents):
        self.contents = contents

    def read_bytes(self):
        return self.contents


def _require_git_version():
    output = subprocess.check_output(["git", "--version"], stderr=subprocess.PIPE,
                                     timeout=10)
    match = re.fullmatch(rb"git version ([0-9]+)\.([0-9]+)\.([0-9]+)\n?", output)
    v.require(match is not None, "unsupported or unrecognized Git version")
    version = tuple(int(part) for part in match.groups())
    v.require(version >= (2, 56, 1), "Git 2.56.1 or newer required")
    return ".".join(str(part) for part in version)


def _error_detail(exc):
    return json.dumps(str(exc), ensure_ascii=True)[1:-1][:512]


def _cli(argv=None):
    parser = argparse.ArgumentParser(description="Offline research evidence; output does not grant approval.")
    for name in ("root", "old-snapshot", "current-db", "old-anchor", "candidate",
                 "receipt", "signature", "public-key", "trust", "asserted-time"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    try:
        # Git object and ref lookups must use the explicitly selected repository
        # and must never trigger a partial-clone network fetch. This affects only
        # this CLI process; callers of the import API keep control of their env.
        for name in tuple(os.environ):
            if name.startswith("GIT_"):
                del os.environ[name]
        os.environ.update({"GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0",
                           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        git_version = _require_git_version()
        trust = _trust(_bounded(outside(args.root, args.trust), 65536))
        encoded = _bounded(args.receipt, 1024 * 1024)
        signature = _bounded(args.signature, 64)
        v.require(len(signature) == 64, "invalid signature size")
        public = _KeySnapshot(_bounded(args.public_key, 4096))
        v.require(v.OID.fullmatch(args.candidate), "invalid candidate")
        transitions._anchor(args.old_anchor)
        v.require(re.fullmatch(r"[1-9][0-9]{0,18}", args.asserted_time),
                  "invalid asserted time")
        report = inspect(args.root, args.old_snapshot, args.current_db, args.old_anchor,
                         candidate=args.candidate, encoded=encoded, signature=signature,
                         public=public, trust=trust, asserted_time=int(args.asserted_time))
        report["limitations"] += (" Trust, checkpoint and local repository provenance are "
                                  "external inputs, not independently authenticated. "
                                  "SQLite WAL may access or create sidecar files; signature "
                                  "verification uses temporary files.")
        report["git_version"] = git_version
        print(json.dumps(report, ensure_ascii=True, sort_keys=True))
        return 0
    except Exception as exc:
        print("recovery evidence rejected: " + _error_detail(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_cli())
