"""Join what is exposed with what is attacking it, and work out what to fix first.

A path runs: who, how, door (an open port), weakness, consequence. Its chance is
pressure on the door times how serious the weakness is. Every number here is a stated
judgement, not a prediction; the interface shows the working.
"""

from collections import defaultdict
from ipaddress import ip_address

from .exposure.ports import RISKY, unversioned
from .wording import ATTACKS, duration, listed, service_name

SEVERITY = {'critical': .9, 'high': .7, 'medium': .4, 'low': .15, 'info': .03}
REACHABLE, LOOKED_AT = .15, .45
PRESSURE = {'port_scan': LOOKED_AT, 'unclear': .3, 'password_guessing': .85, 'web_flood': .8, 'syn_flood': .8, 'udp_flood': .8}
PRESSURE_WORDS = ((.7, 'Under attack'), (.4, 'Someone looked at it'), (.2, 'Unusual activity'), (0, 'Reachable, no activity seen'))
OTHERS = .25          # weight of the second and later weaknesses behind the same door
LEVELS = ((75, 'critical'), (50, 'high'), (25, 'medium'), (0, 'low'))
CONSEQUENCES = {
    'takeover': 'Someone else controls the system',
    'data': 'Private data is read',
    'account': 'Someone signs in as a real user',
    'outage': 'The service stops for everyone',
    'visitors': 'Visitors are tricked or tracked',
}
EFFORT = {1: 'Minutes', 2: 'About an hour', 3: 'A day or more'}
PASSIVE = {21: 'ftp', 23: 'telnet', 445: 'microsoft-ds', 1433: 'ms-sql-s', 3306: 'mysql', 3389: 'ms-wbt-server', 5432: 'postgresql', 5900: 'vnc', 6379: 'redis', 27017: 'mongodb'}
DATABASES = {'redis', 'mongodb', 'mysql', 'postgresql', 'ms-sql-s'}
MAX_DOORS, MAX_HOSTS = 40, 30
CODE, EVERYTHING = 0, -1    # door numbers that are not ports: source code, and the system as a whole


def level(score: float) -> str:
    return next(name for floor, name in LEVELS if score >= floor)


def _consequence(w: dict) -> str:
    if w['kind'] == 'login':
        return 'account'
    if w['kind'] in ('capacity', 'flood'):
        return 'outage'
    if w['kind'] == 'service':
        return 'data' if 'database' in w['title'] else 'account'
    if w['kind'] == 'web':
        return 'account' if w.get('fix') == 'tls' else 'visitors'
    c, i, a = (w.get('impact') or 'NNN').ljust(3, 'N')[:3]
    if i == 'H':
        return 'takeover'
    if c == 'H':
        return 'data'
    return 'outage' if a == 'H' else 'data'


def _numbered(investigation: dict) -> tuple[list[dict], list[dict]]:
    """Every detection and scan with its evidence number."""
    detections = [{**d, 'capture': c['id'], 'capture_name': c['name'], 'offset': d['start'] - c['analysis']['start'], 'began': c['analysis']['start']}
                  for c in investigation['captures'] for d in c['analysis']['detections']]
    detections.sort(key=lambda d: d['start'])
    for n, d in enumerate(detections, 1):
        d['id'] = f'D{n}'
    return detections, [{**s, 'id': f'S{n}'} for n, s in enumerate(investigation['scans'], 1)]


def _hosts(investigation, detections, scans) -> list[str]:
    hosts = [s['address'] for s in scans if s['address']] + [d['target'] for d in detections]
    if investigation.get('same_system') and any(s['address'] for s in scans):
        hosts = [s['address'] for s in scans if s['address']]
    return list(dict.fromkeys(hosts))


def _doors(host, investigation, detections, scans) -> dict[int, dict]:
    doors: dict[int, dict] = {}

    def door(port, **extra):
        d = doors.setdefault(port, {'host': host, 'port': port, 'service': '', 'label': service_name(port), 'product': '', 'version': '', 'cpe': '', 'seen_by': [], 'weaknesses': []})
        d.update({k: v for k, v in extra.items() if v})
        return d

    known = set()
    for s in scans:
        if s['address'] and s['address'] != host:
            continue
        for v in s['services']:
            d = door(v['port'], service=v['name'], label=v['label'], product=v['product'], version=v['version'], cpe=v['cpe'])
            d['seen_by'] = sorted({*d['seen_by'], 'scan'})
        for w in s['weaknesses']:
            d = door(w['port'] or 0)
            # Two scanners often report the same flaw under slightly different names.
            flaw = d['port'], w.get('cve') or w['title']
            if flaw not in known:
                known.add(flaw)
                d['weaknesses'].append({**w, 'scan': s['id']})
            d['seen_by'] = sorted({*d['seen_by'], 'scan'})
    for c in investigation['captures']:
        names = [host, *([] if not investigation.get('same_system') else {d['target'] for d in detections})]
        for name in names:
            for port in c['analysis']['open_ports'].get(name, []):
                d = door(port)
                d['seen_by'] = sorted({*d['seen_by'], 'capture'})
                if port in PASSIVE and not any(w['kind'] == 'service' for w in d['weaknesses']):
                    severity, title, detail = RISKY[PASSIVE[port]]
                    d['weaknesses'].append({'port': port, 'kind': 'service', 'severity': severity, 'title': title, 'detail': detail, 'source': 'Traffic',
                                            'evidence': f'Port {port} accepted connections in the recorded traffic.'})
    for d in detections:
        if d['label'] in ('syn_flood', 'udp_flood'):
            door(d['main_port'] or EVERYTHING)
        elif d['main_port'] and d['label'] != 'port_scan':
            door(d['main_port'])
    for number, name in ((CODE, 'Source code'), (EVERYTHING, 'Whole system')):
        if number in doors:
            doors[number]['label'] = name
    return doors


def _activity(door, detections) -> list[dict]:
    hits = []
    for d in detections:
        if d['label'] == 'port_scan':
            on_it = door['port'] in d['answered'] or door['port'] in d['top_ports']
        else:
            on_it = (d['main_port'] or EVERYTHING) == door['port']
        if on_it:
            hits.append(d)
    return hits


def _seen_from_both_sides(door, activity) -> list[dict]:
    """Weaknesses that only show up when the attack and the service are looked at together."""
    found = []
    for d in activity:
        took, answered = duration(d['end'] - d['start']), door['port'] in d['answered'] or d['replies'] > d['packets'] * .3
        common = {'port': door['port'], 'source': 'Both angles', 'detection': d['id']}
        if d['label'] in ('syn_flood', 'udp_flood'):
            found.append({**common, 'kind': 'flood', 'severity': 'high', 'source': 'Traffic', 'title': 'Nothing filtered the flood before it arrived',
                          'detail': 'The packets got all the way here. A flood can fill the connection or keep the system too busy to answer anyone else.',
                          'evidence': f'{d["packets"]:,} flood packets reached {door["host"]} in {took}.'})
        if not answered:
            continue
        if d['label'] == 'password_guessing':
            found.append({**common, 'kind': 'login', 'severity': 'high', 'title': 'Nothing stopped the password guessing',
                          'detail': 'The service kept accepting new attempts. With enough time, a weak password will be found.',
                          'evidence': f'{door["label"]} kept answering through {d["connections"]:,} connections in {took}, with no pause or block.'})
        elif d['label'] == 'web_flood':
            found.append({**common, 'kind': 'capacity', 'severity': 'high', 'title': 'Nothing limits how much one visitor can ask for',
                          'detail': 'The service tried to answer everything it was sent, so a bigger burst could stop it.',
                          'evidence': f'{door["label"]} kept answering through {d["connections"]:,} connections in {took}.'})
    return list({w['kind']: w for w in found}.values())


def _graph(host, investigation, detections, scans) -> dict:
    mine = detections if investigation.get('same_system') else [d for d in detections if d['target'] == host]
    doors = []
    for door in _doors(host, investigation, mine, scans).values():
        activity = _activity(door, mine)
        door['activity'] = [d['id'] for d in activity]
        door['weaknesses'] = sorted(door['weaknesses'] + _seen_from_both_sides(door, activity), key=lambda w: -SEVERITY[w['severity']])
        door['pressures'] = [{'detection': d['id'], 'source': d['source'] if d['source_count'] == 1 else None, 'value': PRESSURE[d['label']]} for d in activity]
        doors.append(door)
    doors.sort(key=lambda d: (-max([p['value'] for p in d['pressures']], default=0), -sum(SEVERITY[w['severity']] for w in d['weaknesses'][:3]), d['port']))
    hidden, doors = doors[MAX_DOORS:], doors[:MAX_DOORS]
    w = 0
    for n, door in enumerate(doors, 1):
        door['id'] = f'P{n}'
        for weakness in door['weaknesses']:
            w += 1
            weakness.update(id=f'W{w}', door=door['id'], consequence=_consequence(weakness))
    return {'host': host, 'doors': doors, 'detections': mine, 'hidden_doors': len(hidden)}


def _paths(graph: dict, fixes: list[dict] = ()) -> list[dict]:
    closed = {d for f in fixes for d in f['closes']}
    gone = {w for f in fixes for w in f['removes']}
    blocked = {s for f in fixes for s in f['blocks']}
    paths = []
    for door in graph['doors']:
        if door['id'] in closed:
            continue
        # A blocked attacker can come back from another address, so some pressure stays.
        values = [(max(REACHABLE, p['value'] * .5) if p['source'] in blocked else p['value'], p['detection']) for p in door['pressures']]
        pressure, cause = max(values, default=(REACHABLE, None))
        left = [w for w in door['weaknesses'] if w['id'] not in gone]
        for n, w in enumerate(left):
            paths.append({'door': door['id'], 'weakness': w['id'], 'consequence': w['consequence'], 'detection': cause,
                          'pressure': round(pressure, 3), 'severity': SEVERITY[w['severity']], 'chance': pressure * SEVERITY[w['severity']] * (1 if n == 0 else OTHERS)})
    return paths


def _score(paths: list[dict]) -> float:
    safe = 1.0
    for p in paths:
        safe *= 1 - p['chance']
    return 100 * (1 - safe)


def _candidate_fixes(graph: dict) -> list[dict]:
    fixes = []

    def add(key, kind, effort, title, why, steps, closes=(), removes=(), blocks=()):
        fixes.append({'id': key, 'kind': kind, 'effort': effort, 'effort_words': EFFORT[effort], 'title': title, 'why': why, 'steps': steps,
                      'closes': list(closes), 'removes': list(removes), 'blocks': list(blocks)})

    headers = []
    for door in graph['doors']:
        port, name, weak = door['port'], door['label'], door['weaknesses']
        ids = lambda test: [w['id'] for w in weak if test(w)]
        web = 'http' in door['service'] or name in ('Web', 'Secure web')
        if [w for w in weak if w['kind'] != 'flood'] and port > 0 and not web:
            database = door['service'] in DATABASES or PASSIVE.get(port) in DATABASES
            add(f'close-{port}', 'close', 1, f'Stop other machines reaching {name} (port {port})',
                f'{name} {"is a database and only its own application needs it" if database else "does not need to be reachable by everyone"}. Closing it removes every weakness behind it.',
                [f'List which machines really need port {port}.', f'In the firewall, allow those and block port {port} for everyone else.',
                 *([f'Set {name} to listen only on 127.0.0.1 if its application runs on the same machine.'] if database else []), 'Run the port scan again and check the door is gone.'], closes=[door['id']])
        flaws = [w for w in weak if w['kind'] == 'cve']
        if flaws:
            product = f'{door["product"] or name}'.strip()
            add(f'update-{port}', 'update', 2, f'Update {product}{" on port " + str(port)}',
                f'Version {door["version"] or "in use"} has {len(flaws)} known flaw{"s" if len(flaws) > 1 else ""}, the worst being {flaws[0]["cve"]}.',
                [f'Check whether your system vendor already fixed {flaws[0]["cve"]} in the installed package.', f'Install the newest supported version of {product}.', 'Restart the service and run the scan again.'], removes=[w['id'] for w in flaws])
        if ids(lambda w: w['kind'] == 'login'):
            add(f'lock-{port}', 'limit', 2, f'Lock {name} sign-ins after a few wrong passwords', 'The guessing was never slowed down.',
                ['Turn on a lockout or growing delay after five failed attempts.', 'Use keys or a second step instead of passwords where the service allows it.', 'Start the password guessing drill again and check that attempts are refused.'],
                removes=ids(lambda w: w['kind'] == 'login'))
        if ids(lambda w: w['kind'] == 'capacity'):
            add(f'limit-{port}', 'limit', 2, f'Limit how fast one visitor can use {name} (port {port})', 'The service tried to answer everything it was sent.',
                ['Set a limit on requests and connections per address at the web server or proxy.', 'Return a "too many requests" answer above the limit.', 'Put a caching or protection service in front if the site is public.'],
                removes=ids(lambda w: w['kind'] == 'capacity'))
        if ids(lambda w: w['kind'] == 'flood'):
            add(f'filter-{port}', 'limit', 2, f'Filter floods before they reach {graph["host"]}', 'The flood was not stopped on the way in.',
                ['Turn on SYN cookies on the server or firewall. Most systems have the setting.', 'Limit new connections and UDP packets per address at the firewall.', 'For floods larger than your connection, ask your provider or a protection service to absorb them.'],
                removes=ids(lambda w: w['kind'] == 'flood'))
        if ids(lambda w: w.get('fix') == 'tls'):
            add(f'https-{port}', 'encrypt', 2, f'Serve {name} over https', 'People type passwords into a page that anyone on the network can read.',
                ['Get a certificate, for example from your internal authority or a free public one.', 'Redirect every http page to https.', 'Mark cookies as Secure.'], removes=ids(lambda w: w.get('fix') == 'tls'))
        headers += ids(lambda w: w['kind'] == 'web' and w.get('fix') != 'tls')
        if ids(lambda w: w['kind'] == 'code'):
            add('code', 'code', 3, 'Fix the findings in the source code', 'An imported report lists problems in the code itself.', ['Start with the high findings.', 'Add a test that fails before each fix.', 'Run the code scanner again.'], removes=ids(lambda w: w['kind'] == 'code'))
    if headers:
        add('headers', 'headers', 1, 'Add the missing protective settings to the website', f'{len(headers)} small gap{"s" if len(headers) > 1 else ""} can be closed in one change to the web server.',
            ['Send Content-Security-Policy, X-Frame-Options and X-Content-Type-Options with every page.', 'Mark cookies HttpOnly and SameSite.', 'Stop sending the server name and version.'], removes=headers)
    sources = defaultdict(set)
    for d in graph['detections']:
        if d['source_count'] == 1 and d['label'] != 'unclear':
            sources[d['source']].add(ATTACKS[d['label']]['title'].lower())
    for source, did in list(sources.items())[:5]:
        add(f'block-{source}', 'block', 1, f'Block {source} for now', f'It is behind the {listed(sorted(did))}. This buys time, but an attacker can return from another address.',
            [f'Block {source} at the firewall.', 'If it is one of your own machines, disconnect it and check it for malware.', 'Remove the block once the other fixes are in.'], blocks=[source])
    return fixes


def _order(graph: dict, fixes: list[dict]) -> list[dict]:
    """Repeatedly take the fix that removes the most risk for the effort."""
    chosen, left, now = [], list(fixes), _score(_paths(graph))
    while left:
        best = max(left, key=lambda f: ((now - _score(_paths(graph, [*chosen, f]))) / f['effort'], -f['effort'], f['id']))
        after = _score(_paths(graph, [*chosen, best]))
        alone = _score(_paths(graph)) - _score(_paths(graph, [best]))
        chosen.append({**best, 'before': round(now, 1), 'after': round(after, 1), 'alone': round(alone, 1)})
        left.remove(best)
        now = after
    # A fix that changes nothing once the earlier ones are in is an alternative, not a step.
    for f in chosen:
        f['alternative'] = f['before'] - f['after'] < .05
    return sorted(chosen, key=lambda f: f['alternative'])


def _join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f'{", ".join(words[:-1])} and {words[-1]}'


VERBS = {'port_scan': 'looked for open doors', 'password_guessing': 'guessed {} passwords', 'web_flood': 'flooded the {} service', 'syn_flood': 'flooded {host} with connection requests',
         'udp_flood': 'flooded {host} with UDP traffic', 'unclear': 'did something unusual'}


def _tell(graph, fixes, score) -> tuple[str, str]:
    doors, found = graph['doors'], graph['detections']
    weak = sum(len(d['weaknesses']) for d in doors)
    first = next((f for f in fixes if not f['alternative']), None)
    known = [d for d in found if d['label'] != 'unclear']
    if known:
        by = defaultdict(list)
        for d in known:
            verb = VERBS[d['label']].replace('{host}', graph['host']).format({'Web': 'web', 'Secure web': 'web'}.get(service_name(d['main_port']), service_name(d['main_port'])) if d['main_port'] else 'open')
            if verb not in by[d['source'] if d['source_count'] == 1 else 'A crowd of machines']:
                by[d['source'] if d['source_count'] == 1 else 'A crowd of machines'].append(verb)
        who, did = next(iter(by.items()))
        others = len(by) - 1
        headline = f'{who} {_join(did)}' + (f', and {others} other{"s" if others > 1 else ""} joined in.' if others else '.')
    elif found:
        headline = f'Something unusual is happening on {graph["host"]}.'
    elif weak:
        headline = f'{graph["host"]} has {weak} weak point{"s" if weak != 1 else ""}, and nobody has been seen using them.'
    elif doors:
        headline = f'{graph["host"]} looks healthy from here.'
    else:
        headline = f'Nothing is exposed on {graph["host"]}.'
    parts = []
    real = [d for d in doors if d['port'] > 0]
    if real:
        attacked = [d for d in real if d['pressures'] and d['weaknesses']]
        parts.append(f'{len(real)} door{"s are" if len(real) != 1 else " is"} open on {graph["host"]}' + (f', and {len(attacked)} of them {"are" if len(attacked) != 1 else "is"} both weak and being tried.' if attacked else '.'))
    if first and score >= 1:
        parts.append(f'Start here: {first["title"][0].lower()}{first["title"][1:]}. That takes the risk from {first["before"]:.0f} to {first["after"]:.0f}.')
    return headline, ' '.join(parts)


def build(investigation: dict, focus: str | None = None, chosen: list[str] = ()) -> dict:
    detections, scans = _numbered(investigation)
    hosts = _hosts(investigation, detections, scans)
    graphs = {}
    for host in hosts[:MAX_HOSTS]:
        graphs[host] = _graph(host, investigation, detections, scans)
    ranked = sorted(({'host': h, 'risk': round(_score(_paths(g))), 'attacks': len(g['detections']), 'doors': len(g['doors'])} for h, g in graphs.items()), key=lambda r: (-r['risk'], -r['attacks']))
    scanned, attacked = {s['address'] for s in scans if s['address']}, {d['target'] for d in detections}
    gaps = {'no_scan': not scans, 'no_capture': not investigation['captures'], 'different_systems': bool(scanned and attacked and not scanned & attacked and not investigation.get('same_system')),
            'hosts_not_shown': max(0, len(hosts) - MAX_HOSTS)}
    if not ranked:
        quiet = bool(investigation['captures'])
        return {'host': None, 'hosts': [], 'headline': 'No attacks were found in this traffic.' if quiet else 'Nothing to show yet.',
                'summary': 'Add a scan to see what could be attacked.' if quiet else 'Add a capture or scan a system to begin.',
                'risk': {'score': 0, 'level': 'low'}, 'doors': [], 'weaknesses': [], 'detections': [], 'scans': [_brief(s) for s in scans], 'paths': [], 'consequences': [], 'fixes': [], 'possible': [], 'gaps': gaps, 'plan': None}
    graph = graphs.get(focus) or graphs[ranked[0]['host']]
    paths = _paths(graph)
    score = _score(paths)
    fixes = _order(graph, _candidate_fixes(graph))
    headline, summary = _tell(graph, fixes, score)
    worst = defaultdict(float)
    for p in paths:
        worst[p['consequence']] = 1 - (1 - worst[p['consequence']]) * (1 - p['chance'])
    for door in graph['doors']:
        mine = [p for p in paths if p['door'] == door['id']]
        door['risk'] = round(_score(mine), 1)
        door['pressure'] = max([p['value'] for p in door['pressures']], default=REACHABLE)
        door['pressure_words'] = next(text for floor, text in PRESSURE_WORDS if door['pressure'] >= floor)
    relevant = [s for s in scans if not s['address'] or s['address'] == graph['host']]
    return {
        'host': graph['host'], 'hosts': ranked, 'headline': headline, 'summary': summary,
        'risk': {'score': round(score, 1), 'level': level(score)},
        'doors': [{k: v for k, v in d.items() if k not in ('weaknesses', 'pressures')} | {'weaknesses': [w['id'] for w in d['weaknesses']]} for d in graph['doors']],
        'hidden_doors': graph['hidden_doors'], 'weaknesses': [w for d in graph['doors'] for w in d['weaknesses']],
        'detections': graph['detections'], 'scans': [_brief(s) for s in scans],
        'paths': [{**p, 'chance': round(p['chance'], 4)} for p in paths],
        'consequences': [{'id': k, 'title': CONSEQUENCES[k], 'chance': round(v, 3)} for k, v in sorted(worst.items(), key=lambda kv: -kv[1])],
        'fixes': fixes, 'possible': [row for s in relevant for row in unversioned(s['services'])], 'gaps': gaps,
        'plan': simulate(graph, fixes, chosen) if chosen else None,
    }


def _brief(s: dict) -> dict:
    return {k: v for k, v in s.items() if k not in ('weaknesses',)} | {'weakness_count': len(s['weaknesses'])}


def simulate(graph: dict, fixes: list[dict], chosen: list[str]) -> dict:
    picked = [f for f in fixes if f['id'] in set(chosen)]
    paths = _paths(graph, picked)
    score = _score(paths)
    return {'chosen': [f['id'] for f in picked], 'score': round(score, 1), 'level': level(score), 'open_paths': [p['weakness'] for p in paths],
            'closed_doors': sorted({d for f in picked for d in f['closes']})}


def is_address(text: str) -> bool:
    try:
        ip_address(text)
        return True
    except ValueError:
        return False
