"""Every sentence Parallax says about an attack lives here."""

from ..wording import duration, listed, service_name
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


def sure(p: float) -> str:
    """Rounding must never turn a strong guess into certainty."""
    return 'Over 99% confident' if p > .99 else f'{p:.0%} confident'


def number(x: float) -> str:
    if x >= 100 or abs(x - round(x)) < .005:
        return f'{x:,.0f}'
    return f'{x:.1f}'.removesuffix('.0') if x >= 1 else f'{x:.2g}'


def one(unit: str) -> str:
    first, *rest = unit.split(' ')
    return ' '.join([first.removesuffix('s'), *rest])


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


def _name(port: int) -> str:
    return {'Web': 'the website', 'Secure web': 'the website'}.get(service_name(port), service_name(port)) if port else 'the system'


def outcome(d: dict) -> str:
    """How the target held up, as far as packet headers can show."""
    took, n = duration(d['end'] - d['start']), d['connections']
    answered = d['main_port'] in d['answered'] or d['replies'] > d['packets'] * .3
    name = _name(d['main_port'])
    capital = name[0].upper() + name[1:]
    if d['label'] == 'port_scan':
        ports = d['answered']
        shown = listed([f'{service_name(p)} ({p})' if not service_name(p).startswith('Port') else str(p) for p in ports[:6]])
        if not ports:
            return 'Nothing answered, so it learned very little.'
        return f'It found {len(ports)} open port{"s" if len(ports) > 1 else ""}: {shown}{f", and {len(ports) - 6} more" if len(ports) > 6 else ""}.'
    if d['label'] == 'password_guessing':
        return (f'{capital} kept answering through all {n:,} connections, with no pause or block. ' if answered else 'Few attempts got an answer, so something slowed it down or blocked it. ') + 'Packet headers can\'t show whether a password worked.'
    if d['label'] == 'web_flood':
        return f'{capital} tried to answer all of it. Nothing limited how much one visitor could ask for.' if answered else 'Much of it went unanswered. The service was overloaded, or something was blocking it.'
    if d['label'] in ('syn_flood', 'udp_flood'):
        return f'{d["packets"]:,} packets reached {d["target"]} in {took}. Nothing filtered them on the way.'
    return f'It got {d["replies"]:,} packets back.'


def response(d: dict) -> list[str]:
    """What to do about it, most urgent first."""
    crowd = d['source_count'] > 1
    block = f'{d["source_count"]:,} machines took part, so blocking single addresses will not help much.' if crowd else f'Block {d["source"]} at the firewall for now. It can come back from another address.'
    log = f'the {service_name(d["main_port"])} log' if d['main_port'] else 'the sign-in logs'
    who = 'these machines' if crowd else d['source']
    return {
        'port_scan': [f'Find out whether you know {who}. If it is one of your own machines, check it for malware.', block, 'Compare the ports that answered with the ones you meant to leave open.'],
        'password_guessing': [f'Look in {log} for a successful sign-in from {who}. If there is one, treat that account as taken over.', block, 'Turn on a lockout or a growing delay after five wrong passwords.', 'Use keys or a second step instead of passwords where the service allows it.'],
        'web_flood': ['Limit requests and connections for each address at the web server or proxy.', block, 'If the site is public, put a caching or protection service in front of it.'],
        'syn_flood': ['Turn on SYN cookies on the server or firewall. Most systems have the setting.', block, 'For floods larger than your connection, ask your provider to absorb them.'],
        'udp_flood': ['Limit or drop unexpected UDP traffic at the firewall.', block, 'For floods larger than your connection, ask your provider to absorb them.'],
        'unclear': [f'Ask whether anyone expected this traffic from {who}.', 'Save the recording and look at the conversation in Wireshark.'],
    }[d['label']]


def place(d: dict) -> dict:
    """Where it landed: one service, or the system as a whole."""
    port = d['main_port'] if d['main_port'] and d['label'] != 'port_scan' and (d['focused'] or d['ports_tried'] == 1) else None
    if port:
        return {'port': port, 'name': service_name(port), 'note': ''}
    answered = f'{len(d["answered"]) or "none"} answered' if d['label'] == 'port_scan' else ''
    return {'port': None, 'name': f'{d["ports_tried"]:,} ports' if d['ports_tried'] > 1 else 'Whole system', 'note': answered}


VERBS = {'port_scan': 'looked for open doors', 'password_guessing': 'guessed {} passwords', 'web_flood': 'flooded the {} service', 'syn_flood': 'flooded {host} with connection requests',
         'udp_flood': 'flooded {host} with UDP traffic'}


def what_it_did(d: dict) -> str:
    place = {'Web': 'web', 'Secure web': 'web'}.get(service_name(d['main_port']), service_name(d['main_port'])) if d['main_port'] else 'sign-in'
    return VERBS[d['label']].replace('{host}', d['target']).format(place)
