"""Find open services and their versions with Nmap."""

import subprocess

from defusedxml import ElementTree

from ..knowledge import match, parse_cpe
from ..wording import service_name
from .scope import Target

MODES = {
    'quick': (['-p', '1-10000,11211,27017', '--max-retries', '1', '--min-rate', '500'], 240, 'the first 10,000 ports and two common databases'),
    'full': (['-p', '1-65535', '--min-rate', '500'], 900, 'all 65,535 ports'),
}
# Services that should rarely be reachable from elsewhere: (severity, what is wrong)
RISKY = {
    'ftp': ('medium', 'FTP sends passwords without protection', 'Anyone who can see the traffic can read the passwords.'),
    'telnet': ('high', 'Telnet sends everything without protection', 'Passwords and commands can be read by anyone who can see the traffic.'),
    'redis': ('high', 'A database is reachable from the network', 'Redis is meant for trusted machines only and is often left without a password.'),
    'mongodb': ('high', 'A database is reachable from the network', 'Databases should only accept connections from the servers that use them.'),
    'mysql': ('medium', 'A database is reachable from the network', 'Databases should only accept connections from the servers that use them.'),
    'postgresql': ('medium', 'A database is reachable from the network', 'Databases should only accept connections from the servers that use them.'),
    'ms-sql-s': ('medium', 'A database is reachable from the network', 'Databases should only accept connections from the servers that use them.'),
    'ms-wbt-server': ('medium', 'Remote desktop is reachable from the network', 'Remote desktop is a common way in. Put it behind a VPN.'),
    'microsoft-ds': ('medium', 'File sharing is reachable from the network', 'Shared folders should not be reachable by machines that do not need them.'),
    'vnc': ('high', 'Screen sharing is reachable from the network', 'Anyone who gets in can see and control the screen.'),
}


MOST_FINDINGS = 1000


class ScanError(RuntimeError):
    pass


def scan(target: Target, mode: str) -> dict:
    extra, limit, words = MODES[mode]
    # A connect scan needs no special privilege. The address was validated, so it cannot be read as an option.
    command = ['nmap', '-sT', '-sV', '-Pn', '-n', '-T4', *extra, '--host-timeout', f'{limit}s', '-oX', '-', target.address]
    try:
        done = subprocess.run(command, capture_output=True, timeout=limit + 30)
    except FileNotFoundError:
        raise ScanError('Nmap is not installed in this environment.') from None
    except subprocess.TimeoutExpired:
        raise ScanError(f'The port scan did not finish within {limit // 60} minutes.') from None
    if done.returncode:
        raise ScanError('The port scan stopped with an error. Check that the system is switched on and reachable.')
    return {**read_xml(done.stdout), 'covered': words, 'target': target.host, 'address': target.address}


def read_xml(xml: bytes) -> dict:
    try:
        root = ElementTree.fromstring(xml, forbid_dtd=False)
    except Exception:
        raise ScanError('This is not a readable Nmap XML report.') from None
    if root.tag != 'nmaprun':
        raise ScanError('This is not an Nmap XML report.')
    services, address, skipped = [], '', False
    for host in root.findall('host'):
        node = host.find('address')
        address = address or (node.get('addr', '') if node is not None else '')
        skipped = skipped or host.get('timedout') == 'true'
        for port in host.findall('ports/port'):
            state, service = port.find('state'), port.find('service')
            if state is None or state.get('state') != 'open' or len(services) >= 500 or not (port.get('portid') or '').isdecimal():
                continue
            get = service.get if service is not None else lambda *_: ''
            cpes = [c.text or '' for c in service.findall('cpe')] if service is not None else []
            services.append({'port': int(port.get('portid')), 'protocol': port.get('protocol', 'tcp'), 'name': (get('name') or '')[:40], 'product': (get('product') or '').replace(' key-value store', '')[:80],
                             'version': (get('version') or '')[:40], 'cpe': next((c for c in cpes if c.startswith('cpe:/a:')), '')[:200],
                             'label': service_name(int(port.get('portid')), (get('name') or '')[:40])})
    return {'services': services, 'address': address, 'incomplete': skipped}


def weaknesses(services: list[dict]) -> list[dict]:
    found = []
    for s in services:
        where = {'port': s['port'], 'source': 'Port scan'}
        if s['name'] in RISKY:
            severity, title, detail = RISKY[s['name']]
            found.append({**where, 'kind': 'service', 'severity': severity, 'title': title, 'detail': detail, 'evidence': f'Port {s["port"]} accepted a connection and identified itself as {s["product"] or s["name"]}.'})
        found += known_flaws(s['cpe'], s['port'], s['product'], 'Port scan')
    return found


def known_flaws(cpe: str, port: int, product: str, source: str) -> list[dict]:
    if not cpe:
        return []
    exact, _ = match(cpe)
    version = parse_cpe(cpe)[2]
    return [{'port': port, 'source': source, 'kind': 'cve', 'severity': v['severity'] if v['severity'] in ('critical', 'high', 'medium', 'low') else 'medium',
             'title': f'{v["id"]} in {product or parse_cpe(cpe)[1]} {version}', 'detail': v['summary'], 'cve': v['id'], 'score': v['score'], 'impact': v['impact'],
             'evidence': f'The service reports version {version}, which the archive lists as affected. Some systems fix flaws without changing the version, so confirm before acting.'} for v in exact]


def bounded(rows: list[dict], most: int = MOST_FINDINGS) -> tuple[list[dict], bool]:
    """Keep the most serious findings when there are more than anyone could read. Says whether any were left out."""
    if len(rows) <= most:
        return rows, False
    order = ('critical', 'high', 'medium', 'low')
    return sorted(rows, key=lambda w: order.index(w['severity']) if w['severity'] in order else 4)[:most], True


def unversioned(services: list[dict]) -> list[dict]:
    """Products with recorded flaws whose version could not be matched. Shown, never scored."""
    rows = []
    for s in services:
        if s['cpe']:
            _, others = match(s['cpe'])
            if others:
                rows.append({'port': s['port'], 'product': s['product'] or s['name'], 'count': others})
    return rows
