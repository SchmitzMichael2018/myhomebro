"""Caller transaction boundary regression fixtures; no external execution."""
import hashlib
import hmac
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import webhook_simulation as receiver

SECRET = b'transaction-context-fixture-only'
RAW = json.dumps({'action': 'labeled', 'repository': {'id': receiver.REPO_ID},
                  'sender': {'id': receiver.SENDER_ID}, 'issue': {'number': 52},
                  'label': {'name': receiver.LABEL}}).encode()
SIGNATURE = 'sha256=' + hmac.new(SECRET, RAW, hashlib.sha256).hexdigest()
DELIVERY = 'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'


def admit(db):
    return receiver.receive(db, RAW, SIGNATURE, 'issues', DELIVERY, SECRET, True)


class TransactionContext(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'fixture.db'
        self.db = receiver.open_store(self.path)
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE caller (id INTEGER)')

    def test_receive_never_rolls_back_caller_transaction(self):
        self.db.execute('BEGIN')
        self.db.execute('INSERT INTO caller VALUES (1)')
        self.assertEqual(admit(self.db), (503, 'transaction_context'))
        self.assertTrue(self.db.in_transaction)
        self.assertEqual(self.db.execute('SELECT * FROM caller').fetchall(), [(1,)])
        self.assertEqual(self.db.execute('SELECT * FROM sim_jobs').fetchall(), [])
        self.assertEqual(self.db.execute('SELECT * FROM sim_deliveries').fetchall(), [])
        self.db.commit()
        self.assertEqual(admit(self.db), (200, 'queued'))

    def test_process_cannot_report_uncommitted_result(self):
        self.assertEqual(admit(self.db), (200, 'queued'))
        self.db.execute('BEGIN')
        self.db.execute('INSERT INTO caller VALUES (2)')
        with self.assertRaisesRegex(ValueError, 'transaction context'):
            receiver.process(self.db)
        self.assertTrue(self.db.in_transaction)
        self.assertEqual(self.db.execute('SELECT * FROM caller').fetchall(), [(2,)])
        self.assertEqual(self.db.execute('SELECT state,result FROM sim_jobs').fetchone(), ('queued', None))
        self.db.rollback()
        self.assertEqual(receiver.process(self.db)[0], 'review')
        self.assertFalse(self.db.in_transaction)

    def test_non_autocommit_isolation_rejected_even_when_idle(self):
        self.db.isolation_level = 'DEFERRED'
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(admit(self.db), (503, 'transaction_context'))
        with self.assertRaisesRegex(ValueError, 'transaction context'):
            receiver.process(self.db)
        self.assertFalse(self.db.in_transaction)
        self.db.isolation_level = None
        self.assertEqual(admit(self.db), (200, 'queued'))
        self.assertEqual(receiver.process(self.db)[0], 'review')

    def test_explicit_autocommit_modes_if_supported(self):
        if not hasattr(self.db, 'autocommit'):
            # Legacy-only Python has no alternate explicit modes to exercise.
            self.assertIsNone(self.db.isolation_level)
            self.assertEqual(admit(self.db), (200, 'queued'))
            self.assertEqual(receiver.process(self.db)[0], 'review')
            return
        for mode in (True, False):
            with self.subTest(mode=mode):
                self.db.autocommit = mode
                self.assertEqual(admit(self.db), (503, 'transaction_context'))
                with self.assertRaisesRegex(ValueError, 'transaction context'):
                    receiver.process(self.db)
                self.db.autocommit = sqlite3.LEGACY_TRANSACTION_CONTROL
                if self.db.in_transaction:
                    self.db.rollback()
        self.assertEqual(admit(self.db), (200, 'queued'))
        first = receiver.process(self.db)
        self.assertEqual(first[0], 'review')
        self.assertEqual(admit(self.db), (200, 'duplicate'))
        self.assertEqual(receiver.process(self.db), first)


if __name__ == '__main__':
    unittest.main()
