"""Offline simulation only: no network, model, GitHub or deployment calls."""
import hashlib, json, re, sqlite3

PATH = 'docs/architecture/AI_COORDINATION_PILOT.md'
SPEC = {'id':'MHB-PILOT-001','path':PATH,'mode':'simulation','max_attempts':3,'budget_cents':0}
DIGEST = hashlib.sha256(json.dumps(SPEC, sort_keys=True).encode()).hexdigest()

def connect(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, base TEXT, digest TEXT, state TEXT, attempts INTEGER, result TEXT)')
    return db

def claim(db, actor, base, digest):
    # Actor is a fixture, NOT a real authentication mechanism.
    if actor != 'fixture-owner' or digest != DIGEST or not re.fullmatch('[0-9a-f]{40}', base):
        raise ValueError('invalid simulated authorization')
    db.execute('BEGIN IMMEDIATE')
    try:
        row = db.execute('SELECT base,digest,state FROM jobs WHERE id=?',(SPEC['id'],)).fetchone()
        if row and row[:2] != (base,digest): raise ValueError('scope changed')
        if not row: db.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?)',(SPEC['id'],base,digest,'claimed',0,None))
        db.execute('COMMIT')
        return row[2] if row else 'claimed'
    except Exception:
        db.execute('ROLLBACK'); raise

def finish(db, paths):
    if paths != [PATH]: raise ValueError('path outside allowlist')
    result = json.dumps({'mode':'simulation','draft_pr':None,'usage_cents':0,'checks':'fixture only','path':PATH})
    db.execute("UPDATE jobs SET state='review', result=?, attempts=1 WHERE id=? AND state='claimed'",(result,SPEC['id']))
    return db.execute('SELECT state,result FROM jobs WHERE id=?',(SPEC['id'],)).fetchone()

def cancel(db):
    db.execute("UPDATE jobs SET state='cancelled' WHERE id=? AND state='claimed'",(SPEC['id'],))
