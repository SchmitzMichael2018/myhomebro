import concurrent.futures
from contextlib import closing
import hashlib
import hmac
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import handoff_simulation as bridge
import review_simulation as review
import webhook_simulation as receiver


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'fixture.db'
        self.db = bridge.open_store(self.path)
        self.addCleanup(self.db.close)
        self.initial = bridge.INITIAL_REVISION

    def admit(self, delivery='aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'):
        raw = json.dumps({'action': 'labeled', 'repository': {'id': receiver.REPO_ID},
                          'sender': {'id': receiver.SENDER_ID}, 'issue': {'number': 52},
                          'label': {'name': receiver.LABEL}}).encode()
        key = b'fixture-only'
        sig = 'sha256=' + hmac.new(key, raw, hashlib.sha256).hexdigest()
        return receiver.receive(self.db, raw, sig, 'issues', delivery, key, True)

    def ready(self):
        self.assertEqual(self.admit(), (200, 'queued'))
        self.assertEqual(receiver.process(self.db), ('review', bridge.EXPECTED_RESULT))

    def snapshot(self):
        return tuple(self.db.execute('SELECT * FROM ' + table + ' ORDER BY 1').fetchall()
                     for table in ('sim_jobs', 'sim_deliveries', 'sim_handoff', 'review_sim',
                                   'review_sim_events', 'review_sim_completions'))

    def reject_unchanged(self):
        before = self.snapshot()
        with self.assertRaises(ValueError):
            bridge.handoff(self.db)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.db.in_transaction)

    def test_complete_cycle_and_replay(self):
        self.ready()
        self.assertEqual(bridge.handoff(self.db), (True, ('review', self.initial, 0)))
        reservation = review.review(self.db, 'fix-1', self.initial, 'correct').new_reservation
        self.assertEqual(reservation, 'fix-1')
        updated = '2' * 40
        review.corrected(self.db, reservation, self.initial, updated)
        self.assertEqual(bridge.handoff(self.db), (False, ('review', updated, 1)))
        review.review(self.db, 'pass-1', updated, 'pass')
        before = self.snapshot()
        self.assertEqual(self.admit(), (200, 'duplicate'))
        with closing(bridge.open_store(self.path)) as db:
            self.assertEqual(bridge.handoff(db), (False, ('review_complete', updated, 1)))
            self.assertEqual(receiver.process(db), ('review', bridge.EXPECTED_RESULT))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(tuple(map(len, before)), (1, 1, 1, 1, 2, 1))

    def test_concurrent_handoff(self):
        self.ready()
        def send(_):
            with closing(bridge.open_store(self.path)) as db:
                return bridge.handoff(db)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(send, range(8)))
        self.assertEqual(sum(r.created for r in receipts), 1)
        self.assertTrue(all(r.current == ('review', self.initial, 0) for r in receipts))
        self.assertEqual(tuple(map(len, self.snapshot())), (1, 1, 1, 1, 0, 0))

    def test_interruption_rolls_back_both_writes_then_recovers(self):
        self.ready()
        before = self.snapshot()
        self.db.execute("CREATE TRIGGER fail_handoff AFTER INSERT ON sim_handoff BEGIN SELECT RAISE(ABORT, 'fixture failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            bridge.handoff(self.db)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.db.in_transaction)
        self.db.execute('DROP TRIGGER fail_handoff')
        with closing(bridge.open_store(self.path)) as db:
            self.assertTrue(bridge.handoff(db).created)
        self.assertFalse(bridge.handoff(self.db).created)

    def test_reject_missing_queued_and_corrupt_receiver(self):
        self.reject_unchanged()
        self.admit()
        self.reject_unchanged()
        receiver.process(self.db)
        for field, value, original in [('base', 'bad', receiver.BASE),
                                       ('digest', 'bad', receiver.DIGEST),
                                       ('result', '{}', bridge.EXPECTED_RESULT)]:
            with self.subTest(field=field):
                self.db.execute('UPDATE sim_jobs SET ' + field + '=?', (value,))
                self.reject_unchanged()
                self.db.execute('UPDATE sim_jobs SET ' + field + '=?', (original,))
        self.db.execute('DELETE FROM sim_deliveries')
        self.reject_unchanged()

    def test_reject_orphan_or_changed_mapping(self):
        self.ready()
        review.start(self.db, self.initial)
        self.reject_unchanged()
        self.db.execute('DELETE FROM review_sim')
        self.db.execute('INSERT INTO sim_handoff VALUES (?,?,?,?,?)', bridge.PIN)
        self.reject_unchanged()
        self.db.execute('DELETE FROM sim_handoff')
        bridge.handoff(self.db)
        self.db.execute("UPDATE sim_handoff SET initial_revision='bad'")
        self.reject_unchanged()

    def test_reject_orphan_history_and_corrupt_snapshot(self):
        self.ready()
        self.db.execute("INSERT INTO review_sim_events VALUES ('orphan', ?, 'pass', 'review_complete')", (self.initial,))
        self.reject_unchanged()
        self.db.execute('DELETE FROM review_sim_events')
        bridge.handoff(self.db)
        self.db.execute('UPDATE review_sim SET corrections=99')
        self.reject_unchanged()
