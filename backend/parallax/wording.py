"""Every sentence the product says about an attack lives here."""

import re

from .behaviour import FEATURES

ATTACKS = {
    'port_scan': {'title': 'Port scan', 'stage': 'look', 'technique': ('T1046', 'Network Service Discovery'),
                  'meaning': 'Someone is checking which doors are open. It does no damage by itself, but it is usually the first step.'},
    'password_guessing': {'title': 'Password guessing', 'stage': 'try', 'technique': ('T1110', 'Brute Force'),
                          'meaning': 'One password after another is being tried against a sign-in service.'},
    'syn_flood': {'title': 'SYN flood', 'stage': 'damage', 'technique': ('T1499.001', 'OS Exhaustion Flood'),
                  'meaning': 'A burst of connection requests meant to use up the machine so real visitors cannot connect.'},
    'udp_flood': {'title': 'UDP flood', 'stage': 'damage', 'technique': ('T1498', 'Network Denial of Service'),
                  'meaning': 'A burst of traffic meant to fill the network connection so nothing else gets through.'},
    'web_flood': {'title': 'Web flood', 'stage': 'damage', 'technique': ('T1499.002', 'Service Exhaustion Flood'),
                  'meaning': 'Far more web requests than a person could make, enough to slow or stop the site.'},
    'unclear': {'title': 'Unclear activity', 'stage': 'look', 'technique': None,
                'meaning': 'Unusual, but the detector is not confident enough to name it. Have a person look.'},
}
STAGES = (('look', 'Looking around'), ('try', 'Trying the door'), ('damage', 'Doing damage'))
SERVICES = {21: 'FTP', 22: 'SSH', 23: 'Telnet', 25: 'Email', 53: 'DNS', 80: 'Web', 110: 'Mail', 139: 'File sharing', 143: 'Mail', 389: 'Directory', 443: 'Secure web', 445: 'File sharing',
            1433: 'SQL Server', 3306: 'MySQL', 3389: 'Remote desktop', 5432: 'PostgreSQL', 5900: 'Screen sharing', 6379: 'Redis', 8080: 'Web', 8443: 'Secure web', 9200: 'Elasticsearch', 27017: 'MongoDB'}


def sure(p: float) -> str:
    """Rounding must never turn a strong guess into certainty."""
    return 'Over 99% confident' if p > .99 else f'{p:.0%} confident'


def service_name(port: int, fallback: str = '') -> str:
    return SERVICES.get(port) or (fallback.upper() if fallback and len(fallback) < 5 else fallback.capitalize()) or f'Port {port}'


def number(x: float) -> str:
    if x >= 100 or abs(x - round(x)) < .005:
        return f'{x:,.0f}'
    return f'{x:.1f}'.removesuffix('.0') if x >= 1 else f'{x:.2g}'


def duration(seconds: float) -> str:
    if seconds < 1:
        return 'under a second'
    if seconds < 90:
        n = round(seconds)
        return f'{n} second{"s" if n != 1 else ""}'
    minutes = round(seconds / 60)
    return f'{minutes} minutes'


def one(unit: str) -> str:
    first, *rest = unit.split(' ')
    return ' '.join([first.removesuffix('s'), *rest])


def listed(items: list[str]) -> str:
    return ' and '.join([', '.join(items[:-1]), items[-1]] if len(items) > 1 else items)


def quantity(feature: str, x: float) -> str:
    unit = FEATURES[feature][1]
    if unit == 'share':
        return 'under 1%' if 0 < x < .005 else f'{x:.0%}'
    if unit == 'ratio':
        return number(x)
    return f'{number(x)} {one(unit) if number(x) == "1" else unit}'


def reason(feature: str, value: float, normal: float) -> str:
    """One sentence comparing what happened with ordinary traffic."""
    v, n = quantity(feature, value), quantity(feature, normal)
    sentences = {
        'ports_tried': f'It tried {number(value)} different port{"s" if round(value) != 1 else ""}. Ordinary traffic uses {number(normal)}.',
        'packets_per_port': f'It sent {v} to each port. Ordinary is about {number(normal)}.',
        'connections_per_s': f'It opened {number(value)} new connections every second. Ordinary is about {number(normal)}.',
        'unanswered': f'{v} of its connection attempts got no answer.',
        'refused': f'{v} of the ports it tried turned it away.',
        'packets_per_s': f'It sent {number(value)} packets every second. Ordinary is about {number(normal)}.',
        'bytes_per_packet': f'Its packets averaged {v}. Ordinary is about {n}.',
        'reply_ratio': f'It got {number(value)} replies for each packet sent. Ordinary is about {number(normal)}.',
        'udp_share': f'{v} of its packets used UDP.' if value else 'None of its packets used UDP.',
        'packets_per_connection': f'Each connection carried {v}. Ordinary is about {number(normal)}.',
        'logins_per_s': f'It made about {number(value)} sign-in attempts every second. Ordinary is close to none.',
        'web_requests_per_s': f'It made {number(value)} web requests every second. Ordinary is {"about " + number(normal) if normal >= .05 else "close to none"}.',
        'busiest_port': f'{v} of its traffic went to a single port.' if value >= .5 else f'Its traffic was spread thinly. No port got more than {"1%" if value < .01 else v} of it.',
        'sources': f'{number(value)} machine{"s were" if round(value) != 1 else " was"} contacting the target at the time.',
        'target_packets_per_s': f'The target was receiving {number(value)} packets every second in total.',
        'rhythm': 'Its timing was very even, like a program.' if value < .6 else f'Its timing varied ({number(value)} against an ordinary {number(normal)}).',
    }
    return sentences[feature]


def flip_sentence(flip: dict | None) -> str:
    if not flip:
        return 'No single change would have made this look ordinary. Several signs point the same way.'
    name, unit = FEATURES[flip['feature']]
    if flip['to'] < flip['from'] and number(flip['to']) == '0':
        return f'It would have looked ordinary if "{name.lower()}" had been close to zero, instead of {quantity(flip["feature"], flip["from"])}.'
    bound = 'or fewer' if flip['to'] < flip['from'] else 'or more'
    return f'It would have looked ordinary if "{name.lower()}" had been {quantity(flip["feature"], flip["to"])} {bound}, instead of {quantity(flip["feature"], flip["from"])}.'


def headline(d: dict) -> str:
    source = f'{d["source_count"]:,} machines' if d['source_count'] > 1 else d['source']
    took, target, ports = duration(d['end'] - d['start']), d['target'], d['ports_tried']
    main = d['main_port']
    place = f'{service_name(main)} (port {main})' if main else 'many ports'
    answered = len(d['answered'])
    return {
        'port_scan': f'{source} tried {ports:,} ports on {target} in {took} and {answered or "none"} answered.',
        'password_guessing': f'{source} opened {d["connections"]:,} connections to {place} on {target} in {took}.',
        'syn_flood': f'{source} sent {d["connections"]:,} connection requests to {target}, aimed at {place if d["focused"] else f"{ports:,} ports"}, in {took}.',
        'udp_flood': f'{source} sent {d["packets"]:,} UDP packets ({d["bytes"] / 1e6:.1f} MB) to {target} in {took}.',
        'web_flood': f'{source} opened {d["connections"]:,} connections to {place} on {target} in {took}.',
        'unclear': f'{source} sent {d["packets"]:,} packets to {target} in {took}.',
    }[d['label']]


def shorten(text: str, most: int) -> str:
    """Fit long outside text in a limit: end at a sentence when a good part of it survives, otherwise at a word."""
    text = text.strip()
    if len(text) < most:
        return text
    cut = text[:most - 1]
    stops = [m.end() for m in re.finditer(r'[.!?](?=\s)', cut)]
    if stops and stops[-1] >= most // 2:
        return cut[:stops[-1]]
    word = max(text.rfind(space, 0, most) for space in ' \n\t')
    return (text[:word] if word > 0 else cut).rstrip(' ,;:(') + '…'
