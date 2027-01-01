"""Read saved defensive tool reports. Never run a scanner or fetch report URLs."""

import html
import re
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree

SERVICE_LIMIT = 5000
MARKUP = re.compile(r'<[^>]*>')
SIMPLE_DOCTYPE = re.compile(r'<!DOCTYPE\s+(?:nmaprun|OWASPZAPReport)\s*>')
ZAP_RISK = {'3': 'error', 'high': 'error', '2': 'warning', 'medium': 'warning',
            '1': 'note', 'low': 'note', '0': 'none', 'info': 'none', 'informational': 'none'}


def text(value, limit=512):
    return value[:limit] if isinstance(value, str) else ''


def plain(value):
    return ' '.join(html.unescape(MARKUP.sub(' ', text(value, 4000))).split())[:1000]


def location(value):
    raw = text(value, 2048)
    try:
        url = urlsplit(raw)
        if url.scheme not in ('http', 'https') or not url.hostname:
            return ''
        host = url.hostname
        if ':' in host:
            host = f'[{host}]'
        if url.port:
            host = f'{host}:{url.port}'
        return urlunsplit((url.scheme, host, url.path, '', ''))[:512]
    except ValueError:
        return ''


def rows(value, limit=SERVICE_LIMIT):
    if not isinstance(value, list) or len(value) > limit or any(not isinstance(item, dict) for item in value):
        raise ValueError('Invalid or excessive report records.')
    return value


def service(host, row):
    candidate = row.get('port')
    if isinstance(candidate, str) and re.fullmatch(r'[0-9]{1,5}', candidate):
        candidate = int(candidate)
    protocol = row.get('protocol')
    if type(candidate) is not int or not 1 <= candidate <= 65535 or protocol not in ('tcp', 'udp', 'sctp'):
        return None
    if row.get('state') != 'open':
        return None
    return {'host': text(host, 255), 'port': candidate, 'protocol': protocol,
            'service': text(row.get('service'), 128), 'product': text(row.get('product'), 180)}


def nmap_services(root):
    inventory = []
    for host in root.iterfind('host'):
        address = next((a.get('addr', '') for a in host.iterfind('address') if a.get('addrtype') in ('ipv4', 'ipv6')), '')
        if not address:
            continue
        for port in host.iterfind('ports/port'):
            status = port.find('state')
            detected = port.find('service')
            row = service(address, {
                'port': port.get('portid'), 'protocol': port.get('protocol'),
                'state': status.get('state') if status is not None else '',
                'service': detected.get('name') if detected is not None else '',
                'product': detected.get('product') if detected is not None else '',
            })
            if row:
                inventory.append(row)
                if len(inventory) > SERVICE_LIMIT:
                    raise ValueError('Too many reported services.')
    return inventory


def zap_alerts(alerts, fallback=''):
    for alert in rows(alerts):
        rule = text(str(alert.get('pluginid') or alert.get('pluginId') or alert.get('alertRef') or 'unclassified'), 128)
        title = plain(alert.get('name') or alert.get('alert') or 'Review alert')
        risk = str(alert.get('riskcode', alert.get('risk', 'informational'))).lower()
        description = plain(alert.get('desc') or alert.get('description'))
        remediation = plain(alert.get('solution'))
        instances = rows(alert.get('instances', []))
        for item in instances or [alert]:
            yield {'rule': rule, 'title': title, 'description': description or title,
                   'location': location(item.get('uri') or item.get('url') or fallback),
                   'remediation': remediation, 'severity': ZAP_RISK.get(risk, 'none')}


def xml_report(raw):
    raw = SIMPLE_DOCTYPE.sub('', raw, count=1)
    if re.search(r'<!\s*(?:DOCTYPE|ENTITY)\b', raw, re.IGNORECASE):
        raise ValueError('Unsupported XML document declaration.')
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError as exc:
        raise ValueError('Invalid XML report.') from exc
    if root.tag == 'nmaprun':
        return 'nmap', nmap_services(root), ()
    if root.tag != 'OWASPZAPReport':
        raise ValueError('Expected Nmap XML or traditional ZAP XML.')

    def alerts():
        for site in root.iterfind('site'):
            for alert in site.iterfind('alerts/alertitem'):
                record = {name: ''.join(item.itertext()) if (item := alert.find(name)) is not None else ''
                          for name in ('pluginid', 'name', 'alert', 'riskcode', 'desc', 'solution')}
                record['instances'] = [{'uri': item.findtext('uri')} for item in alert.iterfind('instances/instance')]
                yield from zap_alerts([record], site.get('name', ''))
    return 'zap', (), alerts()


def json_tool_report(report):
    if 'site' in report:
        sites = rows(report['site'], 500)
        alerts = (alert for site in sites for alert in zap_alerts(site.get('alerts', []), site.get('@name', '')))
        return 'zap', (), alerts
    result = report.get('result')
    if not isinstance(result, dict) or not ('nmap' in result or 'zap' in result):
        return None
    nmap, zap = result.get('nmap', {}), result.get('zap', {})
    if not isinstance(nmap, dict) or not isinstance(zap, dict):
        raise ValueError('Invalid prior analysis report.')
    target = text(result.get('target'), 255)
    if isinstance(nmap.get('ports'), dict):
        inventory = ()
    else:
        inventory = (item for raw in rows(nmap.get('ports', [])) if (item := service(target, raw)))
    active = rows(zap.get('alerts', []))
    passive = rows(zap.get('passive', []))
    return 'legacy', inventory, zap_alerts(active + passive)
