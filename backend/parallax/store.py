"""Saved recordings and systems on disk, and the short list of jobs running now. The two kinds never refer to each other."""

import json
import os
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(os.getenv('PARALLAX_DATA', Path(__file__).parents[1] / '.data'))
FIELDS = ('id', 'title', 'origin', 'created', 'updated')


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class Records:
    """One kind of saved item. Everything but the listed fields is kept together as JSON."""

    def __init__(self, store: 'Store', table: str):
        self._store, self._table = store, table

    def create(self, title: str, origin: str, key: str | None = None, when: float | None = None, **body) -> dict:
        now = when or time.time()
        item = {'id': key or new_id(), 'title': title[:120], 'origin': origin, 'created': now, 'updated': now, **body}
        with self._store.open() as db:
            db.execute(f'INSERT INTO {self._table} VALUES(?,?,?,?,?,?)', (*(item[f] for f in FIELDS), self._body(item)))
        return item

    @staticmethod
    def _body(item):
        return json.dumps({k: v for k, v in item.items() if k not in FIELDS}, separators=(',', ':'))

    @staticmethod
    def _item(row):
        return dict(zip(FIELDS, row)) | json.loads(row[5])

    def get(self, key: str) -> dict | None:
        with self._store.open() as db:
            row = db.execute(f'SELECT * FROM {self._table} WHERE id=?', (key,)).fetchone()
        return self._item(row) if row else None

    def all(self) -> list[dict]:
        with self._store.open() as db:
            return [self._item(row) for row in db.execute(f'SELECT * FROM {self._table} ORDER BY updated DESC LIMIT 200')]

    def change(self, key: str, edit) -> dict | None:
        """Read, edit and save as one step, so two jobs cannot overwrite each other."""
        with self._store.lock:
            item = self.get(key)
            if item is None:
                return None
            edit(item)
            item['updated'] = time.time()
            with self._store.open() as db:
                db.execute(f'UPDATE {self._table} SET title=?, updated=?, body=? WHERE id=?', (item['title'], item['updated'], self._body(item), key))
            return item

    def delete(self, key: str) -> bool:
        with self._store.open() as db:
            return db.execute(f'DELETE FROM {self._table} WHERE id=?', (key,)).rowcount > 0


class Store:
    def __init__(self, folder: Path = DATA):
        folder.mkdir(parents=True, exist_ok=True)
        self.path, self.lock = folder / 'parallax.sqlite', threading.RLock()
        columns = 'id TEXT PRIMARY KEY, title TEXT NOT NULL, origin TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, body TEXT NOT NULL'
        with self.open() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript(f'''
                CREATE TABLE IF NOT EXISTS recording({columns});
                CREATE TABLE IF NOT EXISTS recording_packets(recording TEXT PRIMARY KEY REFERENCES recording(id) ON DELETE CASCADE, data BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS system({columns});''')
        self.recordings, self.systems = Records(self, 'recording'), Records(self, 'system')
        self._split_investigations()

    def open(self):
        return _Session(self)

    def save_packets(self, key: str, data: bytes):
        with self.open() as db:
            db.execute('INSERT OR REPLACE INTO recording_packets VALUES(?,?)', (key, data))

    def packets(self, key: str) -> bytes | None:
        with self.open() as db:
            row = db.execute('SELECT data FROM recording_packets WHERE recording=?', (key,)).fetchone()
        return row[0] if row else None

    def _split_investigations(self):
        """Before the two tools were separated, one investigation held recordings and checks together. Everything is carried over, in one step."""
        with self.open() as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='investigation'").fetchone():
                return
            db.execute('BEGIN IMMEDIATE')
            for row in db.execute('SELECT * FROM investigation ORDER BY created').fetchall():
                old, demo = Records._item(row), row[2] == 'demo'
                for capture in old['captures']:
                    key = new_id()
                    title = old['title'] if len(old['captures']) == 1 else f'{old["title"]}: {capture["name"]}'
                    body = json.dumps({'name': capture['name'], 'analysis': _count_ports(capture['analysis'])}, separators=(',', ':'))
                    db.execute('INSERT INTO recording VALUES(?,?,?,?,?,?)', (key, title[:120], old['origin'], capture['added'], capture['added'], body))
                    db.execute('INSERT INTO recording_packets SELECT ?, data FROM packets WHERE investigation=? AND capture=?', (key, old['id'], capture['id']))
                by_address = {}
                for scan in old['scans']:
                    by_address.setdefault(scan['address'] or scan['target'], []).append(scan)
                for address, scans in by_address.items():
                    target = scans[0]['target'] or scans[0]['name']
                    title = 'Practice lab decoy' if demo else target
                    body = json.dumps({'target': target, 'address': address, 'scans': scans, 'problem': None}, separators=(',', ':'))
                    db.execute('INSERT INTO system VALUES(?,?,?,?,?,?)', (new_id(), title[:120], old['origin'], scans[0]['added'], scans[-1]['added'], body))
            db.execute('DROP TABLE packets')
            db.execute('DROP TABLE investigation')


def _count_ports(analysis: dict) -> dict:
    """Older versions stopped counting at 50 ports per ten seconds. The detections always held the full number."""
    for c in analysis.get('conversations', []):
        c['port_count'] = max([c['port_count'], *(d['ports_tried'] for d in analysis['detections'] if (d['source'], d['target']) == (c['source'], c['target']))])
    return analysis


class _Session:
    """One locked connection: commits, or undoes everything on an error, then closes. sqlite3's own context manager leaves the file open."""

    def __init__(self, store: Store):
        self._store = store

    def __enter__(self) -> sqlite3.Connection:
        self._store.lock.acquire()
        try:
            self._db = sqlite3.connect(self._store.path, timeout=10)
            self._db.execute('PRAGMA foreign_keys=ON')
        except BaseException:
            self._store.lock.release()
            raise
        return self._db

    def __exit__(self, kind, *_):
        try:
            self._db.rollback() if kind else self._db.commit()
            self._db.close()
        finally:
            self._store.lock.release()


class Busy(RuntimeError):
    pass


class Jobs:
    """Work that takes longer than a request. Kept in memory; finished jobs are forgotten after an hour."""

    def __init__(self, workers: int = 2, waiting: int = 6):
        self._pool = ThreadPoolExecutor(workers, thread_name_prefix='job')
        self._jobs: dict[str, dict] = {}
        self._lock, self._limit = threading.Lock(), workers + waiting

    def start(self, kind: str, subject: str, work, expected: tuple = ()) -> dict:
        """`subject` is the record this is about. `work(progress)` may raise an `expected` error, whose message is shown to the person."""
        with self._lock:
            now = time.time()
            self._jobs = {k: j for k, j in self._jobs.items() if j['status'] in ('waiting', 'running') or now - j['started'] < 3600}
            if sum(j['status'] in ('waiting', 'running') for j in self._jobs.values()) >= self._limit:
                raise Busy('Several checks are already running. Wait for one to finish.')
            job = {'id': new_id(), 'kind': kind, 'subject': subject, 'status': 'waiting', 'stage': 'Waiting to start', 'error': None, 'started': now}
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

    def running(self, subject: str) -> dict | None:
        return next((dict(j) for j in list(self._jobs.values()) if j['subject'] == subject and j['status'] in ('waiting', 'running')), None)
