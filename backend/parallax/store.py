"""Investigations on disk, and the short list of jobs running now."""

import json
import os
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(os.getenv('PARALLAX_DATA', Path(__file__).parents[1] / '.data'))


class Store:
    def __init__(self, folder: Path = DATA):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / 'parallax.sqlite'
        self._lock = threading.RLock()
        with self._open() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS investigation(id TEXT PRIMARY KEY, title TEXT NOT NULL, origin TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS packets(investigation TEXT NOT NULL REFERENCES investigation(id) ON DELETE CASCADE, capture TEXT NOT NULL, data BLOB NOT NULL, PRIMARY KEY(investigation, capture));''')

    def _open(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute('PRAGMA foreign_keys=ON')
        return _Closing(db)

    def create(self, title: str, origin: str, **extra) -> dict:
        now = time.time()
        item = {'id': uuid.uuid4().hex[:12], 'title': title[:120], 'origin': origin, 'created': now, 'updated': now, 'captures': [], 'scans': [], 'same_system': False, **extra}
        with self._lock, self._open() as db:
            db.execute('INSERT INTO investigation VALUES(?,?,?,?,?,?)', (item['id'], item['title'], origin, now, now, self._body(item)))
        return item

    @staticmethod
    def _body(item):
        return json.dumps({k: v for k, v in item.items() if k not in ('id', 'title', 'origin', 'created', 'updated')}, separators=(',', ':'))

    @staticmethod
    def _item(row):
        return dict(zip(('id', 'title', 'origin', 'created', 'updated'), row)) | json.loads(row[5])

    def get(self, key: str) -> dict | None:
        with self._open() as db:
            row = db.execute('SELECT * FROM investigation WHERE id=?', (key,)).fetchone()
        return self._item(row) if row else None

    def all(self) -> list[dict]:
        with self._open() as db:
            return [self._item(row) for row in db.execute('SELECT * FROM investigation ORDER BY updated DESC LIMIT 200')]

    def change(self, key: str, edit) -> dict | None:
        """Read, edit and save as one step, so two jobs cannot overwrite each other."""
        with self._lock:
            item = self.get(key)
            if item is None:
                return None
            edit(item)
            item['updated'] = time.time()
            with self._open() as db:
                db.execute('UPDATE investigation SET title=?, updated=?, body=? WHERE id=?', (item['title'], item['updated'], self._body(item), key))
            return item

    def delete(self, key: str) -> bool:
        with self._lock, self._open() as db:
            return db.execute('DELETE FROM investigation WHERE id=?', (key,)).rowcount > 0

    def save_packets(self, key: str, capture: str, data: bytes):
        with self._lock, self._open() as db:
            db.execute('INSERT OR REPLACE INTO packets VALUES(?,?,?)', (key, capture, data))

    def packets(self, key: str, capture: str) -> bytes | None:
        with self._open() as db:
            row = db.execute('SELECT data FROM packets WHERE investigation=? AND capture=?', (key, capture)).fetchone()
        return row[0] if row else None


class _Closing:
    """Commit or roll back, then close: sqlite3's own context manager leaves the file open."""

    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self.db

    def __exit__(self, kind, *_):
        self.db.rollback() if kind else self.db.commit()
        self.db.close()


class Busy(RuntimeError):
    pass


class Jobs:
    """Work that takes longer than a request. Kept in memory; finished jobs are forgotten after an hour."""

    def __init__(self, workers: int = 2, waiting: int = 6):
        self._pool = ThreadPoolExecutor(workers, thread_name_prefix='job')
        self._jobs: dict[str, dict] = {}
        self._lock, self._limit = threading.Lock(), workers + waiting

    def start(self, kind: str, investigation: str, work, expected: tuple = ()) -> dict:
        """`work(progress)` may raise an `expected` error, whose message is shown to the person."""
        with self._lock:
            now = time.time()
            self._jobs = {k: j for k, j in self._jobs.items() if j['status'] in ('waiting', 'running') or now - j['started'] < 3600}
            if sum(j['status'] in ('waiting', 'running') for j in self._jobs.values()) >= self._limit:
                raise Busy('Several checks are already running. Wait for one to finish.')
            job = {'id': uuid.uuid4().hex[:12], 'kind': kind, 'investigation': investigation, 'status': 'waiting', 'stage': 'Waiting to start', 'error': None, 'started': now}
            self._jobs[job['id']] = job

        def run():
            job.update(status='running')
            try:
                work(lambda stage: job.update(stage=stage))
                job.update(status='done', stage='Done')
            except expected as error:
                job.update(status='failed', error=str(error))
            except Exception as error:
                # The type is enough to debug with; messages can contain addresses or file contents.
                print(f'job {kind} failed: {type(error).__name__}', flush=True)
                job.update(status='failed', error='Something went wrong in Parallax itself. Try again, or use a smaller file.')
        self._pool.submit(run)
        return dict(job)

    def get(self, key: str) -> dict | None:
        job = self._jobs.get(key)
        return dict(job) if job else None

    def for_investigation(self, key: str) -> list[dict]:
        return [dict(j) for j in list(self._jobs.values()) if j['investigation'] == key and j['status'] in ('waiting', 'running')]
