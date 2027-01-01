"""The local archive: known vulnerabilities (2020-2025) and OWASP guidance, searchable offline."""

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
STOP = frozenset('a an and are as at be by can do does for from how i in is it me my of on or should that the this to was we what when where which who why will with you your about tell explain'.split())
CVE = re.compile(r'\bCVE-\d{4}-\d{4,}\b', re.I)


def build(source: Path, target: Path):
    target.unlink(missing_ok=True)
    db = sqlite3.connect(target)
    db.executescript('''
        CREATE TABLE cve(id TEXT PRIMARY KEY, summary TEXT, score REAL, severity TEXT, cwe TEXT, impact TEXT) WITHOUT ROWID;
        CREATE TABLE affected(vendor TEXT, product TEXT, version TEXT, cve TEXT);
        CREATE TABLE guidance(id INTEGER PRIMARY KEY, topic TEXT, title TEXT, question TEXT, answer TEXT);
        CREATE VIRTUAL TABLE guidance_text USING fts5(question, answer, content='guidance', content_rowid='id', tokenize='porter unicode61');''')
    with gzip.open(source / 'cve.json.gz', 'rt', encoding='utf-8') as f:
        rows = json.load(f)
    for cve, summary, score, severity, cwe, impact, products in rows:
        score = float(score) if isinstance(score, (int, float)) or str(score).replace('.', '', 1).isdigit() else None
        db.execute('INSERT INTO cve VALUES(?,?,?,?,?,?)', (cve, shorten(summary or '', LONGEST), score, (severity or '').lower(), cwe, impact))
        for name, versions in products.items():
            vendor, _, product = name.partition(':')
            db.executemany('INSERT INTO affected VALUES(?,?,?,?)', [(vendor, product, v, cve) for v in versions or ['']])
    with gzip.open(source / 'owasp.json.gz', 'rt', encoding='utf-8') as f:
        owasp = json.load(f)
    db.executemany('INSERT INTO guidance(topic, title, question, answer) VALUES(?,?,?,?)',
                   [(topic, owasp['topics'][topic], q, a) for topic, q, a in owasp['pairs']])
    db.execute("INSERT INTO guidance_text(guidance_text) VALUES('rebuild')")
    db.execute('CREATE INDEX affected_product ON affected(product, version)')
    db.commit()
    db.execute('VACUUM')
    db.close()
    print(f'{len(rows)} vulnerabilities, {len(owasp["pairs"])} guidance entries, {target.stat().st_size / 1e6:.0f} MB', file=sys.stderr)


_local = threading.local()


def _db() -> sqlite3.Connection:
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
        exact = [dict(r) for r in _db().execute(
            f'SELECT DISTINCT cve.* FROM affected JOIN cve ON cve.id = affected.cve WHERE product=? AND version=? AND vendor IN ({marks}) '
            'ORDER BY score DESC, cve.id LIMIT 25', (product, version, *makers))]
    others = _db().execute(f'SELECT COUNT(DISTINCT cve) FROM affected WHERE product=? AND vendor IN ({marks})', (product, *makers)).fetchone()[0]
    return exact, others - len(exact)


def vulnerability(cve: str) -> dict | None:
    row = _db().execute('SELECT * FROM cve WHERE id=?', (cve.upper(),)).fetchone()
    return dict(row) if row else None


def _terms(text: str) -> list[str]:
    return [t for t in dict.fromkeys(re.findall(r'[a-z0-9]+', text.lower())) if t not in STOP and len(t) > 1][:16]


def guidance(text: str, limit: int = 3) -> list[dict]:
    """Best OWASP passages. Requires most of the question's words to appear, so an unrelated question finds nothing."""
    terms = _terms(text)
    if not terms:
        return []
    query = ' OR '.join(f'"{t}"' for t in terms)
    rows = _db().execute('SELECT g.*, bm25(guidance_text, 2.0, 1.0) AS rank FROM guidance_text JOIN guidance g ON g.id = guidance_text.rowid '
                         'WHERE guidance_text MATCH ? ORDER BY rank LIMIT 40', (query,)).fetchall()
    found = []
    for row in rows:
        words = set(re.findall(r'[a-z0-9]+', f"{row['question']} {row['answer']}".lower()))
        hit = sum(any(w.startswith(t[:5]) for w in words) for t in terms)
        if hit >= max(1, round(len(terms) * .6)) and all(row['answer'] != f['answer'] for f in found):
            found.append(dict(row))
        if len(found) == limit:
            break
    return found


if __name__ == '__main__' and sys.argv[1:2] == ['build']:
    build(Path(sys.argv[2]), Path(sys.argv[3]))
