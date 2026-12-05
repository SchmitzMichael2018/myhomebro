"""Offline review/correction contract; no execution, publication, or credentials."""
import re
import sqlite3
from typing import NamedTuple

ASSIGNMENT = 'MHB-REVIEW-SIM-001'
MAX_CORRECTIONS = 3
TERMINAL = ('review_complete', 'owner_escalation', 'cancelled')


class Receipt(NamedTuple):
    outcome: str  # Immutable historical outcome, not an action.
    replay: bool
    current: tuple  # State snapshot at the transaction boundary.
    new_reservation: str | None = None  # Only present on initial admission.


def open_store(path):
    options = ({'autocommit': sqlite3.LEGACY_TRANSACTION_CONTROL}
               if hasattr(sqlite3, 'LEGACY_TRANSACTION_CONTROL') else {})
    db = sqlite3.connect(path, isolation_level=None, timeout=2, **options)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('CREATE TABLE IF NOT EXISTS review_sim (id TEXT PRIMARY KEY, state TEXT NOT NULL, revision TEXT NOT NULL, corrections INTEGER NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS review_sim_events (id TEXT PRIMARY KEY, revision TEXT NOT NULL, verdict TEXT NOT NULL, outcome TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS review_sim_completions (reservation TEXT PRIMARY KEY, prior_revision TEXT NOT NULL, new_revision TEXT NOT NULL)')
        return db
    except BaseException:
        db.close()
        raise


def valid_revision(revision):
    return isinstance(revision, str) and re.fullmatch('[0-9a-f]{40}', revision) is not None


def valid_id(event_id):
    return isinstance(event_id, str) and re.fullmatch('[a-z0-9-]{1,64}', event_id) is not None


def _require_owned(db):
    if (db.in_transaction or db.isolation_level is not None or
            getattr(db, 'autocommit', -1) != -1):
        raise ValueError('invalid transaction context')


def start(db, revision):
    if not valid_revision(revision):
        raise ValueError('revision')
    _require_owned(db)
    try:
        db.execute('BEGIN IMMEDIATE')
        prior = db.execute('SELECT revision FROM review_sim WHERE id=?', (ASSIGNMENT,)).fetchone()
        if prior and prior[0] != revision:
            raise ValueError('already initialized')
        db.execute('INSERT OR IGNORE INTO review_sim VALUES (?, ?, ?, 0)', (ASSIGNMENT, 'review', revision))
        db.commit()
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise


def status(db):
    return db.execute('SELECT state, revision, corrections FROM review_sim WHERE id=?', (ASSIGNMENT,)).fetchone()


def review(db, event_id, revision, verdict):
    """Fixture verdicts only; receipts are not authority to run or deploy."""
    if not valid_id(event_id) or not valid_revision(revision) or verdict not in ('pass', 'correct', 'scope_violation'):
        raise ValueError('invalid fixture')
    _require_owned(db)
    try:
        db.execute('BEGIN IMMEDIATE')
        prior = db.execute('SELECT revision, verdict, outcome FROM review_sim_events WHERE id=?', (event_id,)).fetchone()
        if prior:
            if prior[:2] != (revision, verdict):
                raise ValueError('event conflict')
            result = Receipt(prior[2], True, status(db))
        else:
            row = status(db)
            if not row or row[:2] != ('review', revision):
                raise ValueError('stale or inactive review')
            count = row[2]
            if verdict == 'pass':
                outcome = 'review_complete'
            elif verdict == 'scope_violation' or count >= MAX_CORRECTIONS:
                outcome = 'owner_escalation'
            else:
                outcome = 'correction_pending'
                count += 1
            db.execute('UPDATE review_sim SET state=?, corrections=? WHERE id=?', (outcome, count, ASSIGNMENT))
            db.execute('INSERT INTO review_sim_events VALUES (?, ?, ?, ?)', (event_id, revision, verdict, outcome))
            result = Receipt(outcome, False, status(db), event_id if outcome == 'correction_pending' else None)
        db.commit()
        return result
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise


def corrected(db, reservation, prior_revision, new_revision):
    """Record a synthetic replacement revision once, never run an engineer."""
    if not valid_id(reservation) or not valid_revision(prior_revision) or not valid_revision(new_revision) or prior_revision == new_revision:
        raise ValueError('invalid completion')
    _require_owned(db)
    try:
        db.execute('BEGIN IMMEDIATE')
        prior = db.execute('SELECT prior_revision, new_revision FROM review_sim_completions WHERE reservation=?', (reservation,)).fetchone()
        if prior:
            if prior != (prior_revision, new_revision):
                raise ValueError('completion conflict')
            result = Receipt('review', True, status(db))
        else:
            row = status(db)
            event = db.execute('SELECT revision, outcome FROM review_sim_events WHERE id=?', (reservation,)).fetchone()
            if not row or row[:2] != ('correction_pending', prior_revision) or event != (prior_revision, 'correction_pending'):
                raise ValueError('stale or inactive correction')
            if db.execute('SELECT 1 FROM review_sim_events WHERE revision=?', (new_revision,)).fetchone():
                raise ValueError('previously reviewed revision')
            db.execute('UPDATE review_sim SET state=?, revision=? WHERE id=?', ('review', new_revision, ASSIGNMENT))
            db.execute('INSERT INTO review_sim_completions VALUES (?, ?, ?)', (reservation, prior_revision, new_revision))
            result = Receipt('review', False, status(db))
        db.commit()
        return result
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise


def cancel(db):
    """Terminal fixture cancellation; no external worker is contacted."""
    _require_owned(db)
    try:
        db.execute('BEGIN IMMEDIATE')
        row = status(db)
        if not row:
            raise ValueError('not initialized')
        if row[0] not in TERMINAL:
            db.execute('UPDATE review_sim SET state=? WHERE id=?', ('cancelled', ASSIGNMENT))
        result = status(db)
        db.commit()
        return result
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise
