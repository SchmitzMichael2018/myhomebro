"""Integrated offline pilot. No network, subprocess, model or publication."""
import hashlib
import hmac
import json
import re
import sqlite3
from controller import DIGEST, PATH, SPEC

def open_store(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.execute("CREATE TABLE IF NOT EXISTS pilot_jobs (id TEXT PRIMARY KEY, base TEXT NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL, result TEXT)")
    return db

def receive(db, raw, signature, secret, base, digest, enabled=False):
    if not enabled or not secret:
        raise ValueError("disabled")
    if not hmac.compare_digest("sha256="+hmac.new(secret,raw,hashlib.sha256).hexdigest(),signature):
        raise ValueError("signature")
    event=json.loads(raw)
    if (event.get("action"),event.get("repository",{}).get("full_name"),event.get("sender",{}).get("login"),event.get("issue",{}).get("number"),event.get("label",{}).get("name")) != ("labeled","SchmitzMichael2018/myhomebro","SchmitzMichael2018",52,"ai-ready"):
        raise ValueError("scope")
    if digest != DIGEST or not re.fullmatch("[0-9a-f]{40}",base):
        raise ValueError("approval")
    db.execute("BEGIN IMMEDIATE")
    try:
        row=db.execute("SELECT base,digest,state FROM pilot_jobs WHERE id=?",(SPEC["id"],)).fetchone()
        if row and row[:2] != (base,digest):
            raise ValueError("scope changed")
        if not row:
            db.execute("INSERT INTO pilot_jobs VALUES (?,?,?,?,NULL)",(SPEC["id"],base,digest,"queued"))
        db.execute("COMMIT")
        return row[2] if row else "queued"
    except Exception:
        db.execute("ROLLBACK")
        raise

def process(db):
    # Atomic simulated result, not a real external job claim.
    evidence=json.dumps({"mode":"simulation","path":PATH,"usage_cents":0,"draft_pr":None})
    db.execute("UPDATE pilot_jobs SET state='review',result=? WHERE id=? AND state='queued'",(evidence,SPEC["id"]))
    return status(db)

def status(db):
    return db.execute("SELECT state,result FROM pilot_jobs WHERE id=?",(SPEC["id"],)).fetchone()

def cancel(db):
    db.execute("UPDATE pilot_jobs SET state='cancelled' WHERE id=? AND state='queued'",(SPEC["id"],))
    return status(db)
