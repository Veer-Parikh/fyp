"""Read reports saved by other tools: Nmap XML, ZAP JSON and SARIF."""

import json
from urllib.parse import urlsplit

from ..wording import shorten
from . import ports, zap

LEVELS = {'error': 'high', 'warning': 'medium', 'note': 'low', 'none': 'info'}


def read(data: bytes) -> dict:
    """Returns {source, services, weaknesses}."""
    text = data.decode('utf-8-sig', 'replace').lstrip()
    if text.startswith('<'):
        report = ports.read_xml(data)
        return {'source': 'Nmap report', 'services': report['services'], 'weaknesses': ports.weaknesses(report['services']), 'address': report['address']}
    try:
        report = json.loads(text)
    except (ValueError, RecursionError):
        raise ports.ScanError('This report could not be read. Use Nmap XML, ZAP JSON or SARIF.') from None
    if isinstance(report, dict) and isinstance(report.get('site'), list):
        rows, address = [], ''
        for site in (s for s in report['site'][:50] if isinstance(s, dict)):
            parts = urlsplit(str(site.get('@name') or ''))
            address = address or parts.hostname or ''
            port = int(site['@port']) if str(site.get('@port', '')).isdigit() else (443 if parts.scheme == 'https' else 80)
            alerts = [a for a in site.get('alerts') or [] if isinstance(a, dict)]
            rows += zap.from_alerts(alerts, port)
        return {'source': 'ZAP report', 'services': [], 'weaknesses': rows, 'address': address}
    if isinstance(report, dict) and isinstance(report.get('runs'), list):
        rows = {}
        for run in (r for r in report['runs'][:50] if isinstance(r, dict)):
            for result in (x for x in (run.get('results') or [])[:5000] if isinstance(x, dict)):
                message = (result.get('message') or {}).get('text', '') if isinstance(result.get('message'), dict) else ''
                place = ''
                try:
                    physical = result['locations'][0]['physicalLocation']
                    place = f'{physical["artifactLocation"]["uri"]}:{physical.get("region", {}).get("startLine", "")}'.rstrip(':')
                except (KeyError, IndexError, TypeError, AttributeError):
                    pass
                title = str(result.get('ruleId') or message or 'Unnamed finding')[:140]
                rows.setdefault((title, place), {'kind': 'code', 'severity': LEVELS.get(result.get('level'), 'medium'), 'title': title, 'detail': shorten(str(message), 600),
                                                 'evidence': f'Reported at {place}.'[:300] if place else 'No location was given.', 'source': 'SARIF report', 'port': None})
        return {'source': 'SARIF report', 'services': [], 'weaknesses': list(rows.values()), 'address': ''}
    raise ports.ScanError('This report format is not supported. Use Nmap XML, ZAP JSON or SARIF.')
