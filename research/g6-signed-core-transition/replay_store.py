"""Research only: atomic consumption of an externally approved transition.

The database and review policy must be controlled outside the candidate checkout.
No Git ref, release or deployment is changed by consuming a research receipt.
"""
import os
from pathlib import Path
import sqlite3
import time

import verify as v


SCHEMA = (
    "CREATE TABLE state (id INTEGER PRIMARY KEY CHECK(id=1), repository TEXT NOT NULL, "
    "key_sha256 TEXT NOT NULL, current_base TEXT NOT NULL, next_sequence INTEGER NOT NULL CHECK(next_sequence>0))",
    "CREATE TABLE consumed (sequence INTEGER PRIMARY KEY, receipt_sha256 TEXT UNIQUE NOT NULL, "
    "base TEXT NOT NULL, candidate TEXT NOT NULL, candidate_tree TEXT NOT NULL, "
    "new_manifest_sha256 TEXT NOT NULL, review_id TEXT NOT NULL)",
)


def outside(root, database):
    path = Path(database).absolute()
    v.require(not path.is_symlink(), "database symlink")
    path = path.resolve()
    v.require(not path.is_relative_to(Path(root).resolve()), "state inside candidate")
    return path


def connect(path):
    # Existing-only: absence is a blocker, never a fresh replay sequence.
    db = sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, isolation_level=None, timeout=30)
    try:
        v.require(db.execute("PRAGMA journal_mode").fetchone()[0] == "delete", "unexpected journal mode")
        db.execute("PRAGMA synchronous=FULL")
        return db
    except BaseException:
        db.close()
        raise


def initialize(root, database, trust):
    """Explicit trusted provisioning, never invoked as a recovery fallback."""
    path = outside(root, database)
    v.require(type(trust["next_sequence"]) is int and 0 < trust["next_sequence"] < 2**63-1,
              "invalid initial sequence")
    v.tree(root, trust["current_base"])
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            db.execute(statement)
        db.execute("INSERT INTO state VALUES (1,?,?,?,?)", (trust["repository"], trust["key_sha256"],
                   trust["current_base"], trust["next_sequence"]))
        db.commit()
    finally:
        db.close()


def consume(root, database, candidate, encoded, signature, public, approval, clock=time.time):
    """Serialize verification and durable consumption; return only after commit.

    approval is external review_id/allowed_paths, not supplied by the receipt.
    Time is sampled after acquiring the transaction lock. Test clocks are trusted.
    A failed transaction leaves the old state and no consumption row.
    """
    path = outside(root, database)
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        repository, key, base, sequence = db.execute(
            "SELECT repository,key_sha256,current_base,next_sequence FROM state WHERE id=1").fetchone()
        v.require(type(sequence) is int and 0 < sequence < 2**63-1, "sequence exhausted")
        trust = {"repository": repository, "key_sha256": key, "current_base": base,
                 "next_sequence": sequence, "review_id": approval["review_id"],
                 "allowed_paths": approval["allowed_paths"]}
        result = v.verify(root, candidate, encoded, signature, public, trust, int(clock()))
        db.execute("INSERT INTO consumed VALUES (?,?,?,?,?,?,?)", (sequence, v.sha(encoded), base,
                   candidate, result["candidate_tree"], result["new_manifest_sha256"], trust["review_id"]))
        updated = db.execute("UPDATE state SET current_base=?,next_sequence=? WHERE id=1 AND "
                             "current_base=? AND next_sequence=?", (result["next_base"],
                             result["next_sequence"], base, sequence))
        v.require(updated.rowcount == 1, "state changed")
        db.commit()
        return {**result, "status": "RESEARCH_RECEIPT_CONSUMED_ONLY", "receipt_sha256": v.sha(encoded)}
    finally:
        db.close()
