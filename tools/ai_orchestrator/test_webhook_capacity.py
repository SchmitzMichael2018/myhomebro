"""Offline capacity regressions using only a temporary simulation ledger."""
import hashlib
import hmac
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import webhook_simulation as receiver

SECRET = b"capacity-fixture-only"
EVENT = {"action": "labeled", "repository": {"id": receiver.REPO_ID}, "sender": {"id": receiver.SENDER_ID}, "issue": {"number": 52}, "label": {"name": receiver.LABEL}}


def admit(db, n, event=EVENT):
    raw = json.dumps(event).encode()
    sig = "sha256=" + hmac.new(SECRET, raw, hashlib.sha256).hexdigest()
    return receiver.receive(db, raw, sig, "issues", f"aaaaaaaa-aaaa-4aaa-aaaa-{n:012x}", SECRET, True)


class WebhookCapacity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "capacity.db"
        with closing(receiver.open_store(self.path)):
            pass
        limit = patch.object(receiver, "MAX_RECEIPTS", 2)
        limit.start()
        self.addCleanup(limit.stop)

    def snapshot(self, db):
        return (db.execute("SELECT * FROM sim_jobs ORDER BY id").fetchall(),
                db.execute("SELECT * FROM sim_deliveries ORDER BY id").fetchall())

    def test_limit_preserves_completed_assignment(self):
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(admit(db, 0), (200, "queued"))
            self.assertEqual(admit(db, 1), (200, "duplicate"))
            self.assertEqual(receiver.process(db)[0], "review")
            before = self.snapshot(db)
            self.assertEqual(admit(db, 2), (503, "receipt_capacity"))
            self.assertEqual(self.snapshot(db), before)
            self.assertFalse(db.in_transaction)

    def test_concurrent_boundary(self):
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(admit(db, 0), (200, "queued"))
        barrier = threading.Barrier(8, timeout=10)

        def worker(n):
            with closing(receiver.open_store(self.path)) as db:
                barrier.wait()
                return admit(db, n)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(worker, range(1, 9)))
        self.assertEqual(results.count((200, "duplicate")), 1)
        self.assertEqual(results.count((503, "receipt_capacity")), 7)
        with closing(receiver.open_store(self.path)) as db:
            jobs, receipts = self.snapshot(db)
            self.assertEqual((len(jobs), len(receipts)), (1, 2))

    def test_replay_and_conflict_after_reopen(self):
        with closing(receiver.open_store(self.path)) as db:
            admit(db, 0)
            admit(db, 1)
            before = self.snapshot(db)
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(admit(db, 0), (200, "duplicate"))
            self.assertEqual(admit(db, 0, dict(EVENT, extra="changed")), (409, "conflict"))
            self.assertEqual(admit(db, 2), (503, "receipt_capacity"))
            self.assertEqual(self.snapshot(db), before)

    def test_zero_capacity_creates_no_job(self):
        with patch.object(receiver, "MAX_RECEIPTS", 0), closing(receiver.open_store(self.path)) as db:
            self.assertEqual(admit(db, 0), (503, "receipt_capacity"))
            self.assertEqual(self.snapshot(db), ([], []))


if __name__ == "__main__":
    unittest.main()
