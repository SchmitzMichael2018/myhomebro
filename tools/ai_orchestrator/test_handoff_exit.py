"""Local-only abrupt-exit fixtures; no worker, credentials, or network."""
from contextlib import closing
import hashlib
import hmac
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import handoff_simulation as bridge
import webhook_simulation as receiver
import review_simulation as review

TABLES = ('sim_jobs', 'sim_deliveries', 'sim_handoff', 'review_sim',
          'review_sim_events', 'review_sim_completions')
DELIVERY = 'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'
CHILD = r'''
import os, sqlite3, sys
sys.path.insert(0, sys.argv[1])
import handoff_simulation as bridge
path, phase = sys.argv[2:]
if phase == 'schema':
    # Exit at the actual boundary between the two schema initializers.
    bridge.receiver.open_store = lambda unused: os._exit(73)
    bridge.open_store(path)
else:
    class CrashConnection(sqlite3.Connection):
        def commit(self):
            assert self.in_transaction
            assert self.execute('SELECT count(*) FROM sim_handoff').fetchone() == (1,)
            assert self.execute('SELECT count(*) FROM review_sim').fetchone() == (1,)
            if phase == 'before':
                os._exit(73)
            super().commit()
            os._exit(74)
    db = sqlite3.connect(path, timeout=2, isolation_level=None, factory=CrashConnection)
    db.execute('PRAGMA synchronous=FULL')
    db.execute('PRAGMA foreign_keys=ON')
    bridge.handoff(db)
raise AssertionError('exit boundary not reached')
'''


def counts(db):
    return tuple(db.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in TABLES)


def admit(db):
    raw = json.dumps({'action': 'labeled', 'repository': {'id': receiver.REPO_ID},
                      'sender': {'id': receiver.SENDER_ID}, 'issue': {'number': 52},
                      'label': {'name': receiver.LABEL}}).encode()
    key = b'fixture-only'
    sig = 'sha256=' + hmac.new(key, raw, hashlib.sha256).hexdigest()
    return receiver.receive(db, raw, sig, 'issues', DELIVERY, key, True)


class HandoffExitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'fixture.db'

    def child(self, phase, expected):
        proc = subprocess.run([sys.executable, '-I', '-c', CHILD,
                               str(Path(__file__).resolve().parent), str(self.path), phase],
                              env={}, capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, expected, proc.stderr.decode(errors='replace'))

    def ready(self):
        with closing(bridge.open_store(self.path)) as db:
            self.assertEqual(admit(db), (200, 'queued'))
            self.assertEqual(receiver.process(db), ('review', bridge.EXPECTED_RESULT))
            self.assertEqual(counts(db), (1, 1, 0, 0, 0, 0))

    def test_exit_before_commit_rolls_back_and_retries(self):
        self.ready()
        self.child('before', 73)
        with closing(bridge.open_store(self.path)) as db:
            self.assertEqual(counts(db), (1, 1, 0, 0, 0, 0))
            self.assertTrue(bridge.handoff(db).created)
            self.assertFalse(bridge.handoff(db).created)
            self.assertEqual(counts(db), (1, 1, 1, 1, 0, 0))

    def test_exit_after_commit_recovers_without_second_handoff(self):
        self.ready()
        self.child('after', 74)
        with closing(bridge.open_store(self.path)) as db:
            self.assertEqual(counts(db), (1, 1, 1, 1, 0, 0))
            self.assertEqual(bridge.handoff(db), (False, ('review', bridge.INITIAL_REVISION, 0)))
            self.assertEqual(admit(db), (200, 'duplicate'))
            self.assertEqual(counts(db), (1, 1, 1, 1, 0, 0))

    def test_exit_between_schemas_does_not_admit(self):
        self.child('schema', 73)
        with closing(bridge.open_store(self.path)) as db:
            self.assertEqual(counts(db), (0, 0, 0, 0, 0, 0))
            with self.assertRaises(ValueError):
                bridge.handoff(db)
            self.assertEqual(counts(db), (0, 0, 0, 0, 0, 0))
            self.assertEqual(admit(db), (200, 'queued'))
            self.assertEqual(receiver.process(db), ('review', bridge.EXPECTED_RESULT))
            self.assertTrue(bridge.handoff(db).created)
            updated = '2' * 40
            reservation = review.review(db, 'fix-1', bridge.INITIAL_REVISION, 'correct').new_reservation
            review.corrected(db, reservation, bridge.INITIAL_REVISION, updated)
            review.review(db, 'pass-1', updated, 'pass')
        with closing(bridge.open_store(self.path)) as db:
            self.assertEqual(bridge.handoff(db), (False, ('review_complete', updated, 1)))
            self.assertEqual(counts(db), (1, 1, 1, 1, 2, 1))
            print('fixture counts:', counts(db), 'state:', review.status(db)[0])
