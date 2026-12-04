import hashlib
import hmac
import io
import json
import tempfile
import unittest
from pathlib import Path
from webhook_simulation import application, open_store, process, receive, REPO_ID, SENDER_ID, LABEL, MAX_BODY

SECRET = b"synthetic-test-only"
DELIVERY = "aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa"
SECOND = "bbbbbbbb-bbbb-4bbb-bbbb-bbbbbbbbbbbb"


class WebhookSimulation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "new.db"
        self.db = open_store(self.path)
        self.addCleanup(self.db.close)
        self.event = {"action": "labeled", "repository": {"id": REPO_ID}, "sender": {"id": SENDER_ID}, "issue": {"number": 52}, "label": {"name": LABEL}}

    def signed(self, event=None):
        raw = json.dumps(self.event if event is None else event).encode()
        return raw, "sha256=" + hmac.new(SECRET, raw, hashlib.sha256).hexdigest()

    def admit(self, delivery=DELIVERY, event_type="issues", enabled=True, db=None, signature=None):
        raw, sig = self.signed()
        return receive(db or self.db, raw, signature if signature is not None else sig, event_type, delivery, SECRET, enabled)

    def count(self, table):
        return self.db.execute("SELECT count(*) FROM " + table).fetchone()[0]

    def test_restart_redelivery_and_relabel(self):
        self.assertEqual(self.admit(), (200, "queued"))
        other = open_store(self.path)
        self.addCleanup(other.close)
        first = process(other)
        self.assertEqual(first[0], "review")
        self.assertEqual(self.admit(db=other), (200, "duplicate"))
        self.assertEqual(self.admit(delivery=SECOND), (200, "duplicate"))
        self.assertEqual(process(self.db), first)
        self.assertEqual((self.count("sim_jobs"), self.count("sim_deliveries")), (1, 2))

    def test_disabled_and_signature(self):
        self.assertEqual(self.admit(enabled=False)[0], 503)
        self.assertEqual(self.admit(signature="sha256=" + "0" * 64)[0], 401)
        self.assertEqual(self.count("sim_jobs"), 0)

    def test_scope(self):
        for key, value in [("repository", {"id": 1}), ("sender", {"id": 1}), ("issue", {"number": 53}), ("label", {"name": "ai-ready"}), ("action", "unlabeled")]:
            with self.subTest(key=key):
                original = self.event[key]
                self.event[key] = value
                self.assertEqual(self.admit()[0], 403)
                self.event[key] = original
        self.assertEqual(self.admit(event_type="ping")[0], 403)
        self.assertEqual(self.count("sim_jobs"), 0)

    def test_ping(self):
        self.event = {"zen": "fixture", "repository": {"id": REPO_ID}, "sender": {"id": SENDER_ID}}
        self.assertEqual(self.admit(event_type="ping"), (200, "ping_noop"))
        self.assertEqual(self.count("sim_deliveries"), 0)

    def test_delivery_conflict(self):
        self.admit()
        self.event["extra"] = "changed signed body"
        self.assertEqual(self.admit()[0], 409)
        self.assertEqual(self.count("sim_deliveries"), 1)

    def test_rollback_before_commit_and_retry(self):
        self.db.execute("CREATE TRIGGER fail BEFORE INSERT ON sim_deliveries BEGIN SELECT RAISE(ABORT, 'fixture failure'); END")
        self.assertEqual(self.admit()[0], 503)
        self.assertEqual(self.count("sim_jobs"), 0)
        self.db.execute("DROP TRIGGER fail")
        self.assertEqual(self.admit(), (200, "queued"))

    def test_changed_pin_fails_closed(self):
        self.admit()
        self.db.execute("UPDATE sim_jobs SET digest='changed'")
        self.assertEqual(self.admit(delivery=SECOND)[0], 409)
        self.assertEqual(process(self.db)[0], "queued")

    def test_malformed(self):
        raw, sig = self.signed([])
        self.assertEqual(receive(self.db, raw, sig, "issues", DELIVERY, SECRET, True)[0], 400)
        self.assertEqual(self.admit(delivery="invalid")[0], 400)
        self.assertEqual(self.count("sim_jobs"), 0)

    def test_wsgi_bounds(self):
        raw, sig = self.signed()
        def request(enabled=True, **overrides):
            env = {"PATH_INFO": "/simulation/github", "REQUEST_METHOD": "POST", "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw), "HTTP_X_HUB_SIGNATURE_256": sig, "HTTP_X_GITHUB_EVENT": "issues", "HTTP_X_GITHUB_DELIVERY": DELIVERY}
            env.update(overrides)
            statuses = []
            application(self.path, SECRET, enabled)(env, lambda status, headers: statuses.append(int(status.split()[0])))
            return statuses[0]
        self.assertEqual(request(False), 503)
        self.assertEqual(request(CONTENT_LENGTH=str(MAX_BODY + 1)), 413)
        self.assertEqual(request(CONTENT_LENGTH=str(len(raw) + 1)), 400)
        self.assertEqual(request(CONTENT_LENGTH=""), 411)
        self.assertEqual(request(REQUEST_METHOD="GET"), 405)
        self.assertEqual(request(CONTENT_TYPE="text/plain"), 415)
        self.assertEqual(request(), 200)
        self.assertEqual(self.count("sim_jobs"), 1)
