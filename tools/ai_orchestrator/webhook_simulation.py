"""Isolated simulation admission; no listener, subprocess, or external execution."""
import hashlib
import hmac
import json
import re
import sqlite3
from contextlib import closing

REPO_ID = 969470600
SENDER_ID = 206816186
LABEL = "ai-simulation-only"
ASSIGNMENT = "MHB-WEBHOOK-SIM-001"
BASE = "a8a8dbbe9af7469f84f4ca8f4946ef8e4a652d95"
SPEC = {"id": ASSIGNMENT, "base": BASE, "mode": "simulation", "budget_cents": 0}
DIGEST = hashlib.sha256(json.dumps(SPEC, sort_keys=True).encode()).hexdigest()
MAX_BODY = 256 * 1024
MAX_RECEIPTS = 1000


def open_store(path):
    # Explicit legacy mode keeps BEGIN/commit semantics stable on Python 3.12+.
    options = ({"autocommit": sqlite3.LEGACY_TRANSACTION_CONTROL}
               if hasattr(sqlite3, "LEGACY_TRANSACTION_CONTROL") else {})
    db = sqlite3.connect(path, timeout=2, isolation_level=None, **options)
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("CREATE TABLE IF NOT EXISTS sim_jobs (id TEXT PRIMARY KEY, base TEXT NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL, result TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS sim_deliveries (id TEXT PRIMARY KEY, body_hash TEXT NOT NULL, job_id TEXT NOT NULL REFERENCES sim_jobs(id))")
        return db
    except BaseException:
        db.close()
        raise


def _unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def _reject_constant(value):
    raise ValueError("non-JSON constant")


def _owns_transaction_context(db):
    # Connections are not shared across concurrent callers. Reject caller-owned
    # transactions and explicit autocommit modes before any ledger mutation.
    return (not db.in_transaction and db.isolation_level is None and
            getattr(db, "autocommit", -1) == -1)


def _validate(raw, signature, event_type, delivery, secret, enabled=False):
    if enabled is not True or not isinstance(secret, bytes) or not secret:
        return 503, "disabled"
    if not isinstance(raw, bytes) or len(raw) > MAX_BODY:
        return 413, "body_limit"
    if not isinstance(signature, str) or not re.fullmatch(r"sha256=[0-9a-f]{64}", signature):
        return 401, "signature"
    expected = "sha256=" + hmac.new(secret, raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return 401, "signature"
    if not isinstance(delivery, str) or not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", delivery):
        return 400, "delivery"
    try:
        event = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                           parse_constant=_reject_constant)
        if type(event) is not dict:
            return 400, "payload"
        repo = event.get("repository", {}).get("id")
        sender = event.get("sender", {}).get("id")
        if type(repo) is not int or repo != REPO_ID or type(sender) is not int or sender != SENDER_ID:
            return 403, "scope"
        if event_type == "ping" and "zen" in event and "issue" not in event:
            return 200, "ping_noop"
        issue = event.get("issue", {}).get("number")
        if (event_type, event.get("action"), issue, event.get("label", {}).get("name")) != ("issues", "labeled", 52, LABEL) or type(issue) is not int:
            return 403, "scope"
    except (ValueError, AttributeError, RecursionError):
        return 400, "payload"
    return None


def receive(db, raw, signature, event_type, delivery, secret, enabled=False):
    """Return a status/code pair. Success for an issue follows durable commit."""
    terminal = _validate(raw, signature, event_type, delivery, secret, enabled)
    if terminal is not None:
        return terminal
    return _admit_validated(db, raw, delivery.lower())


def _admit_validated(db, raw, delivery):
    if not _owns_transaction_context(db):
        return 503, "transaction_context"
    body_hash = hashlib.sha256(raw).hexdigest()
    try:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT body_hash,job_id FROM sim_deliveries WHERE id=?", (delivery,)).fetchone()
        job = db.execute("SELECT base,digest FROM sim_jobs WHERE id=?", (ASSIGNMENT,)).fetchone()
        if (prior and prior != (body_hash, ASSIGNMENT)) or (job and job != (BASE, DIGEST)) or (prior and not job):
            db.rollback()
            return 409, "conflict"
        # Serialize the capacity decision with admission; never evict receipts.
        if not prior and db.execute("SELECT count(*) FROM sim_deliveries").fetchone()[0] >= MAX_RECEIPTS:
            db.rollback()
            return 503, "receipt_capacity"
        if not job:
            db.execute("INSERT INTO sim_jobs VALUES (?,?,?,?,NULL)", (ASSIGNMENT, BASE, DIGEST, "queued"))
        if not prior:
            db.execute("INSERT INTO sim_deliveries VALUES (?,?,?)", (delivery, body_hash, ASSIGNMENT))
        db.commit()
        return 200, "duplicate" if job else "queued"
    except sqlite3.Error:
        if db.in_transaction:
            db.rollback()
        return 503, "retry"
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise


def process(db):
    """One atomic simulated result. Never invokes an external worker."""
    if not _owns_transaction_context(db):
        raise ValueError("invalid transaction context")
    result = json.dumps({"id": ASSIGNMENT, "mode": "simulation", "usage_cents": 0, "draft_pr": None}, sort_keys=True)
    db.execute("UPDATE sim_jobs SET state='review',result=? WHERE id=? AND base=? AND digest=? AND state='queued'", (result, ASSIGNMENT, BASE, DIGEST))
    return db.execute("SELECT state,result FROM sim_jobs WHERE id=?", (ASSIGNMENT,)).fetchone()


def application(path, secret, enabled=False):
    """WSGI callable for local fixtures only; deliberately no server entrypoint."""
    def app(env, start_response):
        status, code = 404, "not_found"
        if env.get("PATH_INFO") == "/simulation/github":
            if enabled is not True:
                status, code = 503, "disabled"
            elif env.get("REQUEST_METHOD") != "POST":
                status, code = 405, "method"
            elif env.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
                status, code = 415, "content_type"
            elif not re.fullmatch(r"[0-9]{1,9}", env.get("CONTENT_LENGTH", "")):
                status, code = 411, "length"
            elif int(env["CONTENT_LENGTH"]) > MAX_BODY:
                status, code = 413, "body_limit"
            else:
                length = int(env["CONTENT_LENGTH"])
                raw = env["wsgi.input"].read(length)
                if len(raw) != length:
                    status, code = 400, "truncated"
                else:
                    delivery = env.get("HTTP_X_GITHUB_DELIVERY")
                    terminal = _validate(raw, env.get("HTTP_X_HUB_SIGNATURE_256"), env.get("HTTP_X_GITHUB_EVENT"), delivery, secret, enabled)
                    if terminal is not None:
                        status, code = terminal
                    else:
                        try:
                            with closing(open_store(path)) as db:
                                status, code = _admit_validated(db, raw, delivery.lower())
                        except sqlite3.Error:
                            status, code = 503, "retry"
        body = json.dumps({"code": code}).encode()
        reasons = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed", 409: "Conflict", 411: "Length Required", 413: "Payload Too Large", 415: "Unsupported Media Type", 503: "Service Unavailable"}
        start_response(f"{status} {reasons[status]}", [("Content-Type", "application/json"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")])
        return [body]
    return app
