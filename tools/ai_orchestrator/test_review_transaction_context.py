"""Offline review receipts must belong to a committed, owned transaction."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import review_simulation as sim

OLD, NEW = 'a' * 40, 'b' * 40


class ReviewTransactionContextTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'review.sqlite3'
        with closing(sim.open_store(self.path)) as db:
            sim.start(db, OLD)

    def operations(self, db):
        return (lambda: sim.start(db, OLD),
                lambda: sim.review(db, 'r1', OLD, 'correct'),
                lambda: sim.corrected(db, 'r1', OLD, NEW),
                lambda: sim.cancel(db))

    def assert_unchanged(self):
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('review', OLD, 0))
            self.assertEqual(db.execute('SELECT count(*) FROM review_sim_events').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT count(*) FROM review_sim_completions').fetchone()[0], 0)

    def test_caller_transaction_remains_owned_by_caller(self):
        with closing(sim.open_store(self.path)) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE caller_work (value TEXT)')
            db.execute("INSERT INTO caller_work VALUES ('private fixture')")
            for operation in self.operations(db):
                with self.assertRaisesRegex(ValueError, 'invalid transaction context'):
                    operation()
                self.assertTrue(db.in_transaction)
                self.assertEqual(db.execute('SELECT value FROM caller_work').fetchone(), ('private fixture',))
            db.rollback()
        self.assert_unchanged()

    def test_implicit_transaction_mode_rejected_even_when_idle(self):
        options = ({'autocommit': sqlite3.LEGACY_TRANSACTION_CONTROL}
                   if hasattr(sqlite3, 'LEGACY_TRANSACTION_CONTROL') else {})
        with closing(sqlite3.connect(self.path, isolation_level='DEFERRED', **options)) as db:
            for operation in self.operations(db):
                with self.assertRaisesRegex(ValueError, 'invalid transaction context'):
                    operation()
                self.assertFalse(db.in_transaction)
        self.assert_unchanged()

    @unittest.skipUnless(hasattr(sqlite3, 'LEGACY_TRANSACTION_CONTROL'), 'requires Python 3.12+')
    def test_explicit_autocommit_modes_rejected_without_mutation(self):
        for mode in (True, False):
            with self.subTest(mode=mode), closing(sqlite3.connect(self.path, isolation_level=None, autocommit=mode)) as db:
                for operation in self.operations(db):
                    with self.assertRaisesRegex(ValueError, 'invalid transaction context'):
                        operation()
                    self.assertEqual(db.in_transaction, not mode)
            self.assert_unchanged()

    def test_owned_review_and_completion_survive_reopen(self):
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.review(db, 'r1', OLD, 'correct').new_reservation, 'r1')
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('correction_pending', OLD, 1))
            self.assertEqual(sim.corrected(db, 'r1', OLD, NEW).current, ('review', NEW, 1))
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('review', NEW, 1))
            self.assertTrue(sim.corrected(db, 'r1', OLD, NEW).replay)
            self.assertEqual(sim.cancel(db), ('cancelled', NEW, 1))
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('cancelled', NEW, 1))
            self.assertEqual(db.execute('SELECT count(*) FROM review_sim_events').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT count(*) FROM review_sim_completions').fetchone()[0], 1)


class HandoffTransactionContextTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        import hmac
        import json
        import handoff_simulation as bridge
        import webhook_simulation as receiver
        self.bridge = bridge
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'handoff.sqlite3'
        raw = json.dumps({'action': 'labeled', 'repository': {'id': receiver.REPO_ID},
                          'sender': {'id': receiver.SENDER_ID}, 'issue': {'number': 52},
                          'label': {'name': receiver.LABEL}}).encode()
        secret = b'synthetic-test-only'
        signature = 'sha256=' + hmac.new(secret, raw, hashlib.sha256).hexdigest()
        with closing(bridge.open_store(self.path)) as db:
            self.assertEqual(receiver.receive(db, raw, signature, 'issues',
                             'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa', secret, True), (200, 'queued'))
            self.assertEqual(receiver.process(db)[0], 'review')

    def assert_no_handoff(self):
        with closing(self.bridge.open_store(self.path)) as db:
            self.assertIsNone(sim.status(db))
            self.assertEqual(db.execute('SELECT count(*) FROM sim_handoff').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT count(*) FROM sim_jobs').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT count(*) FROM sim_deliveries').fetchone()[0], 1)

    @unittest.skipUnless(hasattr(sqlite3, 'LEGACY_TRANSACTION_CONTROL'), 'requires Python 3.12+')
    def test_explicit_autocommit_modes_cannot_claim_handoff(self):
        for mode in (True, False):
            with self.subTest(mode=mode), closing(sqlite3.connect(self.path, isolation_level=None, autocommit=mode)) as db:
                with self.assertRaisesRegex(ValueError, 'handoff requires its own transaction'):
                    self.bridge.handoff(db)
                self.assertEqual(db.in_transaction, not mode)
            self.assert_no_handoff()

    def test_caller_transaction_unchanged(self):
        with closing(self.bridge.open_store(self.path)) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE caller_work (value INTEGER)')
            db.execute('INSERT INTO caller_work VALUES (1)')
            with self.assertRaisesRegex(ValueError, 'handoff requires its own transaction'):
                self.bridge.handoff(db)
            self.assertTrue(db.in_transaction)
            self.assertEqual(db.execute('SELECT value FROM caller_work').fetchone(), (1,))
            db.rollback()
        self.assert_no_handoff()

    def test_owned_handoff_commits_and_replays(self):
        with closing(self.bridge.open_store(self.path)) as db:
            initial = self.bridge.handoff(db)
            self.assertTrue(initial.created)
        with closing(self.bridge.open_store(self.path)) as db:
            replay = self.bridge.handoff(db)
            self.assertFalse(replay.created)
            self.assertEqual(replay.current, initial.current)
            self.assertEqual(db.execute('SELECT count(*) FROM sim_handoff').fetchone()[0], 1)
