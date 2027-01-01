"""Durable single-node queue. Transactions fence expired worker claims."""

import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

MAX_ATTEMPTS = 3
LEASE_SECONDS = 60
RETENTION_SECONDS = 7 * 86400


class Conflict(Exception):
    pass


class JobStore:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, key TEXT NOT NULL,
                    kind TEXT NOT NULL, digest TEXT NOT NULL, payload BLOB,
                    status TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
                    available REAL NOT NULL DEFAULT 0, lease REAL,
                    created REAL NOT NULL, updated REAL NOT NULL,
                    result TEXT, failure TEXT, UNIQUE(owner, key)
                );
                CREATE INDEX IF NOT EXISTS job_queue ON jobs(status, available, created);
                CREATE TABLE IF NOT EXISTS sessions (owner TEXT PRIMARY KEY, expires REAL NOT NULL);
            """)

    def add_session(self, owner):
        with self.connect() as db:
            db.execute('INSERT INTO sessions VALUES (?, ?)', (owner, time.time() + 30 * 86400))

    def valid_session(self, owner):
        with self.connect() as db:
            return db.execute('SELECT 1 FROM sessions WHERE owner=? AND expires>?', (owner, time.time())).fetchone() is not None

    def submit(self, owner, key, kind, payload):
        digest = hashlib.sha256(payload).hexdigest()
        now = time.time()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute(
                'SELECT id, kind, digest FROM jobs WHERE owner=? AND key=?', (owner, key)
            ).fetchone()
            if existing:
                if existing['digest'] != digest or existing['kind'] != kind:
                    raise Conflict
                return existing['id']
            pending = db.execute(
                "SELECT count(*) FROM jobs WHERE owner=? AND status IN ('queued','running')", (owner,)
            ).fetchone()[0]
            if pending >= 8:
                raise Conflict
            if db.execute('SELECT count(*) FROM jobs').fetchone()[0] >= 1000:
                raise Conflict
            if db.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0] >= 32:
                raise Conflict
            job_id = uuid4().hex
            db.execute(
                "INSERT INTO jobs(id, owner, key, kind, digest, payload, status, created, updated)"
                " VALUES(?,?,?,?,?,?,'queued',?,?)",
                (job_id, owner, key, kind, digest, payload, now, now),
            )
            return job_id

    def claim(self, now=None):
        now = time.time() if now is None else now
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute("DELETE FROM jobs WHERE status IN ('succeeded','failed') AND updated < ?", (now - RETENTION_SECONDS,))
            db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
            db.execute(
                "UPDATE jobs SET status='failed', failure='attempts_exhausted', payload=NULL,"
                " updated=? WHERE status='running' AND lease<=? AND attempt>=?",
                (now, now, MAX_ATTEMPTS),
            )
            return db.execute(
                "UPDATE jobs SET status='running', attempt=attempt+1, lease=?, updated=? WHERE id=("
                "SELECT id FROM jobs WHERE (status='queued' AND available<=?) OR "
                "(status='running' AND lease<=?) ORDER BY created LIMIT 1) RETURNING *",
                (now + LEASE_SECONDS, now, now, now),
            ).fetchone()

    def finish(self, claim, result=None, failure=None, retry=False):
        now = time.time()
        status = 'succeeded' if failure is None else 'failed'
        if retry and claim['attempt'] < MAX_ATTEMPTS:
            status = 'queued'
        with self.connect() as db:
            return db.execute(
                "UPDATE jobs SET status=?, result=?, failure=?, updated=?, available=?, lease=NULL,"
                " payload=CASE WHEN ?='queued' THEN payload ELSE NULL END"
                " WHERE id=? AND status='running' AND attempt=?",
                (status, json.dumps(result) if result is not None else None, failure, now,
                 now + 2 ** claim['attempt'], status, claim['id'], claim['attempt']),
            ).rowcount == 1

    def get(self, owner, job_id):
        with self.connect() as db:
            row = db.execute(
                'SELECT id, kind, status, attempt, created, updated, failure FROM jobs WHERE owner=? AND id=?',
                (owner, job_id),
            ).fetchone()
            return dict(row) if row else None

    def recent(self, owner, kind):
        with self.connect() as db:
            rows = db.execute(
                'SELECT id, kind, status, attempt, created, updated, failure FROM jobs'
                ' WHERE owner=? AND kind=? ORDER BY created DESC, id LIMIT 20',
                (owner, kind),
            ).fetchall()
            return [dict(row) for row in rows]

    def counts(self):
        with self.connect() as db:
            return dict(db.execute('SELECT status, count(*) FROM jobs GROUP BY status'))

    def artifact(self, owner, job_id):
        with self.connect() as db:
            row = db.execute(
                "SELECT result FROM jobs WHERE owner=? AND id=? AND status='succeeded'", (owner, job_id)
            ).fetchone()
            return json.loads(row['result']) if row else None

    def triage(self, owner, job_id, finding_id, state, note):
        now = time.time()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute(
                "SELECT result FROM jobs WHERE owner=? AND id=? AND kind='findings' AND status='succeeded'",
                (owner, job_id),
            ).fetchone()
            if not row:
                return None
            report = json.loads(row['result'])
            for finding in report['findings']:
                if finding['id'] != finding_id:
                    continue
                if finding['state'] == state and (not note or finding['history'] and finding['history'][-1]['note'] == note):
                    return finding
                if len(finding['history']) >= 20:
                    raise Conflict
                finding['history'].append({'at': now, 'previous': finding['state'], 'state': state, 'note': note})
                finding['state'] = state
                db.execute('UPDATE jobs SET result=?, updated=? WHERE id=?', (json.dumps(report), now, job_id))
                return finding
            return None
