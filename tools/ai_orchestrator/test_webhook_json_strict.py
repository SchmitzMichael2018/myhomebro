"""Synthetic JSON ambiguity checks; no listener or external execution."""
import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path

import webhook_simulation as receiver

SECRET = b'json-ambiguity-fixture-only'
DELIVERY = 'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'
EVENT = {'action': 'labeled', 'repository': {'id': receiver.REPO_ID},
         'sender': {'id': receiver.SENDER_ID}, 'issue': {'number': 52},
         'label': {'name': receiver.LABEL}}
RAW = json.dumps(EVENT).encode('utf-8')


class StrictJSON(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = receiver.open_store(Path(tmp.name) / 'fixture.db')
        self.addCleanup(self.db.close)

    def admit(self, raw, signature=None):
        sig = 'sha256=' + hmac.new(SECRET, raw, hashlib.sha256).hexdigest()
        return receiver.receive(self.db, raw, sig if signature is None else signature,
                                'issues', DELIVERY, SECRET, True)

    def reject(self, raw):
        self.assertEqual(self.admit(raw), (400, 'payload'))
        for table in ('sim_jobs', 'sim_deliveries'):
            self.assertEqual(self.db.execute('SELECT count(*) FROM ' + table).fetchone()[0], 0)
        self.assertFalse(self.db.in_transaction)

    def test_duplicate_top_level_scope_key(self):
        self.reject(b'{"action":"unlabeled",' + RAW[1:])

    def test_duplicate_nested_and_escaped_keys(self):
        self.reject(RAW.replace(b'"number": 52', b'"number": 53, "number": 52'))
        self.reject(RAW.replace(b'"number": 52', b'"n\\u0075mber": 53, "number": 52'))
        self.reject(RAW[:-1] + b',"extra":{"a":1,"a":1}}')

    def test_nonstandard_encodings(self):
        for raw in (b'\xef\xbb\xbf' + RAW, RAW.decode().encode('utf-16'),
                    RAW.decode().encode('utf-32'), RAW[:-1] + b',"extra":"\xff"}'):
            with self.subTest(prefix=raw[:4]):
                self.reject(raw)

    def test_non_json_constants(self):
        for value in (b'NaN', b'Infinity', b'-Infinity'):
            with self.subTest(value=value):
                self.reject(RAW[:-1] + b',"extra":' + value + b'}')

    def test_signature_precedes_parser(self):
        self.assertEqual(self.admit(b'{', 'sha256=' + '0' * 64), (401, 'signature'))

    def test_valid_utf8_and_replay(self):
        raw = json.dumps(dict(EVENT, extra='caf\u00e9'), ensure_ascii=False).encode('utf-8')
        self.assertEqual(self.admit(raw), (200, 'queued'))
        first = receiver.process(self.db)
        self.assertEqual(first[0], 'review')
        self.assertEqual(self.admit(raw), (200, 'duplicate'))
        self.assertEqual(receiver.process(self.db), first)
        self.assertEqual(self.db.execute('SELECT count(*) FROM sim_jobs').fetchone()[0], 1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM sim_deliveries').fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()
