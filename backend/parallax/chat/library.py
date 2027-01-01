"""Finds passages in the local library, by the words used and by what the question means."""

import re
import threading

import numpy as np

from .. import knowledge
from .encoder import FILES, encoder

CVE = re.compile(r'\bCVE[-\s](\d{4})[-\s](\d{4,})\b', re.I)
STOP = frozenset('a an and are as at be by can could did do does for from give happen happens has have how i if in into is it its me my of on or our should some tell than that the their them there these they this to us was we were what when where which who why will with would you your about please explain describe example examples'.split())
ABOUT_RECORDS = frozenset('cve cves cvss vulnerability vulnerabilities flaw flaws bug bugs known exploit exploits published latest recent list show find any affecting affected version versions came come out new year reported discovered released many most serious critical worst'.split())
WIDE, KEEP = 40, 4
CLOSE = .61        # below this the best passage is about something else; see docs/audits
DEEP = 60          # how quickly a lower place in a ranking stops counting

_passages, _lock = None, threading.Lock()


def _vectors() -> np.ndarray:
    global _passages
    with _lock:
        if _passages is None:
            rows = np.concatenate([np.load(FILES / f'{name}.npy') for name in ('owasp', 'guide')]).astype(np.float32)    # the order of the guidance table
            _passages = rows / np.linalg.norm(rows, axis=1, keepdims=True)
    return _passages


def _terms(text: str) -> list[str]:
    return [t for t in dict.fromkeys(re.findall(r'[a-z0-9]+', text.lower())) if t not in STOP and len(t) > 1][:24]


def subject(text: str) -> str:
    """What an earlier question was about: "What is SQL injection?" gives "sql injection"."""
    return ' '.join(_terms(text)[:6])


def _either(terms: list[str]) -> str:
    return ' OR '.join(f'"{t}"' for t in terms)


def guidance(text: str, limit: int = KEEP) -> list[dict]:
    """The OWASP passages that best answer this, or nothing when the library does not cover it."""
    terms = _terms(text)
    near = _vectors() @ encoder().question(text)
    if not terms or near.max() < CLOSE:
        return []
    db = knowledge.archive()
    by_words = [r[0] for r in db.execute('SELECT rowid FROM guidance_text WHERE guidance_text MATCH ? ORDER BY bm25(guidance_text, 2.0, 1.0) LIMIT ?', (_either(terms), WIDE))]
    by_meaning = [int(n) + 1 for n in np.argsort(-near)[:WIDE]]
    places = {}
    for ranking, weight in ((by_words, 1), (by_meaning, 2)):
        for place, row in enumerate(ranking):
            places[row] = places.get(row, 0) + weight / (DEEP + place)
    found = []
    for row in sorted(places, key=lambda r: -places[r]):
        if near[row - 1] < CLOSE - .06:
            continue
        passage = dict(db.execute('SELECT * FROM guidance WHERE id=?', (row,)).fetchone()) | {'near': round(float(near[row - 1]), 3)}
        if all(passage['answer'] != f['answer'] for f in found):
            found.append(passage)
        if len(found) == limit:
            break
    return found


def numbers(text: str) -> list[str]:
    """Vulnerability numbers named in the text."""
    return list(dict.fromkeys(f'CVE-{year}-{number}' for year, number in CVE.findall(text)))


def records(text: str, limit: int = KEEP) -> list[dict]:
    """Vulnerabilities whose description has every telling word of the question. Used only when the question asks for vulnerabilities."""
    words = _terms(text)
    telling = [t for t in words if t not in ABOUT_RECORDS and not re.fullmatch(r'20[12]\d', t)]
    years = [t for t in words if re.fullmatch(r'20[12]\d', t)]
    if not telling or not {'cve', 'cves', 'vulnerability', 'vulnerabilities', 'flaw', 'flaws', 'exploit', 'exploits'} & set(words):
        return []
    rows = knowledge.archive().execute(
        'SELECT cve.* FROM cve_text JOIN cve_row ON cve_row.row = cve_text.rowid JOIN cve ON cve.id = cve_row.id WHERE cve_text MATCH ? '
        'ORDER BY bm25(cve_text) LIMIT 200', (' AND '.join(f'"{t}"' for t in telling),)).fetchall()
    rows = [dict(r) for r in rows if not years or r['id'][4:8] in years]
    return sorted(rows[:60], key=lambda r: -(r['score'] or 0))[:limit]
