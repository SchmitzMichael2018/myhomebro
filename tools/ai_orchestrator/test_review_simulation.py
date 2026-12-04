import concurrent.futures
from contextlib import closing
from pathlib import Path
import tempfile
import unittest

import review_simulation as sim


class ReviewSimulationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'fixture.sqlite3'
        self.db = sim.open_store(self.path)
        self.addCleanup(self.db.close)
        sim.start(self.db, 'a' * 40)

    def test_pass_is_review_only(self):
        self.assertEqual(sim.review(self.db, 'r1', 'a' * 40, 'pass').outcome, 'review_complete')
        self.assertEqual(sim.status(self.db), ('review_complete', 'a' * 40, 0))
        with self.assertRaises(ValueError):
            sim.review(self.db, 'r2', 'a' * 40, 'correct')

    def test_three_corrections_then_escalation(self):
        for i, (old, new) in enumerate(zip('abc', 'bcd'), 1):
            receipt = sim.review(self.db, f'r{i}', old * 40, 'correct')
            self.assertEqual(receipt.new_reservation, f'r{i}')
            sim.corrected(self.db, receipt.new_reservation, old * 40, new * 40)
        receipt = sim.review(self.db, 'r4', 'd' * 40, 'correct')
        self.assertEqual(receipt.outcome, 'owner_escalation')
        self.assertIsNone(receipt.new_reservation)
        self.assertEqual(sim.status(self.db), ('owner_escalation', 'd' * 40, 3))

    def test_replay_after_reopen_does_not_reserve_attempt(self):
        self.assertEqual(sim.review(self.db, 'r1', 'a' * 40, 'correct').new_reservation, 'r1')
        sim.corrected(self.db, 'r1', 'a' * 40, 'b' * 40)
        with closing(sim.open_store(self.path)) as db:
            receipt = sim.review(db, 'r1', 'a' * 40, 'correct')
            self.assertEqual(receipt, sim.Receipt('correction_pending', True, ('review', 'b' * 40, 1)))
            with self.assertRaises(ValueError):
                sim.review(db, 'r1', 'a' * 40, 'pass')
            with self.assertRaises(ValueError):
                sim.review(db, 'r2', 'a' * 40, 'pass')

    def test_concurrent_duplicate_review(self):
        def send(_):
            with closing(sim.open_store(self.path)) as db:
                return sim.review(db, 'r1', 'a' * 40, 'correct')
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(send, range(8)))
        self.assertEqual(sum(not r.replay for r in results), 1)
        self.assertEqual(sum(r.new_reservation == 'r1' for r in results), 1)
        self.assertEqual(sim.status(self.db), ('correction_pending', 'a' * 40, 1))
        self.assertEqual(self.db.execute('SELECT count(*) FROM review_sim_events').fetchone()[0], 1)

    def test_scope_violation_is_terminal(self):
        self.assertEqual(sim.review(self.db, 'r1', 'a' * 40, 'scope_violation').outcome, 'owner_escalation')
        with self.assertRaises(ValueError):
            sim.corrected(self.db, 'r1', 'a' * 40, 'b' * 40)
        self.assertEqual(sim.cancel(self.db), ('owner_escalation', 'a' * 40, 0))

    def test_cannot_reuse_revision(self):
        sim.review(self.db, 'r1', 'a' * 40, 'correct')
        sim.corrected(self.db, 'r1', 'a' * 40, 'b' * 40)
        sim.review(self.db, 'r2', 'b' * 40, 'correct')
        with self.assertRaises(ValueError):
            sim.corrected(self.db, 'r2', 'b' * 40, 'a' * 40)
        self.assertEqual(sim.status(self.db), ('correction_pending', 'b' * 40, 2))

    def test_completion_replay_conflict_and_stale_after_reopen(self):
        sim.review(self.db, 'r1', 'a' * 40, 'correct')
        self.assertFalse(sim.corrected(self.db, 'r1', 'a' * 40, 'b' * 40).replay)
        sim.review(self.db, 'r2', 'b' * 40, 'correct')
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.corrected(db, 'r1', 'a' * 40, 'b' * 40), sim.Receipt('review', True, ('correction_pending', 'b' * 40, 2)))
            with self.assertRaises(ValueError):
                sim.corrected(db, 'r1', 'a' * 40, 'c' * 40)
            with self.assertRaises(ValueError):
                sim.corrected(db, 'unknown', 'b' * 40, 'c' * 40)
            self.assertEqual(db.execute('SELECT count(*) FROM review_sim_completions').fetchone()[0], 1)

    def test_concurrent_duplicate_completion(self):
        sim.review(self.db, 'r1', 'a' * 40, 'correct')
        def send(_):
            with closing(sim.open_store(self.path)) as db:
                return sim.corrected(db, 'r1', 'a' * 40, 'b' * 40)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(send, range(8)))
        self.assertEqual(sum(not r.replay for r in results), 1)
        self.assertEqual(sim.status(self.db), ('review', 'b' * 40, 1))
        self.assertEqual(self.db.execute('SELECT count(*) FROM review_sim_completions').fetchone()[0], 1)

    def test_cancel_pending_survives_reopen_and_replay(self):
        sim.review(self.db, 'r1', 'a' * 40, 'correct')
        expected = ('cancelled', 'a' * 40, 1)
        self.assertEqual(sim.cancel(self.db), expected)
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.cancel(db), expected)
            sim.start(db, 'a' * 40)
            self.assertEqual(sim.review(db, 'r1', 'a' * 40, 'correct'), sim.Receipt('correction_pending', True, expected))
            with self.assertRaises(ValueError):
                sim.corrected(db, 'r1', 'a' * 40, 'b' * 40)
            with self.assertRaises(ValueError):
                sim.review(db, 'r2', 'a' * 40, 'pass')
            self.assertEqual(sim.status(db), expected)
            self.assertEqual(db.execute('SELECT count(*) FROM review_sim_completions').fetchone()[0], 0)

    def test_cancel_after_completion_does_not_reopen_on_replay(self):
        sim.review(self.db, 'r1', 'a' * 40, 'correct')
        sim.corrected(self.db, 'r1', 'a' * 40, 'b' * 40)
        expected = ('cancelled', 'b' * 40, 1)
        self.assertEqual(sim.cancel(self.db), expected)
        self.assertEqual(sim.corrected(self.db, 'r1', 'a' * 40, 'b' * 40), sim.Receipt('review', True, expected))
        self.assertEqual(sim.status(self.db), expected)

    def test_cancel_review_and_preserve_terminal_pass(self):
        self.assertEqual(sim.cancel(self.db), ('cancelled', 'a' * 40, 0))
        with self.assertRaises(ValueError):
            sim.review(self.db, 'r1', 'a' * 40, 'pass')
        with closing(sim.open_store(':memory:')) as db:
            sim.start(db, 'a' * 40)
            sim.review(db, 'r1', 'a' * 40, 'pass')
            self.assertEqual(sim.cancel(db), ('review_complete', 'a' * 40, 0))


if __name__ == '__main__':
    unittest.main()
