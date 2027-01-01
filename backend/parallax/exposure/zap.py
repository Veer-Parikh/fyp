"""Optional deeper web scan with OWASP ZAP, when it is running beside Parallax."""

import os
import time

import httpx

from ..wording import shorten
from .ports import ScanError
from .scope import Target

SEVERITY = {'High': 'high', 'Medium': 'medium', 'Low': 'low', 'Informational': 'info'}


def url() -> str:
    return os.getenv('ZAP_URL', '').rstrip('/')


def available() -> bool:
    if not url():
        return False
    try:
        return httpx.get(f'{url()}/JSON/core/view/version/', timeout=1.5, trust_env=False).status_code == 200
    except httpx.HTTPError:
        return False


def scan(target: Target, port: int, secure: bool, progress, budget: float = 240) -> dict:
    """Spider and passive rules only. Parallax never sends attack payloads."""
    site = f'{"https" if secure else "http"}://{target.address}:{port}'
    end = time.monotonic() + budget
    with httpx.Client(base_url=url(), timeout=20, trust_env=False) as client:
        def call(path, **params):
            try:
                r = client.get(f'/JSON/{path}/', params=params)
                r.raise_for_status()
                return r.json()
            except (httpx.HTTPError, ValueError):
                raise ScanError('ZAP stopped responding during the scan.') from None
        progress('ZAP is visiting pages')
        # Filling in forms could create or change records on the system being checked.
        for option in ('setOptionProcessForm', 'setOptionPostForm'):
            call(f'spider/action/{option}', Boolean='false')
        call('core/action/accessUrl', url=site, followRedirects='false')
        spider = call('spider/action/scan', url=site, maxChildren='25', recurse='true', subtreeOnly='true')['scan']
        finished = True
        while int(call('spider/view/status', scanId=spider)['status']) < 100:
            if time.monotonic() > end:
                call('spider/action/stop', scanId=spider)
                finished = False
                break
            time.sleep(1)
        progress('ZAP is reading responses')
        while int(call('pscan/view/recordsToScan')['recordsToScan']) > 0 and time.monotonic() < end:
            time.sleep(1)
        alerts = call('core/view/alerts', baseurl=site, start='0', count='500')['alerts']
    return {'site': site, 'port': port, 'weaknesses': from_alerts(alerts, port), 'finished': finished}


def from_alerts(alerts: list[dict], port: int | None) -> list[dict]:
    found = {}
    for a in alerts[:5000]:
        title = str(a.get('alert') or a.get('name') or 'Unnamed alert')[:140]
        risk = str(a.get('risk') or a.get('riskdesc') or '').split(' ')[0]
        row = found.setdefault(title, {'kind': 'web', 'fix': 'headers', 'severity': SEVERITY.get(risk, 'info'), 'title': title, 'detail': _plain(a.get('description') or a.get('desc')),
                                       'remedy': _plain(a.get('solution')), 'evidence': '', 'source': 'ZAP', 'port': port, 'url': str(a.get('url') or '')[:300], 'count': 0})
        row['count'] += 1
        row['evidence'] = f'ZAP reported this on {row["count"]} page{"s" if row["count"] > 1 else ""}.'
    return list(found.values())


def _plain(text) -> str:
    import re
    return shorten(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', str(text or ''))), 600)
