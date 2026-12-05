"""Offline single-assignment fixture bridge; no external execution or release authority."""
import json
from typing import NamedTuple

import review_simulation as review
import webhook_simulation as receiver

INITIAL_REVISION = '1' * 40  # Synthetic revision, not an actual Git commit.
EXPECTED_RESULT = json.dumps({'id': receiver.ASSIGNMENT, 'mode': 'simulation',
                              'usage_cents': 0, 'draft_pr': None}, sort_keys=True)
PIN = (receiver.ASSIGNMENT, review.ASSIGNMENT, receiver.BASE, receiver.DIGEST,
       INITIAL_REVISION)


class Handoff(NamedTuple):
    created: bool
    current: tuple  # Snapshot, never execution authorization.


def open_store(path):
    """Use only a fresh disposable fixture path; initialize both pinned schemas."""
    review.open_store(path).close()
    db = receiver.open_store(path)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS sim_handoff (receiver_id TEXT PRIMARY KEY, review_id TEXT NOT NULL UNIQUE, base TEXT NOT NULL, digest TEXT NOT NULL, initial_revision TEXT NOT NULL)')
        return db
    except BaseException:
        db.close()
        raise


def handoff(db):
    """Atomically initialize review and record its immutable mapping; replay reads state."""
    if (db.in_transaction or db.isolation_level is not None or
            getattr(db, 'autocommit', -1) != -1):
        raise ValueError('handoff requires its own transaction')
    try:
        db.execute('BEGIN IMMEDIATE')
        jobs = db.execute('SELECT id,base,digest,state,result FROM sim_jobs').fetchall()
        if jobs != [(receiver.ASSIGNMENT, receiver.BASE, receiver.DIGEST, 'review', EXPECTED_RESULT)]:
            raise ValueError('receiver result not pinned and ready')
        if not db.execute('SELECT 1 FROM sim_deliveries WHERE job_id=?', (receiver.ASSIGNMENT,)).fetchone():
            raise ValueError('missing receiver receipt')
        markers = db.execute('SELECT receiver_id,review_id,base,digest,initial_revision FROM sim_handoff').fetchall()
        reviews = db.execute('SELECT id,state,revision,corrections FROM review_sim').fetchall()
        if not markers and not reviews:
            if (db.execute('SELECT 1 FROM review_sim_events LIMIT 1').fetchone() or
                    db.execute('SELECT 1 FROM review_sim_completions LIMIT 1').fetchone()):
                raise ValueError('orphan review history')
            # Do not call review.start(): it owns a separate transaction.
            db.execute('INSERT INTO review_sim VALUES (?,?,?,0)',
                       (review.ASSIGNMENT, 'review', INITIAL_REVISION))
            db.execute('INSERT INTO sim_handoff VALUES (?,?,?,?,?)', PIN)
            result = Handoff(True, ('review', INITIAL_REVISION, 0))
        else:
            if markers != [PIN] or len(reviews) != 1 or reviews[0][0] != review.ASSIGNMENT:
                raise ValueError('inconsistent handoff')
            state, revision, corrections = reviews[0][1:]
            if (state not in ('review', 'correction_pending', *review.TERMINAL) or
                    not review.valid_revision(revision) or type(corrections) is not int or
                    not 0 <= corrections <= review.MAX_CORRECTIONS or
                    (corrections == 0 and revision != INITIAL_REVISION)):
                raise ValueError('inconsistent review snapshot')
            result = Handoff(False, (state, revision, corrections))
        db.commit()
        return result
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise
