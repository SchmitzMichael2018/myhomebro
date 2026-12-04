import concurrent.futures
from contextlib import closing
from dataclasses import replace
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest

import signal_fixture as fixture

BODY = 'synthetic fixed signal; never interpreted'
GRANT = fixture.Grant('a'*32, 123, hashlib.sha256(BODY.encode()).hexdigest(), 100, 100, 200, 'b'*40)
SIGNAL = fixture.Signal(fixture.REPO_ID, fixture.ISSUE_NUMBER, 123, BODY, 100, 100)


class SignalFixtureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'fixture.db'
        self.db = fixture.open_store(self.path)
        self.addCleanup(self.db.close)

    def claim(self, grant=GRANT, signal=SIGNAL, now=150, **kwargs):
        return fixture.claim(self.db, grant, signal, now, **kwargs)

    def count(self):
        return self.db.execute('SELECT count(*) FROM fixture_signal_claims').fetchone()[0]

    def test_disabled_and_exact_match(self):
        self.assertFalse(self.claim())
        self.assertFalse(self.claim(enabled=1))
        self.assertEqual(self.count(), 0)
        self.assertTrue(self.claim(enabled=True))
        self.assertEqual(self.count(), 1)

    def test_wrong_scope_and_edit(self):
        for change in ({'repo_id': 1}, {'issue_number': 52}, {'comment_id': 124},
                       {'body': BODY+'!'}, {'updated': 101}, {'created': 99}, {'comment_id': True}):
            with self.subTest(change=change):
                self.assertFalse(self.claim(signal=replace(SIGNAL, **change), enabled=True))
        self.assertEqual(self.count(), 0)

    def test_expired_future_or_edited_grant(self):
        for now in (99, 200, 201, True):
            self.assertFalse(self.claim(now=now, enabled=True))
        self.assertFalse(self.claim(grant=replace(GRANT, updated=101),
                                    signal=replace(SIGNAL, updated=101), enabled=True))
        self.assertEqual(self.count(), 0)

    def test_malformed_and_oversized(self):
        for body in (None, '\ud800', 'a'*(fixture.MAX_BODY+1), '\u00e9'*fixture.MAX_BODY):
            self.assertFalse(self.claim(signal=replace(SIGNAL, body=body), enabled=True))
        for grant in (replace(GRANT, source_sha='bad'), replace(GRANT, run_id='bad'),
                      replace(GRANT, body_sha256='bad')):
            self.assertFalse(self.claim(grant=grant, enabled=True))
        self.assertEqual(self.count(), 0)

    def test_replay_restart_and_reissued_grant(self):
        self.assertTrue(self.claim(enabled=True))
        with closing(fixture.open_store(self.path)) as reopened:
            self.assertFalse(fixture.claim(reopened, GRANT, SIGNAL, 151, enabled=True))
            self.assertFalse(fixture.claim(reopened, replace(GRANT, run_id='c'*32), SIGNAL, 151, enabled=True))
        self.assertEqual(self.count(), 1)

    def test_parallel_claims(self):
        def attempt(_):
            with closing(fixture.open_store(self.path)) as db:
                return fixture.claim(db, GRANT, SIGNAL, 150, enabled=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt, range(16))), 1)
        self.assertEqual(self.count(), 1)

    def test_busy_writer_and_retry(self):
        self.db.execute('PRAGMA busy_timeout=0')
        with closing(fixture.open_store(self.path)) as other:
            other.execute('BEGIN IMMEDIATE')
            with self.assertRaises(sqlite3.OperationalError):
                self.claim(enabled=True)
            self.assertFalse(self.db.in_transaction)
            other.execute('ROLLBACK')
        self.assertEqual(self.count(), 0)
        self.assertTrue(self.claim(enabled=True))

    def test_caller_transaction_preserved(self):
        self.db.execute('BEGIN')
        with self.assertRaises(ValueError):
            self.claim(enabled=True)
        self.assertTrue(self.db.in_transaction)
        self.db.execute('ROLLBACK')
        self.assertEqual(self.count(), 0)


if __name__ == '__main__':
    unittest.main()
