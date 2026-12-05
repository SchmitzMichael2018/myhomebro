"""Exercise real SQLite COMMIT contention without external services."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import review_simulation as sim

OLD, NEW = 'a' * 40, 'b' * 40


class ReviewCommitBusyTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'review.sqlite3'
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(db.execute('PRAGMA journal_mode=DELETE').fetchone(), ('delete',))

    def snapshot(self, db):
        return tuple(db.execute('SELECT * FROM ' + table).fetchall() for table in
                     ('review_sim', 'review_sim_events', 'review_sim_completions'))

    def contend(self, operation):
        with closing(sim.open_store(self.path)) as reader, closing(sim.open_store(self.path)) as writer:
            writer.execute('PRAGMA busy_timeout=0')
            before = self.snapshot(writer)
            reader.execute('BEGIN')
            self.assertEqual(self.snapshot(reader), before)
            trace = []
            writer.set_trace_callback(trace.append)
            with self.assertRaises(sqlite3.OperationalError) as caught:
                operation(writer)
            self.assertEqual(caught.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
            self.assertIn('COMMIT', trace)
            self.assertIn('ROLLBACK', trace)
            self.assertFalse(writer.in_transaction)
            self.assertEqual(self.snapshot(writer), before)
            self.assertEqual(self.snapshot(reader), before)
            reader.rollback()
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(self.snapshot(db), before)
            return operation(db)

    def test_start_commit_busy_then_retry(self):
        self.contend(lambda db: sim.start(db, OLD))
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('review', OLD, 0))
            self.assertEqual(len(self.snapshot(db)[0]), 1)

    def test_review_commit_busy_then_retry(self):
        with closing(sim.open_store(self.path)) as db:
            sim.start(db, OLD)
        result = self.contend(lambda db: sim.review(db, 'r1', OLD, 'correct'))
        self.assertEqual(result.new_reservation, 'r1')
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('correction_pending', OLD, 1))
            self.assertTrue(sim.review(db, 'r1', OLD, 'correct').replay)
            self.assertEqual(len(self.snapshot(db)[1]), 1)

    def test_completion_commit_busy_then_retry(self):
        with closing(sim.open_store(self.path)) as db:
            sim.start(db, OLD)
            sim.review(db, 'r1', OLD, 'correct')
        result = self.contend(lambda db: sim.corrected(db, 'r1', OLD, NEW))
        self.assertFalse(result.replay)
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('review', NEW, 1))
            self.assertTrue(sim.corrected(db, 'r1', OLD, NEW).replay)
            self.assertEqual(len(self.snapshot(db)[2]), 1)

    def test_cancel_commit_busy_then_retry(self):
        with closing(sim.open_store(self.path)) as db:
            sim.start(db, OLD)
        self.assertEqual(self.contend(sim.cancel), ('cancelled', OLD, 0))
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.status(db), ('cancelled', OLD, 0))
            self.assertEqual(sim.cancel(db), ('cancelled', OLD, 0))
