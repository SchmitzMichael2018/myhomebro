"""Offline-only fixed-signal claim model. Never polls, launches, or authorizes execution."""
from dataclasses import dataclass
import hashlib
import hmac
import re
import sqlite3

MAX_BODY = 16384
REPO_ID = 969470600
ISSUE_NUMBER = 55


@dataclass(frozen=True)
class Grant:
    run_id: str
    comment_id: int
    body_sha256: str
    created: int
    updated: int
    expires: int
    source_sha: str


@dataclass(frozen=True)
class Signal:
    # Normalized synthetic snapshot, NOT authenticated GitHub API data.
    repo_id: int
    issue_number: int
    comment_id: int
    body: str
    created: int
    updated: int


def _hex(value, length):
    return type(value) is str and re.fullmatch('[0-9a-f]{%d}' % length, value) is not None


def matches(grant, signal, now, *, enabled=False):
    if enabled is not True or type(grant) is not Grant or type(signal) is not Signal:
        return False
    ints = (grant.comment_id, grant.created, grant.updated, grant.expires, now,
            signal.repo_id, signal.issue_number, signal.comment_id, signal.created, signal.updated)
    if any(type(n) is not int or not 0 < n < 2**63 for n in ints):
        return False
    if not (_hex(grant.run_id, 32) and _hex(grant.body_sha256, 64)
            and _hex(grant.source_sha, 40)):
        return False
    # The local grant pins an unedited comment and expires without renewal.
    if not grant.created == grant.updated <= now < grant.expires:
        return False
    if (signal.repo_id, signal.issue_number, signal.comment_id, signal.created, signal.updated) != (
            REPO_ID, ISSUE_NUMBER, grant.comment_id, grant.created, grant.updated):
        return False
    if type(signal.body) is not str or len(signal.body) > MAX_BODY:
        return False
    try:
        body = signal.body.encode('utf-8', errors='strict')
    except UnicodeError:
        return False
    return len(body) <= MAX_BODY and hmac.compare_digest(
        hashlib.sha256(body).hexdigest(), grant.body_sha256)


def open_store(path):
    # A dedicated disposable database; no shared worker database or migration.
    db = sqlite3.connect(path, isolation_level=None)
    try:
        db.execute('''CREATE TABLE IF NOT EXISTS fixture_signal_claims (
            run_id TEXT PRIMARY KEY, comment_id INTEGER UNIQUE NOT NULL,
            body_sha256 TEXT NOT NULL, source_sha TEXT NOT NULL,
            claimed_at INTEGER NOT NULL)''')
        return db
    except BaseException:
        db.close()
        raise


def claim(db, grant, signal, now, *, enabled=False):
    """Return True only for a new persisted *simulation marker*, never a launch grant.

    A claimed marker is terminal even after interruption. No automatic replay.
    The caller supplies a trusted local clock/grant in a future design; this
    fixture does not establish their provenance or filesystem isolation.
    """
    if not matches(grant, signal, now, enabled=enabled):
        return False
    if db.in_transaction:
        raise ValueError('fixture requires its own transaction')
    try:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT 1 FROM fixture_signal_claims WHERE run_id=? OR comment_id=?',
                         (grant.run_id, grant.comment_id)).fetchone()
        if row is None:
            db.execute('INSERT INTO fixture_signal_claims VALUES (?,?,?,?,?)',
                       (grant.run_id, grant.comment_id, grant.body_sha256, grant.source_sha, now))
        db.execute('COMMIT')
        return row is None
    except BaseException:
        if db.in_transaction:
            db.execute('ROLLBACK')
        raise
