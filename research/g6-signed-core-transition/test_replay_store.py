import multiprocessing as mp
import os
from pathlib import Path
import sqlite3
import unittest

import replay_store as store
import test_verify as fixture
import verify as v


def run_consumer(args, mode, results=None, start=None):
    if mode == "crash-before-commit":
        original = store.connect

        def traced(path):
            db = original(path)
            # Actual INSERT has executed. Die before the subsequent UPDATE.
            db.set_trace_callback(lambda sql: os._exit(91) if sql.startswith("UPDATE state") else None)
            return db

        store.connect = traced
    if start is not None:
        start.wait(15)
    try:
        result = store.consume(*args, clock=lambda: fixture.NOW)
        if mode == "crash-after-commit":
            os._exit(92)
        if results is not None:
            results.put(result["status"])
    except Exception as exc:
        if results is None:
            raise
        results.put(str(exc))


class ReplayStoreTests(unittest.TestCase):
    def setUp(self):
        self.f = fixture.TransitionTests("test_real_signature")
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.db = Path(self.f.tmp.name)/"external.db"
        self.args = self.arguments()
        self.ctx = mp.get_context("spawn")

    def arguments(self):
        data = v.canonical(self.f.payload)
        return (self.f.root, self.db, self.f.candidate, data, self.f.sign(data), self.f.public,
                {"review_id": self.f.trust["review_id"], "allowed_paths": self.f.trust["allowed_paths"]})

    def initialize(self):
        store.initialize(self.f.root, self.db, self.f.trust)

    def consume(self):
        return store.consume(*self.args, clock=lambda: fixture.NOW)

    def state(self):
        db = sqlite3.connect(self.db)
        try:
            row = db.execute("SELECT current_base,next_sequence FROM state").fetchone()
            records = db.execute("SELECT sequence,receipt_sha256,base,candidate FROM consumed").fetchall()
            return row, records
        finally:
            db.close()

    def untouched(self):
        self.assertEqual(self.state(), ((self.f.base, 1), []))

    def consumed(self):
        self.assertEqual(self.state(), ((self.f.candidate, 2),
                         [(1, v.sha(self.args[3]), self.f.base, self.f.candidate)]))

    def join(self, process, expected):
        process.join(30)
        if process.is_alive():
            process.kill()
            process.join(5)
            self.fail("child did not finish")
        self.assertEqual(process.exitcode, expected)

    def test_missing_is_not_initialized(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.consume()
        self.assertFalse(self.db.exists())

    def test_initialization_cannot_reset(self):
        self.initialize()
        self.consume()
        with self.assertRaises(FileExistsError):
            self.initialize()
        self.consumed()

    def test_state_must_be_external(self):
        with self.assertRaisesRegex(ValueError, "state inside candidate"):
            store.initialize(self.f.root, self.f.root/"state.db", self.f.trust)

    def test_restart_rejects_replay(self):
        self.initialize()
        self.assertEqual(self.consume()["status"], "RESEARCH_RECEIPT_CONSUMED_ONLY")
        with self.assertRaisesRegex(ValueError, "unexpected sequence"):
            self.consume()
        self.consumed()

    def test_invalid_signature_does_not_consume(self):
        self.initialize()
        args = list(self.args)
        args[4] = b"\0"*64
        with self.assertRaisesRegex(ValueError, "invalid receipt signature"):
            store.consume(*args, clock=lambda: fixture.NOW)
        self.untouched()
        self.consume()
        self.consumed()

    def test_expired_does_not_consume(self):
        self.initialize()
        with self.assertRaisesRegex(ValueError, "validity"):
            store.consume(*self.args, clock=lambda: fixture.NOW+60)
        self.untouched()

    def test_unapproved_paths_do_not_consume(self):
        self.initialize()
        args = list(self.args)
        args[6] = dict(args[6], allowed_paths=[v.MANIFEST])
        with self.assertRaisesRegex(ValueError, "unauthorized path"):
            store.consume(*args, clock=lambda: fixture.NOW)
        self.untouched()

    def test_actual_update_failure_rolls_back_insert(self):
        self.initialize()
        db = sqlite3.connect(self.db)
        try:
            db.execute("CREATE TRIGGER deny_update BEFORE UPDATE ON state "
                       "BEGIN SELECT RAISE(ABORT, 'synthetic update failure'); END")
            db.commit()
        finally:
            db.close()
        with self.assertRaisesRegex(sqlite3.IntegrityError, "synthetic update failure"):
            self.consume()
        self.untouched()

    def test_two_independent_processes_consume_once(self):
        self.initialize()
        results = self.ctx.Queue()
        start = self.ctx.Barrier(2)
        workers = [self.ctx.Process(target=run_consumer, args=(self.args, "race", results, start))
                   for _ in range(2)]
        for worker in workers:
            worker.start()
        for worker in workers:
            self.join(worker, 0)
        self.assertCountEqual([results.get(timeout=5) for _ in workers],
                              ["RESEARCH_RECEIPT_CONSUMED_ONLY", "unexpected sequence"])
        self.consumed()

    def test_process_death_between_insert_and_update(self):
        self.initialize()
        worker = self.ctx.Process(target=run_consumer, args=(self.args, "crash-before-commit"))
        worker.start()
        self.join(worker, 91)
        self.untouched()
        self.consume()
        self.consumed()

    def test_commit_followed_by_process_death(self):
        self.initialize()
        worker = self.ctx.Process(target=run_consumer, args=(self.args, "crash-after-commit"))
        worker.start()
        self.join(worker, 92)
        self.consumed()
        with self.assertRaisesRegex(ValueError, "unexpected sequence"):
            self.consume()

    def test_next_real_signed_transition(self):
        self.initialize()
        self.consume()
        self.f.write("scripts/check.py", "third core\n")
        self.f.make_manifest()
        candidate = self.f.commit()
        payload = dict(self.f.payload, sequence=2, review_id="synthetic-review-2",
                       transition=v.derive(self.f.root, self.f.candidate, candidate))
        data = v.canonical(payload)
        result = store.consume(self.f.root, self.db, candidate, data, self.f.sign(data), self.f.public,
                               {"review_id": "synthetic-review-2", "allowed_paths": self.f.trust["allowed_paths"]},
                               clock=lambda: fixture.NOW)
        self.assertEqual(result["next_sequence"], 3)
        self.assertEqual(self.state()[0], (candidate, 3))
        self.assertEqual(len(self.state()[1]), 2)


if __name__ == "__main__":
    unittest.main()
