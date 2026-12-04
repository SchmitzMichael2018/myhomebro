"""Real SQLite reader contention fixtures; no external execution."""
import hashlib
import hmac
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, contextmanager
from pathlib import Path

import webhook_simulation as receiver

SECRET = b'commit-busy-fixture-only'
RAW = json.dumps({'action': 'labeled', 'repository': {'id': receiver.REPO_ID},
                  'sender': {'id': receiver.SENDER_ID}, 'issue': {'number': 52},
                  'label': {'name': receiver.LABEL}}).encode()
SIGNATURE = 'sha256=' + hmac.new(SECRET, RAW, hashlib.sha256).hexdigest()
FIRST = 'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'
SECOND = 'bbbbbbbb-bbbb-4bbb-bbbb-bbbbbbbbbbbb'


class CommitBusy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'fixture.db'
        self.db = receiver.open_store(self.path)
        self.addCleanup(self.db.close)
        # A rollback journal lets a reader block COMMIT after BEGIN IMMEDIATE.
        self.assertEqual(self.db.execute('PRAGMA journal_mode=DELETE').fetchone(), ('delete',))
        self.db.execute('PRAGMA busy_timeout=0')
        self.trace = []
        self.db.set_trace_callback(self.trace.append)

    def admit(self, delivery=FIRST, db=None):
        return receiver.receive(self.db if db is None else db, RAW, SIGNATURE,
                                'issues', delivery, SECRET, True)

    def snapshot(self, db):
        return (db.execute('SELECT * FROM sim_jobs ORDER BY id').fetchall(),
                db.execute('SELECT * FROM sim_deliveries ORDER BY id').fetchall())

    @contextmanager
    def reader_lock(self):
        with closing(receiver.open_store(self.path)) as reader:
            reader.execute('BEGIN')
            try:
                before = self.snapshot(reader)
                yield reader, before
            finally:
                reader.rollback()

    def assert_failed_commit(self, before):
        statements = [sql.strip().upper() for sql in self.trace]
        self.assertIn('BEGIN IMMEDIATE', statements)
        self.assertIn('COMMIT', statements)
        self.assertIn('ROLLBACK', statements)
        self.assertLess(statements.index('COMMIT'), statements.index('ROLLBACK'))
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(self.snapshot(self.db), before)

    def test_initial_receipt_commit_busy_then_retry_and_reopen(self):
        with self.reader_lock() as (reader, before):
            self.assertEqual(before, ([], []))
            self.trace.clear()
            self.assertEqual(self.admit(), (503, 'retry'))
            self.assert_failed_commit(before)
            self.assertEqual(self.snapshot(reader), before)
        self.assertEqual(self.admit(), (200, 'queued'))
        with closing(receiver.open_store(self.path)) as reopened:
            first = receiver.process(reopened)
            self.assertEqual(first[0], 'review')
            self.assertEqual(self.admit(db=reopened), (200, 'duplicate'))
            self.assertEqual(receiver.process(reopened), first)
            jobs, receipts = self.snapshot(reopened)
            self.assertEqual((len(jobs), len(receipts)), (1, 1))

    def test_relabel_commit_busy_preserves_prior_result_and_receipt(self):
        self.assertEqual(self.admit(), (200, 'queued'))
        result = receiver.process(self.db)
        with self.reader_lock() as (reader, before):
            self.trace.clear()
            self.assertEqual(self.admit(SECOND), (503, 'retry'))
            self.assert_failed_commit(before)
            self.assertEqual(self.snapshot(reader), before)
        self.assertEqual(self.admit(SECOND), (200, 'duplicate'))
        with closing(receiver.open_store(self.path)) as reopened:
            self.assertEqual(self.admit(SECOND, reopened), (200, 'duplicate'))
            self.assertEqual(receiver.process(reopened), result)
            jobs, receipts = self.snapshot(reopened)
            self.assertEqual((len(jobs), len(receipts)), (1, 2))
            self.assertEqual(jobs, before[0])
            self.assertIn(before[1][0], receipts)

    def test_processing_busy_does_not_report_or_persist_result(self):
        self.assertEqual(self.admit(), (200, 'queued'))
        with self.reader_lock() as (reader, before):
            with self.assertRaises(sqlite3.OperationalError) as error:
                receiver.process(self.db)
            self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
            self.assertFalse(self.db.in_transaction)
            self.assertEqual(self.snapshot(self.db), before)
            self.assertEqual(self.snapshot(reader), before)
        result = receiver.process(self.db)
        self.assertEqual(result[0], 'review')
        with closing(receiver.open_store(self.path)) as reopened:
            self.assertEqual(receiver.process(reopened), result)
            jobs, receipts = self.snapshot(reopened)
            self.assertEqual((len(jobs), len(receipts)), (1, 1))


if __name__ == '__main__':
    unittest.main()
