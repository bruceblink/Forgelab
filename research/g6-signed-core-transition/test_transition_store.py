"""Research-only crash/rebase tests with real Git objects and SQLite."""
from contextlib import closing
import multiprocessing as mp
import os
from pathlib import Path
import sqlite3
import subprocess
import unittest

import test_verify as fixture
import transition_store as store
import verify as v


def crash_finalize(args, stage):
    if stage == "before":
        original = store.connect

        def traced(path):
            db = original(path)
            db.set_trace_callback(
                lambda sql: os._exit(81) if sql.startswith("UPDATE state") else None
            )
            return db

        store.connect = traced
    store.finalize(*args)
    os._exit(82)


class TransitionStoreTests(unittest.TestCase):
    def setUp(self):
        self.f = fixture.TransitionTests("test_real_signature")
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.root = self.f.root
        self.db = Path(self.f.tmp.name) / "transition.db"
        self.f.git("update-ref", "refs/heads/main", self.f.base)
        self.payload = v.canonical(self.f.payload)
        self.digest = v.sha(self.payload)
        self.approval = {
            "review_id": self.f.trust["review_id"],
            "allowed_paths": self.f.trust["allowed_paths"],
        }
        store.initialize(self.root, self.db, self.f.trust)

    def prepare(self, **overrides):
        args = dict(candidate=self.f.candidate, encoded=self.payload,
                    signature=self.f.sign(self.payload), public=self.f.public,
                    approval=self.approval, clock=lambda: fixture.NOW)
        args.update(overrides)
        return store.prepare(self.root, self.db, **args)

    def read(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            state = db.execute("SELECT current_base,next_sequence FROM state").fetchone()
            rows = db.execute(
                "SELECT sequence,status,actual_main FROM transitions ORDER BY sequence"
            ).fetchall()
            return state, rows

    def pending(self):
        self.assertEqual(self.read(), ((self.f.base, 1), [(1, "PREPARED", None)]))

    def actual_rebase(self):
        # Rewrite the candidate commit against the same parent in real Git. This
        # models GitHub Rebase Merge's new commit OID, without touching main.
        self.f.git("switch", "-c", "test-rebase", self.f.candidate)
        env = dict(os.environ, GIT_COMMITTER_DATE="2030-01-02T00:00:00Z")
        subprocess.run(["git", "-C", str(self.root), "rebase", "--force-rebase", self.f.base],
                       env=env, check=True, capture_output=True, timeout=20)
        actual = self.f.git("rev-parse", "HEAD")
        self.assertNotEqual(actual, self.f.candidate)
        self.assertEqual(self.f.git("rev-parse", actual+"^{tree}"),
                         self.f.git("rev-parse", self.f.candidate+"^{tree}"))
        self.assertEqual(self.f.git("show", "-s", "--format=%P", actual), self.f.base)
        return actual

    def move(self, actual):
        self.f.git("update-ref", "refs/heads/main", actual, self.f.base)

    def join(self, child, code):
        child.join(30)
        if child.is_alive():
            child.kill()
            child.join(5)
            self.fail("child did not finish")
        self.assertEqual(child.exitcode, code)

    def test_prepare_does_not_advance_ref_or_state(self):
        result = self.prepare()
        self.assertEqual(result["status"], "RESEARCH_PREPARED_ONLY")
        self.assertEqual(result["receipt_sha256"], self.digest)
        self.pending()
        self.assertEqual(self.f.git("rev-parse", "refs/heads/main"), self.f.base)
        self.assertEqual(store.finalize(self.root, self.db, self.digest)["status"],
                         "RESEARCH_WAITING_FOR_MERGE")
        self.pending()

    def test_bad_signature_and_expiry_leave_no_reservation(self):
        with self.assertRaisesRegex(ValueError, "signature"):
            self.prepare(signature=b"\0" * 64)
        with self.assertRaisesRegex(ValueError, "validity"):
            self.prepare(clock=lambda: fixture.NOW + 60)
        self.assertEqual(self.read(), ((self.f.base, 1), []))

    def test_rebased_actual_main_advances_actual_not_candidate(self):
        self.prepare()
        actual = self.actual_rebase()
        self.move(actual)
        result = store.finalize(self.root, self.db, self.digest)
        self.assertEqual(result["status"], "RESEARCH_FINALIZED_ONLY")
        self.assertEqual(result["actual_main"], actual)
        self.assertEqual(self.read(), ((actual, 2), [(1, "FINALIZED", actual)]))

    def test_prepared_receipt_cannot_be_replayed_or_replaced(self):
        self.prepare()
        with self.assertRaisesRegex(ValueError, "already prepared"):
            self.prepare()
        with self.assertRaisesRegex(ValueError, "unknown receipt"):
            store.finalize(self.root, self.db, "0"*64)
        self.pending()

    def test_wrong_tree_blocks_without_mutating_state(self):
        self.prepare()
        self.f.git("switch", "--detach", self.f.base)
        self.f.write("scripts/check.py", "unapproved bytes\n")
        self.f.make_manifest()
        actual = self.f.commit()
        self.move(actual)
        with self.assertRaisesRegex(ValueError, "tree mismatch"):
            store.finalize(self.root, self.db, self.digest)
        self.pending()

    def test_correct_tree_wrong_parent_blocks(self):
        self.prepare()
        self.f.git("switch", "--detach", self.f.candidate)
        self.f.git("commit", "--allow-empty", "-qm", "external advance")
        actual = self.f.git("rev-parse", "HEAD")
        self.move(actual)
        with self.assertRaisesRegex(ValueError, "parent mismatch"):
            store.finalize(self.root, self.db, self.digest)
        self.pending()

    def test_external_ref_advance_before_prepare_blocks(self):
        self.move(self.f.candidate)
        with self.assertRaisesRegex(ValueError, "main differs"):
            self.prepare()
        self.assertEqual(self.read(), ((self.f.base, 1), []))

    def test_process_death_after_external_merge_before_database_commit(self):
        self.prepare()
        actual = self.actual_rebase()
        self.move(actual)
        ctx = mp.get_context("spawn")
        child = ctx.Process(target=crash_finalize,
                            args=((self.root, self.db, self.digest), "before"))
        child.start()
        self.join(child, 81)
        self.pending()
        self.assertEqual(self.f.git("rev-parse", "refs/heads/main"), actual)
        self.assertEqual(store.finalize(self.root, self.db, self.digest)["actual_main"], actual)

    def test_process_death_after_commit_is_idempotently_reconciled(self):
        self.prepare()
        actual = self.actual_rebase()
        self.move(actual)
        ctx = mp.get_context("spawn")
        child = ctx.Process(target=crash_finalize,
                            args=((self.root, self.db, self.digest), "after"))
        child.start()
        self.join(child, 82)
        self.assertEqual(store.finalize(self.root, self.db, self.digest)["status"],
                         "RESEARCH_ALREADY_FINALIZED")
        self.assertEqual(self.read(), ((actual, 2), [(1, "FINALIZED", actual)]))
        self.f.git("update-ref", "refs/heads/main", self.f.base, actual)
        with self.assertRaisesRegex(ValueError, "main differs"):
            store.finalize(self.root, self.db, self.digest)

    def test_next_approval_uses_real_rebased_main(self):
        self.prepare()
        actual = self.actual_rebase()
        self.move(actual)
        store.finalize(self.root, self.db, self.digest)
        self.f.write("scripts/check.py", "third core\n")
        self.f.make_manifest()
        candidate = self.f.commit()
        data = v.canonical(dict(self.f.payload, sequence=2, review_id="review-2",
                                transition=v.derive(self.root, actual, candidate)))
        result = self.prepare(candidate=candidate, encoded=data, signature=self.f.sign(data),
                              approval=dict(self.approval, review_id="review-2"))
        self.assertEqual(result["status"], "RESEARCH_PREPARED_ONLY")
        self.assertEqual(self.read(), ((actual, 2),
                         [(1, "FINALIZED", actual), (2, "PREPARED", None)]))
        # Earlier receipt cannot become a second update while another is pending.
        with self.assertRaisesRegex(ValueError, "stale receipt"):
            store.finalize(self.root, self.db, self.digest)


if __name__ == "__main__":
    unittest.main()
