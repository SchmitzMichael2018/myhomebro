"""Offline event admission; never dispatches jobs or calls external services."""
import hmac, hashlib, json, re, sqlite3

def admit(db, raw, signature, secret, approved_base, approved_digest, enabled=False):
    if not enabled or not secret:
        raise ValueError('disabled')
    expected = 'sha256=' + hmac.new(secret, raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ValueError('invalid signature')
    event = json.loads(raw)
    if (event.get('action'), event.get('repository', {}).get('full_name'), event.get('sender', {}).get('login'), event.get('issue', {}).get('number'), event.get('label', {}).get('name')) != ('labeled', 'SchmitzMichael2018/myhomebro', 'SchmitzMichael2018', 52, 'ai-ready'):
        raise ValueError('event outside pilot scope')
    if not re.fullmatch('[0-9a-f]{40}', approved_base) or not re.fullmatch('[0-9a-f]{64}', approved_digest):
        raise ValueError('invalid pinned scope')
    db.execute('CREATE TABLE IF NOT EXISTS admissions (id TEXT PRIMARY KEY, base TEXT, digest TEXT)')
    with db:
        cursor = db.execute('INSERT OR IGNORE INTO admissions VALUES (?,?,?)', ('MHB-PILOT-001', approved_base, approved_digest))
        row = db.execute('SELECT base,digest FROM admissions WHERE id=?', ('MHB-PILOT-001',)).fetchone()
        if row != (approved_base, approved_digest):
            raise ValueError('scope changed')
        return 'simulated-admission' if cursor.rowcount else 'duplicate'
