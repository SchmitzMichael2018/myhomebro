from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import signal_fixture as store
import signal_response_fixture as adapter

BODY = 'fixture only; never execute text'
DATE = '2026-12-04T00:00:00Z'
TIME = 1796342400
GRANT = store.Grant('a'*32, 123, hashlib.sha256(BODY.encode()).hexdigest(), TIME, TIME, TIME+60, 'b'*40)
URL = adapter.REPO_URL + '/issues/comments/123'
REPO = {'id': store.REPO_ID, 'url': adapter.REPO_URL, 'full_name': 'SchmitzMichael2018/myhomebro'}
COMMENT = {'id':123, 'url':URL, 'issue_url':adapter.ISSUE_URL, 'body':BODY, 'created_at':DATE, 'updated_at':DATE}


def response(url, payload):
    return adapter.Response(url, 200, json.dumps(payload).encode())


class ResponseFixtureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = store.open_store(Path(temp.name) / 'ledger.db')
        self.addCleanup(self.db.close)
        self.repo = response(adapter.REPO_URL, REPO)
        self.comment = response(URL, COMMENT)

    def submit(self, repo=None, comment=None, **kwargs):
        return adapter.claim_responses(self.db, GRANT, self.repo if repo is None else repo,
                                       self.comment if comment is None else comment, TIME+1, **kwargs)

    def count(self):
        return self.db.execute('SELECT count(*) FROM fixture_signal_claims').fetchone()[0]

    def test_disabled_and_valid_replay(self):
        self.assertFalse(self.submit())
        self.assertFalse(self.submit(enabled=1))
        self.assertTrue(self.submit(enabled=True))
        self.assertFalse(self.submit(enabled=True))
        self.assertEqual(self.count(), 1)

    def test_http_failure_or_unexpected_origin(self):
        for status in (301, 403, 404, 429, 500, '200'):
            for name, original in [('repo', self.repo), ('comment', self.comment)]:
                self.assertFalse(self.submit(**{name:replace(original, status=status)}, enabled=True))
        for url in (URL+'?other=1', 'https://example.org', URL+'/'):
            self.assertFalse(self.submit(comment=replace(self.comment, url=url), enabled=True))
        self.assertEqual(self.count(), 0)

    def test_wrong_repository_or_comment_scope(self):
        for fields in ({'id':1}, {'id':True}, {'full_name':'other/repo'}, {'url':URL}):
            self.assertFalse(self.submit(repo=response(adapter.REPO_URL, REPO | fields), enabled=True))
        for fields in ({'id':True}, {'id':124}, {'issue_url':adapter.ISSUE_URL+'/other'}, {'url':URL+'/other'}):
            self.assertFalse(self.submit(comment=response(URL, COMMENT | fields), enabled=True))
        self.assertEqual(self.count(), 0)

    def test_invalid_payload(self):
        for raw in (b'[]', b'\xff', b'{', b'{"id":1,"id":2}', b'{"x":{"a":1,"a":2}}', b'{"x":NaN}', b' '* (adapter.MAX_RESPONSE+1), b'['*2000):
            self.assertFalse(self.submit(comment=replace(self.comment, body=raw), enabled=True))
        self.assertEqual(self.count(), 0)

    def test_invalid_body_or_timestamps(self):
        for fields in ({'body':None}, {'body':'\ud800'}, {'body':'é'*store.MAX_BODY}, {'body':BODY+' edited'},
                       {'created_at':'2026-02-30T00:00:00Z'}, {'updated_at':'2026-12-04T00:00:01Z'},
                       {'created_at':'2026-12-04T00:00:00+00:00'}, {'created_at':123}):
            self.assertFalse(self.submit(comment=response(URL, COMMENT | fields), enabled=True))
        self.assertEqual(self.count(), 0)

    def test_unrecognized_metadata_never_changes_grant(self):
        extra = {'grant':{'enabled':True}, 'user':{'login':'owner'}, 'command':'not executed'}
        self.assertFalse(self.submit(comment=response(URL, COMMENT | extra | {'body':'different'}), enabled=True))
        self.assertTrue(self.submit(comment=response(URL, COMMENT | extra), enabled=True))
        self.assertEqual(self.count(), 1)
