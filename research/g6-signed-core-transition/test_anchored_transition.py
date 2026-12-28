"""Independent checkpoint tests for rollback detection, not a production trust root."""
from contextlib import closing
import sqlite3
import unittest

import test_transition_store as previous
import test_verify as fixture
import transition_store as store


class AnchoredTransitionTests(unittest.TestCase):
    def setUp(self):
        self.t = previous.TransitionStoreTests("test_prepare_does_not_advance_ref_or_state")
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.root, self.db = self.t.root, self.t.db

    def backup(self):
        backup = self.db.with_name("backup.db")
        with closing(sqlite3.connect(self.db)) as source, source, \
                closing(sqlite3.connect(backup)) as target, target:
            source.backup(target)
        return backup

    def restore(self, backup):
        with closing(sqlite3.connect(backup)) as source, source, \
                closing(sqlite3.connect(self.db)) as target, target:
            source.backup(target)

    def prepare(self, anchor):
        t = self.t
        return store.prepare_anchored(
            self.root, self.db, t.f.candidate, t.payload, t.f.sign(t.payload),
            t.f.public, t.approval, anchor, clock=lambda: fixture.NOW
        )

    def finalize(self, anchor):
        return store.finalize_anchored(self.root, self.db, self.t.digest, anchor)

    def test_old_backup_before_merge_rejected_with_unchanged_main(self):
        initial = store.checkpoint(self.root, self.db)
        backup = self.backup()
        result = self.prepare(initial)
        pending = result["checkpoint"]
        self.assertNotEqual(initial, pending)
        self.restore(backup)
        self.assertEqual(store.checkpoint(self.root, self.db), initial)
        with self.assertRaisesRegex(ValueError, "checkpoint mismatch"):
            self.prepare(pending)
        self.assertEqual(store.checkpoint(self.root, self.db), initial)
        self.assertEqual(self.t.f.git("rev-parse", "refs/heads/main"), self.t.f.base)
        # The legacy research entry point is intentionally unanchored. Reproduce
        # the defect: restoring the old backup permits the identical receipt.
        legacy = self.t.prepare()
        self.assertEqual(legacy["receipt_sha256"], self.t.digest)

    def test_prepared_backup_and_ref_rollback_rejected_after_finalize(self):
        initial = store.checkpoint(self.root, self.db)
        prepared = self.prepare(initial)["checkpoint"]
        backup = self.backup()
        actual = self.t.actual_rebase()
        self.t.move(actual)
        finalized = self.finalize(prepared)
        self.assertEqual(finalized["actual_main"], actual)
        anchor = finalized["checkpoint"]
        self.assertNotEqual(anchor, prepared)
        self.restore(backup)
        self.t.f.git("update-ref", "refs/heads/main", self.t.f.base, actual)
        with self.assertRaisesRegex(ValueError, "checkpoint mismatch"):
            self.finalize(anchor)
        self.assertEqual(store.checkpoint(self.root, self.db), prepared)

    def test_db_ahead_of_external_anchor_after_response_loss_blocks(self):
        initial = store.checkpoint(self.root, self.db)
        self.prepare(initial)
        with self.assertRaisesRegex(ValueError, "checkpoint mismatch"):
            self.finalize(initial)
        with self.assertRaisesRegex(ValueError, "checkpoint mismatch"):
            self.prepare(initial)

    def test_same_sequence_tampered_history_rejected(self):
        initial = store.checkpoint(self.root, self.db)
        prepared = self.prepare(initial)["checkpoint"]
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE transitions SET review_id='tampered'")
        with self.assertRaisesRegex(ValueError, "checkpoint mismatch"):
            self.finalize(prepared)

    def test_exact_anchor_wait_and_finalize_idempotence(self):
        initial = store.checkpoint(self.root, self.db)
        prepared = self.prepare(initial)["checkpoint"]
        waiting = self.finalize(prepared)
        self.assertEqual(waiting["status"], "RESEARCH_WAITING_FOR_MERGE")
        self.assertEqual(waiting["checkpoint"], prepared)
        actual = self.t.actual_rebase()
        self.t.move(actual)
        final = self.finalize(prepared)
        again = self.finalize(final["checkpoint"])
        self.assertEqual(again["status"], "RESEARCH_ALREADY_FINALIZED")
        self.assertEqual(again["checkpoint"], final["checkpoint"])
        self.assertEqual(final["checkpoint"], store.checkpoint(self.root, self.db))

    def test_absent_or_malformed_anchor_rejected(self):
        for anchor in (None, "", "0" * 63, {}):
            with self.subTest(anchor=anchor):
                with self.assertRaisesRegex(ValueError, "checkpoint required"):
                    self.prepare(anchor)


if __name__ == "__main__":
    unittest.main()
