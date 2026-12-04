"""Offline review/correction contract; no execution, publication, or credentials."""
import re
import sqlite3

ASSIGNMENT = 'MHB-REVIEW-SIM-001'
MAX_CORRECTIONS = 3


def open_store(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=2)
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS review_sim (id TEXT PRIMARY KEY, state TEXT NOT NULL, revision TEXT NOT NULL, corrections INTEGER NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS review_sim_events (id TEXT PRIMARY KEY, revision TEXT NOT NULL, verdict TEXT NOT NULL, outcome TEXT NOT NULL)')
    return db


def valid_revision(revision):
    return isinstance(revision, str) and re.fullmatch('[0-9a-f]{40}', revision) is not None


def start(db, revision):
    if not valid_revision(revision):
        raise ValueError('revision')
    db.execute('BEGIN IMMEDIATE')
    try:
        prior = db.execute('SELECT revision FROM review_sim WHERE id=?', (ASSIGNMENT,)).fetchone()
        if prior and prior[0] != revision:
            raise ValueError('already initialized')
        db.execute('INSERT OR IGNORE INTO review_sim VALUES (?, ?, ?, 0)', (ASSIGNMENT, 'review', revision))
        db.commit()
    except Exception:
        db.rollback()
        raise


def status(db):
    return db.execute('SELECT state, revision, corrections FROM review_sim WHERE id=?', (ASSIGNMENT,)).fetchone()


def review(db, event_id, revision, verdict):
    """Fixture verdicts only. An approval means review complete, not deployable."""
    if not isinstance(event_id, str) or not re.fullmatch('[a-z0-9-]{1,64}', event_id) or not valid_revision(revision) or verdict not in ('pass', 'correct', 'scope_violation'):
        raise ValueError('invalid fixture')
    db.execute('BEGIN IMMEDIATE')
    try:
        prior = db.execute('SELECT revision, verdict, outcome FROM review_sim_events WHERE id=?', (event_id,)).fetchone()
        if prior:
            if prior[:2] != (revision, verdict):
                raise ValueError('event conflict')
            db.commit()
            return prior[2]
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
        db.commit()
        return outcome
    except Exception:
        db.rollback()
        raise


def corrected(db, prior_revision, new_revision):
    """Record a synthetic replacement revision, never run an engineer."""
    if not valid_revision(prior_revision) or not valid_revision(new_revision) or prior_revision == new_revision:
        raise ValueError('revision')
    db.execute('BEGIN IMMEDIATE')
    try:
        row = status(db)
        if not row or row[:2] != ('correction_pending', prior_revision):
            raise ValueError('stale or inactive correction')
        if db.execute('SELECT 1 FROM review_sim_events WHERE revision=?', (new_revision,)).fetchone():
            raise ValueError('previously reviewed revision')
        db.execute('UPDATE review_sim SET state=?, revision=? WHERE id=?', ('review', new_revision, ASSIGNMENT))
        db.commit()
    except Exception:
        db.rollback()
        raise
