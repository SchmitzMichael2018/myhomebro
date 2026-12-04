"""Offline crash/concurrency fixtures; never start a listener or external job."""
import hashlib
import hmac
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from webhook_simulation import LABEL, REPO_ID, SENDER_ID, open_store, process, receive

SECRET = b"durability-fixture-only"
RAW = json.dumps({"action": "labeled", "repository": {"id": REPO_ID}, "sender": {"id": SENDER_ID}, "issue": {"number": 52}, "label": {"name": LABEL}}).encode()
SIG = "sha256=" + hmac.new(SECRET, RAW, hashlib.sha256).hexdigest()


def delivery(n=0):
    return f"aaaaaaaa-aaaa-4aaa-aaaa-{n:012x}"


def admit(db, n=0):
    return receive(db, RAW, SIG, "issues", delivery(n), SECRET, True)


class CrashConnection(sqlite3.Connection):
    stage = None

    def execute(self, sql, parameters=()):
        cursor = super().execute(sql, parameters)
        if self.stage == "before" and sql.startswith("INSERT INTO sim_deliveries"):
            os._exit(71)  # both inserts executed; transaction still uncommitted
        return cursor

    def commit(self):
        super().commit()
        if self.stage == "after":
            os._exit(72)  # committed, but receive has not returned success


def child(path, stage):
    if stage == "process":
        with closing(open_store(path)) as db:
            print(json.dumps(process(db)))
        return
    # Parent initialized a fresh schema; match the receiver's connection policy.
    with closing(sqlite3.connect(path, timeout=2, isolation_level=None, factory=CrashConnection)) as db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA foreign_keys=ON")
        db.stage = stage
        admit(db)
    raise AssertionError("crash injection did not fire")


class WebhookDurability(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "empty.db"
        with closing(open_store(self.path)):
            pass

    def child(self, stage, expected=0):
        result = subprocess.run([sys.executable, "-E", "-s", str(Path(__file__).resolve()), str(self.path), stage],
                                env={}, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout

    def counts(self, db):
        return tuple(db.execute("SELECT count(*) FROM " + table).fetchone()[0]
                     for table in ("sim_jobs", "sim_deliveries"))

    def test_concurrent_receipts(self):
        barrier = threading.Barrier(8, timeout=10)

        def worker(n):
            with closing(open_store(self.path)) as db:
                barrier.wait()
                return admit(db, n % 4)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(worker, range(8)))
        self.assertEqual(results.count((200, "queued")), 1)
        self.assertEqual(results.count((200, "duplicate")), 7)
        with closing(open_store(self.path)) as db:
            self.assertEqual(self.counts(db), (1, 4))
            first = process(db)
            self.assertEqual(first[0], "review")
            self.assertEqual(process(db), first)

    def test_abrupt_exit_before_commit(self):
        self.child("before", 71)
        with closing(open_store(self.path)) as db:
            self.assertEqual(self.counts(db), (0, 0))
            self.assertEqual(admit(db), (200, "queued"))
            self.assertEqual(self.counts(db), (1, 1))
            self.assertEqual(process(db)[0], "review")

    def test_abrupt_exit_after_commit(self):
        self.child("after", 72)
        with closing(open_store(self.path)) as db:
            self.assertEqual(self.counts(db), (1, 1))
            self.assertEqual(admit(db), (200, "duplicate"))
            self.assertEqual(process(db)[0], "review")
            self.assertEqual(self.counts(db), (1, 1))

    def test_separate_process_reopen_and_result(self):
        with closing(open_store(self.path)) as db:
            self.assertEqual(admit(db), (200, "queued"))
        first = json.loads(self.child("process"))
        self.assertEqual(first[0], "review")
        with closing(open_store(self.path)) as db:
            self.assertEqual(admit(db), (200, "duplicate"))
            self.assertEqual(admit(db, 1), (200, "duplicate"))
            self.assertEqual(list(process(db)), first)
            self.assertEqual(self.counts(db), (1, 2))
        self.assertEqual(json.loads(self.child("process")), first)


if __name__ == "__main__":
    child(*sys.argv[1:])
