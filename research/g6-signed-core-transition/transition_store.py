"""Research-only prepare/reconcile protocol for a single-commit Rebase Merge.

A trusted caller owns both the external database and the observed Git repository.
The implementation never writes Git references or supplies merge authorization.
"""
import os
import re
import time

from replay_store import connect, outside
import verify as v

MAIN = "refs/heads/main"
SCHEMA = (
    "CREATE TABLE state (id INTEGER PRIMARY KEY CHECK(id=1), repository TEXT NOT NULL, "
    "key_sha256 TEXT NOT NULL, current_base TEXT NOT NULL, "
    "next_sequence INTEGER NOT NULL CHECK(next_sequence>0))",
    "CREATE TABLE transitions (sequence INTEGER PRIMARY KEY, receipt_sha256 TEXT UNIQUE NOT NULL, "
    "status TEXT NOT NULL CHECK(status IN ('PREPARED','FINALIZED')), base TEXT NOT NULL, "
    "candidate TEXT NOT NULL, candidate_tree TEXT NOT NULL, new_manifest_sha256 TEXT NOT NULL, "
    "review_id TEXT NOT NULL, actual_main TEXT, "
    "CHECK((status='PREPARED' AND actual_main IS NULL) OR "
    "(status='FINALIZED' AND actual_main IS NOT NULL)))",
    "CREATE UNIQUE INDEX one_prepared ON transitions(status) WHERE status='PREPARED'",
)


def main(root):
    oid = v.git(root, "show-ref", "--verify", "--hash", MAIN).strip().decode()
    v.require(v.OID.fullmatch(oid), "invalid main ref")
    return oid


def parent(root, commit):
    return v.git(root, "show", "-s", "--format=%P", commit).strip().decode()


def initialize(root, database, trust):
    """Provision only against the observed exact main; never reset a ledger."""
    path = outside(root, database)
    v.require(type(trust["next_sequence"]) is int and 0 < trust["next_sequence"] < 2**63-1,
              "invalid initial sequence")
    v.require(main(root) == trust["current_base"], "main differs from trusted base")
    v.tree(root, trust["current_base"])
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            db.execute(statement)
        db.execute("INSERT INTO state VALUES (1,?,?,?,?)",
                   (trust["repository"], trust["key_sha256"], trust["current_base"],
                    trust["next_sequence"]))
        db.commit()
    finally:
        db.close()


def _ledger_checkpoint(db):
    """Hash a deterministic logical snapshot, including pending reservations."""
    states = db.execute(
        "SELECT id,repository,key_sha256,current_base,next_sequence FROM state ORDER BY id"
    ).fetchall()
    records = db.execute(
        "SELECT sequence,receipt_sha256,status,base,candidate,candidate_tree,"
        "new_manifest_sha256,review_id,actual_main FROM transitions ORDER BY sequence"
    ).fetchall()
    v.require(len(states) == 1 and states[0][0] == 1, "invalid ledger state")
    return v.sha(v.canonical({
        "format": "forgelab-research-transition-checkpoint-v1",
        "state": states[0], "transitions": records,
    }))


def checkpoint(root, database):
    """Read a consistent logical snapshot; does not authenticate or approve it."""
    db = connect(outside(root, database))
    try:
        db.execute("BEGIN")
        return _ledger_checkpoint(db)
    finally:
        db.close()


def _anchor(anchor):
    v.require(isinstance(anchor, str) and re.fullmatch(r"[0-9a-f]{64}", anchor),
              "trusted checkpoint required")
    return anchor


def _verify_anchor(db, anchor):
    if anchor is not None:
        v.require(_ledger_checkpoint(db) == anchor, "trusted checkpoint mismatch")


def _result(db, result, anchor):
    if anchor is not None:
        result["checkpoint"] = _ledger_checkpoint(db)
    return result


def prepare_anchored(root, database, candidate, encoded, signature, public, approval,
                     anchor, clock=time.time):
    """Require a checkpoint already trusted by an independent caller."""
    return prepare(root, database, candidate, encoded, signature, public, approval, clock,
                   _expected_checkpoint=_anchor(anchor))


def finalize_anchored(root, database, receipt_sha256, anchor):
    return finalize(root, database, receipt_sha256, _expected_checkpoint=_anchor(anchor))


def prepare(root, database, candidate, encoded, signature, public, approval, clock=time.time,
            *, _expected_checkpoint=None):
    """Persist one externally reviewed, signed candidate; do not advance main."""
    db = connect(outside(root, database))
    try:
        db.execute("BEGIN IMMEDIATE")
        _verify_anchor(db, _expected_checkpoint)
        repository, key, base, sequence = db.execute(
            "SELECT repository,key_sha256,current_base,next_sequence FROM state WHERE id=1"
        ).fetchone()
        v.require(type(sequence) is int and 0 < sequence < 2**63-1, "sequence exhausted")
        v.require(not db.execute("SELECT 1 FROM transitions WHERE status='PREPARED'").fetchone(),
                  "transition already prepared")
        v.require(main(root) == base, "main differs from trusted base")
        trust = {"repository": repository, "key_sha256": key, "current_base": base,
                 "next_sequence": sequence, "review_id": approval["review_id"],
                 "allowed_paths": approval["allowed_paths"]}
        result = v.verify(root, candidate, encoded, signature, public, trust, int(clock()))
        v.require(parent(root, candidate) == base, "single-parent candidate required")
        digest = v.sha(encoded)
        db.execute(
            "INSERT INTO transitions VALUES (?,?,'PREPARED',?,?,?,?,?,NULL)",
            (sequence, digest, base, candidate, result["candidate_tree"],
             result["new_manifest_sha256"], trust["review_id"]))
        v.require(main(root) == base, "main differs during prepare")
        result = _result(db, {"status": "RESEARCH_PREPARED_ONLY", "receipt_sha256": digest,
                              "base": base, "candidate_tree": result["candidate_tree"],
                              "sequence": sequence}, _expected_checkpoint)
        db.commit()
        return result
    finally:
        db.close()


def finalize(root, database, receipt_sha256, *, _expected_checkpoint=None):
    """Observe a normal external merge, then durably advance to its actual OID.

    This checks a single exact Git parent and complete approved tree; it is not
    a trusted GitHub merge API receipt and cannot prove when the merge occurred.
    No blind re-signing or automatic state reset is possible.
    """
    db = connect(outside(root, database))
    try:
        db.execute("BEGIN IMMEDIATE")
        _verify_anchor(db, _expected_checkpoint)
        base, next_sequence = db.execute(
            "SELECT current_base,next_sequence FROM state WHERE id=1"
        ).fetchone()
        record = db.execute(
            "SELECT sequence,status,base,candidate_tree,new_manifest_sha256,actual_main "
            "FROM transitions WHERE receipt_sha256=?", (receipt_sha256,)
        ).fetchone()
        v.require(record is not None, "unknown receipt")
        sequence, status, prepared_base, tree_oid, manifest, actual = record
        observed = main(root)
        if status == "FINALIZED":
            v.require(next_sequence == sequence+1 and base == actual, "stale receipt")
            v.require(not db.execute("SELECT 1 FROM transitions WHERE status='PREPARED'").fetchone(),
                      "stale receipt")
            v.require(observed == actual, "main differs from finalized state")
            return _result(db, {"status": "RESEARCH_ALREADY_FINALIZED", "actual_main": actual},
                           _expected_checkpoint)
        v.require(status == "PREPARED" and sequence == next_sequence and base == prepared_base,
                  "prepared state mismatch")
        if observed == base:
            return _result(db, {"status": "RESEARCH_WAITING_FOR_MERGE", "base": base},
                           _expected_checkpoint)
        v.require(parent(root, observed) == base, "actual main parent mismatch")
        actual_tree, rows = v.tree(root, observed)
        v.require(actual_tree == tree_oid, "actual main tree mismatch")
        v.require(v.core_manifest(root, rows) == manifest, "actual main manifest mismatch")
        changed = db.execute(
            "UPDATE transitions SET status='FINALIZED',actual_main=? "
            "WHERE sequence=? AND status='PREPARED'", (observed, sequence))
        v.require(changed.rowcount == 1, "prepared record changed")
        changed = db.execute("UPDATE state SET current_base=?,next_sequence=? WHERE id=1 "
                             "AND current_base=? AND next_sequence=?",
                             (observed, sequence+1, base, sequence))
        v.require(changed.rowcount == 1, "trusted state changed")
        v.require(main(root) == observed, "main differs during finalize")
        result = _result(db, {"status": "RESEARCH_FINALIZED_ONLY", "actual_main": observed,
                              "receipt_sha256": receipt_sha256, "next_sequence": sequence+1},
                         _expected_checkpoint)
        db.commit()
        return result
    finally:
        db.close()
