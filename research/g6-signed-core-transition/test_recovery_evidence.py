"""Read-only lost-response evidence tests using real Git, SQLite and test keys."""
from contextlib import closing
from pathlib import Path
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

import recovery_evidence as evidence
import test_transition_store as previous
import test_verify as fixture
import transition_store as store
import verify as verifier


class RecoveryEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.t = previous.TransitionStoreTests("test_prepare_does_not_advance_ref_or_state")
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.root, self.db = self.t.root, self.t.db
        self.old = Path(self.t.f.tmp.name) / "old.db"
        self.anchor = store.checkpoint(self.root, self.db)
        self.snapshot()
        self.signature = self.t.f.sign(self.t.payload)

    def snapshot(self):
        with closing(sqlite3.connect(self.db)) as source, source, \
                closing(sqlite3.connect(self.old)) as target, target:
            source.backup(target)

    def inspect(self, **overrides):
        args = dict(root=self.root, old_snapshot=self.old, current_db=self.db,
                    old_anchor=self.anchor, candidate=self.t.f.candidate,
                    encoded=self.t.payload, signature=self.signature,
                    public=self.t.f.public, trust=self.t.f.trust,
                    asserted_time=fixture.NOW)
        args.update(overrides)
        return evidence.inspect(**args)

    def prepared(self):
        store.prepare_anchored(self.root, self.db, self.t.f.candidate, self.t.payload,
                               self.signature, self.t.f.public, self.t.approval,
                               self.anchor, clock=lambda: fixture.NOW)

    def test_prepared_evidence_is_read_only(self):
        self.prepared()
        before = (self.old.read_bytes(), self.db.read_bytes(), self.t.f.git("rev-parse", "main"))
        report = self.inspect()
        self.assertEqual(report["case"], "PREPARED")
        self.assertEqual(report["status"], "RESEARCH_MANUAL_REVIEW_ONLY")
        self.assertIn("not authenticated", report["limitations"])
        self.assertEqual(report["repository"], self.t.f.trust["repository"])
        self.assertEqual(report["review_id"], self.t.f.trust["review_id"])
        self.assertEqual(report["allowed_paths"], sorted(self.t.f.trust["allowed_paths"]))
        self.assertEqual(report["candidate_tree"], self.t.f.payload["transition"]["candidate_tree"])
        self.assertEqual(report["new_manifest_sha256"], self.t.f.payload["transition"]["new_manifest_sha256"])
        self.assertNotEqual(report["old_checkpoint"], report["observed_checkpoint"])
        self.assertEqual(before, (self.old.read_bytes(), self.db.read_bytes(),
                                  self.t.f.git("rev-parse", "main")))

    def test_finalized_evidence_for_rebased_commit(self):
        self.prepared()
        self.anchor = store.checkpoint(self.root, self.db)
        self.snapshot()
        actual = self.t.actual_rebase()
        self.t.move(actual)
        store.finalize_anchored(self.root, self.db, self.t.digest, self.anchor)
        before = (self.old.read_bytes(), self.db.read_bytes())
        report = self.inspect()
        self.assertEqual((report["case"], report["actual_main"]), ("FINALIZED", actual))
        self.assertEqual(before, (self.old.read_bytes(), self.db.read_bytes()))

    def test_invalid_or_missing_external_evidence_rejected(self):
        self.prepared()
        for changes in (
            {"old_anchor": "0" * 64}, {"old_anchor": None},
            {"signature": b"\0" * 64}, {"encoded": b"{}"},
            {"asserted_time": fixture.NOW + 100}, {"asserted_time": None},
            {"old_snapshot": self.db}, {"old_snapshot": self.old.with_name("missing")},
            {"trust": dict(self.t.f.trust, repository="other")},
            {"trust": dict(self.t.f.trust, key_sha256="0" * 64)},
            {"trust": dict(self.t.f.trust, review_id="other")},
            {"trust": dict(self.t.f.trust, allowed_paths=["scripts/check.py"])},
        ):
            with self.subTest(changes=changes), self.assertRaises((ValueError, OSError)):
                self.inspect(**changes)

    def test_no_change_or_multiple_steps_rejected(self):
        with self.assertRaisesRegex(ValueError, "single prepare"):
            self.inspect()
        self.prepared()
        actual = self.t.actual_rebase()
        self.t.move(actual)
        prepared_anchor = store.checkpoint(self.root, self.db)
        store.finalize_anchored(self.root, self.db, self.t.digest, prepared_anchor)
        with self.assertRaisesRegex(ValueError, "single prepare"):
            self.inspect()

    def test_modified_pending_history_rejected(self):
        self.prepared()
        self.anchor = store.checkpoint(self.root, self.db)
        self.snapshot()
        actual = self.t.actual_rebase()
        self.t.move(actual)
        store.finalize_anchored(self.root, self.db, self.t.digest, self.anchor)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE transitions SET review_id='tampered'")
        with self.assertRaisesRegex(ValueError, "single finalize"):
            self.inspect()

    def test_wrong_main_rejected(self):
        self.prepared()
        self.t.move(self.t.f.candidate)
        with self.assertRaisesRegex(ValueError, "prepared base"):
            self.inspect()

    def test_main_changes_while_reading_rejected(self):
        self.prepared()
        real_main = store.main
        values = iter([self.t.f.base, self.t.f.candidate])
        with patch.object(store, "main", side_effect=lambda root: next(values)):
            with self.assertRaisesRegex(ValueError, "main changed"):
                self.inspect()
        self.assertEqual(real_main(self.root), self.t.f.base)

    def test_wal_concurrent_commit_detected(self):
        self.prepared()
        with closing(sqlite3.connect(self.db)) as db, db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        original = verifier.verify

        def mutate_during_verify(*args, **kwargs):
            with closing(sqlite3.connect(self.db)) as db, db:
                db.execute("UPDATE transitions SET review_id='concurrent'")
            return original(*args, **kwargs)

        with patch.object(verifier, "verify", side_effect=mutate_during_verify):
            with self.assertRaisesRegex(ValueError, "ledger changed"):
                self.inspect()

    def test_wal_old_snapshot_concurrent_commit_detected(self):
        self.prepared()
        with closing(sqlite3.connect(self.old)) as db, db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        original = verifier.verify

        def mutate_during_verify(*args, **kwargs):
            with closing(sqlite3.connect(self.old)) as db, db:
                db.execute("UPDATE state SET next_sequence=99")
            return original(*args, **kwargs)

        with patch.object(verifier, "verify", side_effect=mutate_during_verify):
            with self.assertRaisesRegex(ValueError, "old snapshot changed"):
                self.inspect()

    def test_wal_concurrent_schema_change_detected_in_both_snapshots(self):
        self.prepared()
        for path in (self.old, self.db):
            with self.subTest(snapshot=path.name):
                with closing(sqlite3.connect(path)) as db, db:
                    self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
                original = verifier.verify

                def drop_index_during_verify(*args, **kwargs):
                    with closing(sqlite3.connect(path)) as db, db:
                        db.execute("DROP INDEX one_prepared")
                    return original(*args, **kwargs)

                with patch.object(verifier, "verify", side_effect=drop_index_during_verify):
                    with self.assertRaisesRegex(ValueError, "unexpected ledger schema"):
                        self.inspect()
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute(store.SCHEMA[2])

    def test_finalized_wrong_main_parent_or_tree_rejected(self):
        self.prepared()
        self.anchor = store.checkpoint(self.root, self.db)
        self.snapshot()
        actual = self.t.actual_rebase()
        self.t.move(actual)
        store.finalize_anchored(self.root, self.db, self.t.digest, self.anchor)
        self.t.f.git("update-ref", "refs/heads/main", self.t.f.base, actual)
        with self.assertRaisesRegex(ValueError, "parent mismatch"):
            self.inspect()

    def test_sqlite_connections_are_read_only(self):
        db = evidence._open(self.root, self.db)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("UPDATE state SET next_sequence=2")
        finally:
            db.close()

    def test_open_closes_connection_when_initialization_fails(self):
        for statement in ("PRAGMA query_only=ON", "BEGIN"):
            with self.subTest(statement=statement):
                real = sqlite3.connect(self.db, isolation_level=None)
                self.addCleanup(real.close)

                class FailingConnection:
                    closed = False

                    def execute(self, sql):
                        if sql == statement:
                            raise sqlite3.OperationalError("synthetic initialization failure")
                        return real.execute(sql)

                    def close(self):
                        self.closed = True
                        real.close()

                connection = FailingConnection()
                with patch.object(evidence.sqlite3, "connect", return_value=connection):
                    with self.assertRaisesRegex(sqlite3.OperationalError, "synthetic initialization failure"):
                        evidence._open(self.root, self.db)
                self.assertTrue(connection.closed)
                with self.assertRaises(sqlite3.ProgrammingError):
                    real.execute("SELECT 1")

    def test_schema_tampering_rejected_even_if_rows_match(self):
        self.prepared()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DROP INDEX one_prepared")
        with self.assertRaisesRegex(ValueError, "unexpected ledger schema"):
            self.inspect()

    def test_same_content_file_replacement_detected(self):
        self.prepared()
        original = verifier.verify

        def replace_during_verify(*args, **kwargs):
            replacement = self.db.with_name("replacement.db")
            shutil.copyfile(self.db, replacement)
            os.replace(replacement, self.db)
            return original(*args, **kwargs)

        with patch.object(verifier, "verify", side_effect=replace_during_verify):
            with self.assertRaisesRegex(ValueError, "snapshot file replaced"):
                self.inspect()

    def cli_inputs(self):
        directory = Path(self.t.f.tmp.name)
        trust = directory / "trust.json"
        receipt = directory / "receipt.json"
        signature = directory / "receipt.sig"
        trust.write_text(json.dumps(self.t.f.trust), encoding="utf-8")
        receipt.write_bytes(self.t.payload)
        signature.write_bytes(self.signature)
        return {"root": str(self.root), "old-snapshot": str(self.old),
                "current-db": str(self.db), "old-anchor": self.anchor,
                "candidate": self.t.f.candidate, "receipt": str(receipt),
                "signature": str(signature), "public-key": str(self.t.f.public),
                "trust": str(trust), "asserted-time": str(fixture.NOW)}

    def run_cli(self, inputs, env=None):
        args = [sys.executable, "-B", str(Path(evidence.__file__).resolve())]
        for name, value in inputs.items():
            args.extend(("--" + name, value))
        return subprocess.run(args, capture_output=True, text=True, timeout=30, env=env)

    def test_cli_reports_prepared_without_mutation(self):
        self.prepared()
        inputs = self.cli_inputs()
        before = (self.old.read_bytes(), self.db.read_bytes(), self.t.f.git("rev-parse", "main"))
        env = dict(os.environ, GIT_DIR="/invalid", GIT_CONFIG_COUNT="invalid")
        result = self.run_cli(inputs, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["case"]),
                         ("RESEARCH_MANUAL_REVIEW_ONLY", "PREPARED"))
        self.assertIn("not authenticated", report["limitations"])
        self.assertIn("Trust, checkpoint and local repository", report["limitations"])
        self.assertEqual(before, (self.old.read_bytes(), self.db.read_bytes(),
                                  self.t.f.git("rev-parse", "main")))

    def test_cli_finalized_after_rebase(self):
        self.prepared()
        self.anchor = store.checkpoint(self.root, self.db)
        self.snapshot()
        actual = self.t.actual_rebase()
        self.t.move(actual)
        store.finalize_anchored(self.root, self.db, self.t.digest, self.anchor)
        inputs = self.cli_inputs()
        before = (self.old.read_bytes(), self.db.read_bytes(), self.t.f.git("rev-parse", "main"))
        result = self.run_cli(inputs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["actual_main"], actual)
        self.assertEqual(before, (self.old.read_bytes(), self.db.read_bytes(),
                                  self.t.f.git("rev-parse", "main")))

    def test_cli_rejects_old_or_unrecognized_git(self):
        self.prepared()
        inputs = self.cli_inputs()
        bindir = Path(self.t.f.tmp.name) / "fake-bin"
        bindir.mkdir()
        fake = bindir / "git"
        for version in ("git version 2.56.0", "git version 2.57.0-rc1", "unknown"):
            with self.subTest(version=version):
                fake.write_text("#!/bin/sh\nprintf '%s\\n' '" + version + "'\n")
                fake.chmod(0o755)
                env = dict(os.environ, PATH=str(bindir) + os.pathsep + os.environ["PATH"])
                result = self.run_cli(inputs, env=env)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                expected = "Git 2.56.1 or newer" if version == "git version 2.56.0" else "unrecognized Git version"
                self.assertIn(expected, result.stderr)

    def test_cli_promisor_missing_blob_never_lazy_fetches(self):
        self.prepared()
        inputs = self.cli_inputs()
        remote = Path(self.t.f.tmp.name) / "local-promisor.git"
        subprocess.run(["git", "clone", "--bare", str(self.root), str(remote)],
                       check=True, capture_output=True, timeout=30)
        self.t.f.git("config", "remote.origin.url", str(remote))
        self.t.f.git("config", "remote.origin.promisor", "true")
        self.t.f.git("config", "remote.origin.partialclonefilter", "blob:none")
        self.t.f.git("config", "protocol.file.allow", "always")
        oid = self.t.f.git("rev-parse", self.t.f.candidate + ":scripts/check.py")
        obj = self.root / ".git" / "objects" / oid[:2] / oid[2:]
        self.assertTrue(obj.is_file())
        obj.unlink()
        before = (self.old.read_bytes(), self.db.read_bytes(), self.t.f.git("rev-parse", "main"))
        blocked_env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
        lookup = ["git", "-C", str(self.root), "cat-file", "-e", oid]
        self.assertNotEqual(subprocess.run(lookup, env=blocked_env, capture_output=True).returncode, 0)
        result = self.run_cli(inputs)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertNotEqual(subprocess.run(lookup, env=blocked_env, capture_output=True).returncode, 0)
        self.assertEqual(before, (self.old.read_bytes(), self.db.read_bytes(),
                                  self.t.f.git("rev-parse", "main")))
        # Control: the same local promisor can supply the object when lazy fetch
        # is allowed. The only remote is a local temporary bare repository.
        env = dict(os.environ)
        env.pop("GIT_NO_LAZY_FETCH", None)
        self.assertEqual(subprocess.run(lookup, env=env, capture_output=True).returncode, 0)

    def test_cli_escapes_control_characters_on_error(self):
        self.prepared()
        inputs = self.cli_inputs()
        Path(inputs["trust"]).write_text('{"line\\nnext":1,"line\\nnext":2}')
        result = self.run_cli(inputs)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual(len(result.stderr.splitlines()), 1)
        escaped = evidence._error_detail(ValueError("line\nnext\t\x00end"))
        self.assertEqual(escaped, r"line\nnext\t\u0000end")
        self.assertEqual(len(escaped.splitlines()), 1)
        self.assertLessEqual(len(result.stderr), 550)

    def test_cli_rejects_untrusted_input_without_success_output(self):
        self.prepared()
        inputs = self.cli_inputs()
        before = (self.old.read_bytes(), self.db.read_bytes(), self.t.f.git("rev-parse", "main"))
        trust_file = Path(inputs["trust"])
        original = dict(self.t.f.trust)
        invalid = [
            b'{"repository":"x/y","repository":"x/y"}',
            json.dumps(dict(original, extra=True)).encode(),
            json.dumps(dict(original, next_sequence=True)).encode(),
            json.dumps(dict(original, next_sequence=0)).encode(),
            json.dumps(dict(original, current_base="x" * 40)).encode(),
            json.dumps(dict(original, key_sha256="0" * 63)).encode(),
            json.dumps(dict(original, allowed_paths=["../escape"])).encode(),
            json.dumps(dict(original, allowed_paths=["same", "same"])).encode(),
            json.dumps(dict(original, allowed_paths="not-a-list")).encode(),
            b" " * 65537,
        ]
        for data in invalid:
            with self.subTest(trust=data[:90]):
                trust_file.write_bytes(data)
                result = self.run_cli(inputs)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
        trust_file.write_text(json.dumps(original), encoding="utf-8")
        cases = [
            ("signature", b"\0" * 64), ("signature", b"x" * 65),
            ("receipt", b"{}"), ("receipt", b"x" * (1024 * 1024 + 1)),
            ("public-key", b"x" * 4097),
        ]
        for key, data in cases:
            with self.subTest(input=key, length=len(data)):
                changed = dict(inputs)
                path = Path(self.t.f.tmp.name) / ("bad-" + key)
                path.write_bytes(data)
                changed[key] = str(path)
                result = self.run_cli(changed)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
        for key, value in (("candidate", "bad"), ("old-anchor", "0" * 63),
                           ("asserted-time", "-1")):
            with self.subTest(input=key):
                changed = dict(inputs, **{key: value})
                result = self.run_cli(changed)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
        fifo = Path(self.t.f.tmp.name) / "input-fifo"
        os.mkfifo(fifo)
        link = Path(self.t.f.tmp.name) / "input-symlink"
        link.symlink_to(trust_file)
        for path in (fifo, link):
            with self.subTest(path=path.name):
                changed = dict(inputs, trust=str(path))
                result = self.run_cli(changed)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
        untrusted = self.root / "trust.json"
        untrusted.write_text(json.dumps(original), encoding="utf-8")
        result = self.run_cli(dict(inputs, trust=str(untrusted)))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        large_key = "x" * 10000
        trust_file.write_text('{"' + large_key + '":1,"' + large_key + '":2}')
        result = self.run_cli(inputs)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertLessEqual(len(result.stderr), 550)
        self.assertEqual(before, (self.old.read_bytes(), self.db.read_bytes(),
                                  self.t.f.git("rev-parse", "main")))


if __name__ == "__main__":
    unittest.main()
