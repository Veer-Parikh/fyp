"""The local archive: known vulnerabilities (2020-2025) and OWASP guidance, kept in one read-only file."""

import gzip
import json
import os
import re
import sqlite3
import sys
import threading
from pathlib import Path

from .wording import shorten

ARCHIVE = Path(os.getenv('PARALLAX_ARCHIVE', Path(__file__).parents[1] / 'archive.sqlite'))
COVERAGE = '2020 to 2025'
LONGEST = 420    # the supplied descriptions stop here, often in the middle of a word
# Scanners and the archive sometimes name the same maker differently.
VENDORS = {'vsftpd': 'vsftpd_project', 'redislabs': 'redis', 'nginx': 'f5', 'igor_sysoev': 'f5', 'mysql': 'oracle', 'openssh': 'openbsd'}


def build(source: Path, target: Path):
    target.unlink(missing_ok=True)
    db = sqlite3.connect(target)
    db.executescript('''
        CREATE TABLE cve(id TEXT PRIMARY KEY, summary TEXT, score REAL, severity TEXT, cwe TEXT, impact TEXT) WITHOUT ROWID;
        CREATE TABLE affected(vendor TEXT, product TEXT, version TEXT, cve TEXT);
        CREATE TABLE guidance(id INTEGER PRIMARY KEY, topic TEXT, title TEXT, question TEXT, answer TEXT);
        CREATE VIRTUAL TABLE cve_text USING fts5(summary, content='', tokenize='porter unicode61');
        CREATE TABLE cve_row(row INTEGER PRIMARY KEY, id TEXT);
        CREATE VIRTUAL TABLE guidance_text USING fts5(question, answer, content='guidance', content_rowid='id', tokenize='porter unicode61');''')
    # Only the first file feeds the scanner: flaws reachable over a network, with the products they affect.
    # The second holds every other record, so that a question about any of them can be answered.
    rows = 0
    for name in ('cve.json.gz', 'cve_more.json.gz'):
        with gzip.open(source / name, 'rt', encoding='utf-8') as f:
            records = json.load(f)
        for cve, summary, score, severity, cwe, *reach in records:
            rows += 1
            score = float(score) if isinstance(score, (int, float)) or str(score).replace('.', '', 1).isdigit() else None
            summary, impact, products = shorten(summary or '', LONGEST), *(reach or ('', {}))
            db.execute('INSERT INTO cve VALUES(?,?,?,?,?,?)', (cve, summary, score, (severity or '').lower(), cwe, impact))
            db.execute('INSERT INTO cve_row VALUES(?,?)', (rows, cve))
            db.execute('INSERT INTO cve_text(rowid, summary) VALUES(?,?)', (rows, summary))
            for product, versions in products.items():
                vendor, _, product = product.partition(':')
                db.executemany('INSERT INTO affected VALUES(?,?,?,?)', [(vendor, product, v, cve) for v in versions or ['']])
    with gzip.open(source / 'owasp.json.gz', 'rt', encoding='utf-8') as f:
        owasp = json.load(f)
    db.executemany('INSERT INTO guidance(topic, title, question, answer) VALUES(?,?,?,?)',
                   [(f'OWASP {topic}', owasp['topics'][topic], q, a) for topic, q, a in owasp['pairs']])
    guide = json.loads((source / 'guide.json').read_text(encoding='utf-8'))
    db.executemany('INSERT INTO guidance(topic, title, question, answer) VALUES(?,?,?,?)', [('Parallax guide', *row) for row in guide])
    db.execute("INSERT INTO guidance_text(guidance_text) VALUES('rebuild')")
    db.execute('CREATE INDEX affected_product ON affected(product, version)')
    db.commit()
    db.execute('VACUUM')
    db.close()
    print(f'{rows} vulnerabilities, {len(owasp["pairs"]) + len(guide)} guidance entries, {target.stat().st_size / 1e6:.0f} MB', file=sys.stderr)


_local = threading.local()


def archive() -> sqlite3.Connection:
    if getattr(_local, 'db', None) is None:
        _local.db = sqlite3.connect(f'file:{ARCHIVE}?mode=ro&immutable=1', uri=True)
        _local.db.row_factory = sqlite3.Row
    return _local.db


def parse_cpe(cpe: str) -> tuple[str, str, str]:
    """`cpe:/a:apache:http_server:2.4.49` gives (vendor, product, version)."""
    parts = re.sub(r'^cpe:(2\.3:|/)', '', cpe).split(':')
    return tuple((parts[1:4] + ['', '', ''])[:3])


def match(cpe: str) -> tuple[list[dict], int]:
    """Vulnerabilities recorded against exactly this version, and how many name the product without a usable version."""
    vendor, product, version = parse_cpe(cpe)
    if not product:
        return [], 0
    makers = tuple({vendor, VENDORS.get(vendor, vendor)})
    marks = ','.join('?' * len(makers))
    exact = []
    if version:
        exact = [dict(r) for r in archive().execute(
            f'SELECT DISTINCT cve.* FROM affected JOIN cve ON cve.id = affected.cve WHERE product=? AND version=? AND vendor IN ({marks}) '
            'ORDER BY score DESC, cve.id LIMIT 25', (product, version, *makers))]
    others = archive().execute(f'SELECT COUNT(DISTINCT cve) FROM affected WHERE product=? AND vendor IN ({marks})', (product, *makers)).fetchone()[0]
    return exact, others - len(exact)


def vulnerability(cve: str) -> dict | None:
    row = archive().execute('SELECT * FROM cve WHERE id=?', (cve.upper(),)).fetchone()
    return dict(row) if row else None


if __name__ == '__main__' and sys.argv[1:2] == ['build']:
    build(Path(sys.argv[2]), Path(sys.argv[3]))
