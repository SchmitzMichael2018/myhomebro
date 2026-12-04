"""Offline SQLite failure/recovery checks; no network or real credentials."""
import hashlib
import hmac
import io
import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import webhook_simulation as receiver

SECRET = b"storage-fixture-only"
DELIVERY = "cccccccc-cccc-4ccc-accc-cccccccccccc"
RAW = json.dumps({"action": "labeled", "repository": {"id": receiver.REPO_ID}, "sender": {"id": receiver.SENDER_ID}, "issue": {"number": 52}, "label": {"name": receiver.LABEL}}).encode()
SIG = "sha256=" + hmac.new(SECRET, RAW, hashlib.sha256).hexdigest()


def admit(db):
    return receiver.receive(db, RAW, SIG, "issues", DELIVERY, SECRET, True)


def snapshot(db):
    return (db.execute("SELECT * FROM sim_jobs").fetchall(),
            db.execute("SELECT * FROM sim_deliveries").fetchall())


class WebhookStorage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "storage.db"
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=DELETE").fetchone()[0], "delete")

    def test_read_only_failure_then_recovery(self):
        with closing(receiver.open_store(self.path)) as db:
            db.execute("PRAGMA query_only=ON")
            self.assertEqual(admit(db), (503, "retry"))
            self.assertFalse(db.in_transaction)
            self.assertEqual(snapshot(db), ([], []))
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(admit(db), (200, "queued"))
            first = receiver.process(db)
            self.assertEqual(first[0], "review")
            before = snapshot(db)
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(admit(db), (200, "duplicate"))
            self.assertEqual(receiver.process(db), first)
            self.assertEqual(snapshot(db), before)

    def test_commit_busy_rolls_back_both_inserts(self):
        with closing(receiver.open_store(self.path)) as reader, closing(receiver.open_store(self.path)) as writer:
            writer.execute("PRAGMA busy_timeout=50")
            reader.execute("BEGIN")
            self.assertEqual(snapshot(reader), ([], []))
            trace = []
            writer.set_trace_callback(trace.append)
            try:
                self.assertEqual(admit(writer), (503, "retry"))
                self.assertFalse(writer.in_transaction)
                self.assertTrue(any(s.startswith("INSERT INTO sim_jobs") for s in trace))
                self.assertTrue(any(s.startswith("INSERT INTO sim_deliveries") for s in trace))
                self.assertIn("COMMIT", trace)
                self.assertIn("ROLLBACK", trace)
                self.assertEqual(snapshot(reader), ([], []))
                self.assertEqual(snapshot(writer), ([], []))
            finally:
                reader.rollback()
                writer.set_trace_callback(None)
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(admit(db), (200, "queued"))
            self.assertEqual(admit(db), (200, "duplicate"))
            self.assertEqual(tuple(map(len, snapshot(db))), (1, 1))

    def test_wsgi_lock_failure_then_replay(self):
        def request():
            env = {"PATH_INFO": "/simulation/github", "REQUEST_METHOD": "POST", "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(RAW)), "wsgi.input": io.BytesIO(RAW), "HTTP_X_HUB_SIGNATURE_256": SIG, "HTTP_X_GITHUB_EVENT": "issues", "HTTP_X_GITHUB_DELIVERY": DELIVERY}
            statuses = []
            payload = receiver.application(self.path, SECRET, True)(env, lambda status, headers: statuses.append(int(status.split()[0])))
            return statuses[0], json.loads(b"".join(payload))["code"]

        with closing(receiver.open_store(self.path)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            try:
                self.assertEqual(request(), (503, "retry"))
                self.assertEqual(snapshot(lock), ([], []))
            finally:
                lock.rollback()
        self.assertEqual(request(), (200, "queued"))
        self.assertEqual(request(), (200, "duplicate"))
        with closing(receiver.open_store(self.path)) as db:
            self.assertEqual(tuple(map(len, snapshot(db))), (1, 1))


if __name__ == "__main__":
    unittest.main()
