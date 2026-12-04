"""Concurrent cancellation regression for the offline review ledger only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

import review_simulation as sim


class CancellationRaceTests(unittest.TestCase):
    def test_cancel_racing_completion_cannot_reopen_assignment(self):
        old, new = 'a' * 40, 'b' * 40
        for trial in range(16):
            with self.subTest(trial=trial), TemporaryDirectory() as directory:
                path = Path(directory) / 'review.sqlite3'
                with closing(sim.open_store(path)) as db:
                    sim.start(db, old)
                    self.assertEqual(sim.review(db, 'r1', old, 'correct').new_reservation, 'r1')
                barrier = Barrier(2, timeout=5)

                def cancel():
                    with closing(sim.open_store(path)) as db:
                        barrier.wait()
                        return sim.cancel(db)

                def complete():
                    with closing(sim.open_store(path)) as db:
                        barrier.wait()
                        try:
                            return sim.corrected(db, 'r1', old, new)
                        except ValueError as exc:
                            self.assertEqual(str(exc), 'stale or inactive correction')
                            return None

                with ThreadPoolExecutor(max_workers=2) as pool:
                    cancelled = pool.submit(cancel)
                    completed = pool.submit(complete)
                    cancellation = cancelled.result(timeout=10)
                    completion = completed.result(timeout=10)
                expected = ('cancelled', new if completion is not None else old, 1)
                self.assertEqual(cancellation, expected)
                with closing(sim.open_store(path)) as db:
                    self.assertEqual(sim.status(db), expected)
                    self.assertEqual(sim.cancel(db), expected)
                    replay = sim.review(db, 'r1', old, 'correct')
                    self.assertEqual(replay, sim.Receipt('correction_pending', True, expected))
                    if completion is None:
                        with self.assertRaisesRegex(ValueError, 'stale or inactive correction'):
                            sim.corrected(db, 'r1', old, new)
                    else:
                        self.assertEqual(completion, sim.Receipt('review', False, ('review', new, 1)))
                        self.assertEqual(sim.corrected(db, 'r1', old, new), sim.Receipt('review', True, expected))
                    with self.assertRaisesRegex(ValueError, 'stale or inactive review'):
                        sim.review(db, 'r2', expected[1], 'correct')
                    self.assertEqual(db.execute('SELECT count(*) FROM review_sim_completions').fetchone()[0], int(completion is not None))
                    self.assertEqual(db.execute('SELECT count(*) FROM review_sim_events').fetchone()[0], 1)
                    self.assertEqual(sim.status(db), expected)
