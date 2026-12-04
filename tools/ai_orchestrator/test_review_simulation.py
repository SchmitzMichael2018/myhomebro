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
        self.assertEqual(sim.review(self.db, 'r1', 'a' * 40, 'pass'), 'review_complete')
        self.assertEqual(sim.status(self.db), ('review_complete', 'a' * 40, 0))
        with self.assertRaises(ValueError):
            sim.review(self.db, 'r2', 'a' * 40, 'correct')

    def test_three_corrections_then_escalation(self):
        for i, (old, new) in enumerate(zip('abc', 'bcd'), 1):
            self.assertEqual(sim.review(self.db, f'r{i}', old * 40, 'correct'), 'correction_pending')
            sim.corrected(self.db, old * 40, new * 40)
        self.assertEqual(sim.review(self.db, 'r4', 'd' * 40, 'correct'), 'owner_escalation')
        self.assertEqual(sim.status(self.db), ('owner_escalation', 'd' * 40, 3))

    def test_replay_after_reopen_does_not_reserve_attempt(self):
        self.assertEqual(sim.review(self.db, 'r1', 'a' * 40, 'correct'), 'correction_pending')
        sim.corrected(self.db, 'a' * 40, 'b' * 40)
        with closing(sim.open_store(self.path)) as db:
            self.assertEqual(sim.review(db, 'r1', 'a' * 40, 'correct'), 'correction_pending')
            self.assertEqual(sim.status(db), ('review', 'b' * 40, 1))
            with self.assertRaises(ValueError):
                sim.review(db, 'r1', 'a' * 40, 'pass')
            with self.assertRaises(ValueError):
                sim.review(db, 'r2', 'a' * 40, 'pass')

    def test_concurrent_duplicate_review(self):
        def send(_):
            with closing(sim.open_store(self.path)) as db:
                return sim.review(db, 'r1', 'a' * 40, 'correct')
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(list(pool.map(send, range(8))), ['correction_pending'] * 8)
        self.assertEqual(sim.status(self.db), ('correction_pending', 'a' * 40, 1))
        self.assertEqual(self.db.execute('SELECT count(*) FROM review_sim_events').fetchone()[0], 1)

    def test_scope_violation_is_terminal(self):
        self.assertEqual(sim.review(self.db, 'r1', 'a' * 40, 'scope_violation'), 'owner_escalation')
        with self.assertRaises(ValueError):
            sim.corrected(self.db, 'a' * 40, 'b' * 40)
        self.assertEqual(sim.status(self.db), ('owner_escalation', 'a' * 40, 0))

    def test_cannot_reuse_revision(self):
        sim.review(self.db, 'r1', 'a' * 40, 'correct')
        sim.corrected(self.db, 'a' * 40, 'b' * 40)
        sim.review(self.db, 'r2', 'b' * 40, 'correct')
        with self.assertRaises(ValueError):
            sim.corrected(self.db, 'b' * 40, 'a' * 40)
        self.assertEqual(sim.status(self.db), ('correction_pending', 'b' * 40, 2))


if __name__ == '__main__':
    unittest.main()
