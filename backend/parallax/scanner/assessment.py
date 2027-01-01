"""What one system exposes, how serious it is, and what to fix first. Uses scans only.

The most serious weak point left decides the level. The others push the number up within that level,
and those behind the same door count for a quarter, so one badly outdated program does not drown out
everything else. The score ranks work. It does not predict an attack.
"""

from ..wording import listed
from .ports import unversioned

SEVERITY = {'critical': (80, 100), 'high': (55, 80), 'medium': (30, 55), 'low': (8, 30), 'info': (2, 8)}    # where a level starts and ends
ORDER = list(SEVERITY)
MORE, OTHERS = .3, .25    # how far one more equal weak point moves the number, and the share of it behind a door already counted
LEVELS = ((80, 'critical'), (55, 'high'), (30, 'medium'), (0, 'low'))
CONSEQUENCES = {
    'takeover': 'Someone else controls the system',
    'data': 'Private data is read',
    'account': 'Someone signs in as a real user',
    'outage': 'The service stops for everyone',
    'visitors': 'Visitors are tricked or tracked',
}
EFFORT = {1: 'Minutes', 2: 'About an hour', 3: 'A day or more'}
DATABASES = {'redis', 'mongodb', 'mysql', 'postgresql', 'ms-sql-s'}
MAX_DOORS = 40
CODE = 0              # a door number that is not a port: findings in source code
QUICK = (10_000, {11211, 27017})    # what a quick port scan covers


def level(score: float) -> str:
    return next(name for floor, name in LEVELS if score >= floor)


def _consequence(w: dict) -> str:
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


def current(scans: list[dict]) -> list[dict]:
    """A newer finished check replaces what an older one said about the same ports or the same site."""
    everything, quick, seen, kept = False, False, set(), []
    for s in reversed(scans):
        services, weak = s['services'], s['weaknesses']
        if s['kind'] == 'ports':
            def old(port):
                return everything or (quick and port is not None and (port <= QUICK[0] or port in QUICK[1]))
            full = s.get('mode') == 'full' or '65,535' in s['covered']
            replaced = everything or (quick and not full)
            services, weak = [v for v in services if not old(v['port'])], [w for w in weak if not old(w['port'])]
            if not s.get('incomplete'):
                everything, quick = everything or full, True
        else:
            key = s['kind'], s.get('site') or (s['name'], s.get('file'))
            replaced = key in seen
            if replaced:
                services, weak = [], []
            elif not s.get('incomplete'):
                seen.add(key)
        kept.append({**s, 'services': services, 'weaknesses': weak, 'replaced': replaced})
    return kept[::-1]


def _doors(scans: list[dict]) -> list[dict]:
    doors, known = {}, set()

    def door(port):
        return doors.setdefault(port, {'port': port, 'service': '', 'label': 'Source code' if port == CODE else '', 'product': '', 'version': '', 'weaknesses': []})
    for s in scans:
        for v in s['services']:
            door(v['port']).update({k: x for k, x in {'service': v['name'], 'label': v['label'], 'product': v['product'], 'version': v['version']}.items() if x})
        for w in s['weaknesses']:
            d = door(w['port'] or CODE)
            # Two scanners often report the same flaw under slightly different names.
            flaw = d['port'], w.get('cve') or w['title']
            if flaw not in known:
                known.add(flaw)
                d['weaknesses'].append({**w, 'scan': s['id']})
    for d in doors.values():
        d['label'] = d['label'] or {80: 'Web', 443: 'Secure web', 8080: 'Web', 8443: 'Secure web'}.get(d['port'], f'Port {d["port"]}')
        d['weaknesses'].sort(key=lambda w: ORDER.index(w['severity']))
    return list(doors.values())


def _graph(scans: list[dict]) -> dict:
    doors = sorted(_doors(scans), key=lambda d: (-_score([d]), d['port']))
    hidden, doors = doors[MAX_DOORS:], doors[:MAX_DOORS]
    n = 0
    for p, door in enumerate(doors, 1):
        door['id'] = f'P{p}'
        for w in door['weaknesses']:
            n += 1
            w.update(id=f'W{n}', door=door['id'], consequence=_consequence(w))
    return {'doors': doors, 'hidden_doors': len(hidden)}


def _left(doors: list[dict], fixes: list[dict] = ()) -> list[list[dict]]:
    """Weak points that remain behind each door once these fixes are in."""
    closed, gone = {d for f in fixes for d in f['closes']}, {w for f in fixes for w in f['removes']}
    return [[w for w in d['weaknesses'] if w.get('id') not in gone or not gone] for d in doors if not closed or d['id'] not in closed]


def _score(doors: list[dict], fixes: list[dict] = ()) -> float:
    left = [weak for weak in _left(doors, fixes) if weak]
    if not left:
        return 0.0
    start = lambda w: SEVERITY[w['severity']][0]
    worst = max((w for weak in left for w in weak), key=start)
    low, high = SEVERITY[worst['severity']]
    calm, counted = 1.0, False
    for weak in left:
        for n, w in enumerate(weak):
            if w is worst and not counted:
                counted = True
                continue
            calm *= 1 - MORE * start(w) / low * (1 if n == 0 else OTHERS)
    return low + (high - low) * (1 - calm)


def _candidate_fixes(doors: list[dict]) -> list[dict]:
    fixes, headers = [], []

    def add(key, kind, effort, title, why, steps, closes=(), removes=()):
        fixes.append({'id': key, 'kind': kind, 'effort': effort, 'effort_words': EFFORT[effort], 'title': title, 'why': why, 'steps': steps, 'closes': list(closes), 'removes': list(removes)})
    for door in doors:
        port, name, weak = door['port'], door['label'], door['weaknesses']
        ids = lambda test: [w['id'] for w in weak if test(w)]
        web = 'http' in door['service'] or name in ('Web', 'Secure web')
        if weak and port > 0 and not web:
            database = door['service'] in DATABASES
            add(f'close-{port}', 'close', 1, f'Stop other machines reaching {name} (port {port})',
                f'{name} {"is a database and only its own application needs it" if database else "does not need to be reachable by everyone"}. Closing it removes every weak point behind it.',
                [f'List which machines really need port {port}.', f'In the firewall, allow those and block port {port} for everyone else.',
                 *([f'Set {name} to listen only on 127.0.0.1 if its application runs on the same machine.'] if database else []), 'Run the port scan again and check the door is gone.'], closes=[door['id']])
        flaws = [w for w in weak if w['kind'] == 'cve']
        if flaws:
            product = door['product'] or name
            add(f'update-{port}', 'update', 2, f'Update {product} on port {port}',
                f'Version {door["version"] or "in use"} has {len(flaws)} known flaw{"s" if len(flaws) > 1 else ""}, the worst being {flaws[0]["cve"]}.',
                [f'Check whether your system vendor already fixed {flaws[0]["cve"]} in the installed package.', f'Install the newest supported version of {product}.', 'Restart the service and run the check again.'], removes=[w['id'] for w in flaws])
        if ids(lambda w: w.get('fix') == 'tls'):
            add(f'https-{port}', 'encrypt', 2, f'Serve {name} over https', 'People type passwords into a page that anyone on the network can read.',
                ['Get a certificate, for example from your internal authority or a free public one.', 'Redirect every http page to https.', 'Mark cookies as Secure.'], removes=ids(lambda w: w.get('fix') == 'tls'))
        headers += ids(lambda w: w['kind'] == 'web' and w.get('fix') != 'tls')
        if ids(lambda w: w['kind'] == 'code'):
            add('code', 'code', 3, 'Fix the findings in the source code', 'An imported report lists problems in the code itself.', ['Start with the high findings.', 'Add a test that fails before each fix.', 'Run the code scanner again.'], removes=ids(lambda w: w['kind'] == 'code'))
    if headers:
        add('headers', 'headers', 1, 'Add the missing protective settings to the website', f'{len(headers)} gap{"s" if len(headers) > 1 else ""} can be closed in one change to the web server.',
            ['Send Content-Security-Policy, X-Frame-Options and X-Content-Type-Options with every page.', 'Mark cookies HttpOnly and SameSite.', 'Stop sending the server name and version.'], removes=headers)
    return fixes


def _order(doors: list[dict], fixes: list[dict]) -> list[dict]:
    """The most serious weak points first. Between equals, the fix that lowers the score most for the effort."""
    chosen, left, now = [], list(fixes), _score(doors)

    def worth(f):
        before, after = _left(doors, chosen), _left(doors, [*chosen, f])
        still = {w['id'] for weak in after for w in weak}
        gone = [ORDER.index(w['severity']) for weak in before for w in weak if w['id'] not in still]
        return -min(gone, default=len(ORDER)), (now - _score(doors, [*chosen, f])) / f['effort'], -f['effort'], f['id']
    while left:
        best = max(left, key=worth)
        helps = worth(best)[0] > -len(ORDER)
        after = _score(doors, [*chosen, best])
        # A fix that changes nothing once the earlier ones are in is another way to do it, not a step.
        chosen.append({**best, 'before': round(now, 1), 'after': round(after, 1), 'alternative': not helps})
        left.remove(best)
        now = after
    return sorted(chosen, key=lambda f: f['alternative'])


def _tell(system: dict, scans: list[dict], graph: dict, fixes: list[dict]) -> tuple[str, str]:
    name = system['target'] or 'This system'
    doors = [d for d in graph['doors'] if d['port'] > 0]
    weak = [w for d in graph['doors'] for w in d['weaknesses']]
    serious = sum(w['severity'] in ('critical', 'high') for w in weak)
    if not scans:
        return f'{name} has not been checked yet.', 'Start a check, or bring in a report from another tool.'
    if weak:
        headline = f'{name} has {len(weak)} weak point{"s" if len(weak) > 1 else ""}' + (f', and {serious} {"is" if serious == 1 else "are"} serious.' if serious else ', none of them serious.')
    elif doors:
        headline = f'Nothing weak was found on {name}.'
    else:
        headline = f'Nothing is open on {name}.' if any(s['kind'] == 'ports' for s in scans) else f'Nothing weak was found on {name}.'
    parts = [f'{len(doors)} door{"s are" if len(doors) > 1 else " is"} open: {listed([d["label"] for d in doors[:5]] + ([f"{len(doors) - 5} more"] if len(doors) > 5 else []))}.'] if doors else []
    first = next((f for f in fixes if not f['alternative']), None)
    if first:
        parts.append(f'Start here: {first["title"][0].lower()}{first["title"][1:]}.')
    elif not weak:
        parts.append('That covers only what was checked, so it is not a promise that the system is safe.')
    return headline, ' '.join(parts)


def build(system: dict, chosen: list[str] = ()) -> dict:
    scans = current([{**s, 'id': f'S{n}'} for n, s in enumerate(system['scans'], 1)])
    graph = _graph(scans)
    doors = graph['doors']
    score, fixes = _score(doors), _order(doors, _candidate_fixes(doors))
    headline, summary = _tell(system, scans, graph, fixes)
    outcomes = {}
    for w in sorted((w for d in doors for w in d['weaknesses']), key=lambda w: ORDER.index(w['severity'])):
        outcomes.setdefault(w['consequence'], {'id': w['consequence'], 'title': CONSEQUENCES[w['consequence']], 'severity': w['severity'], 'weaknesses': []})['weaknesses'].append(w['id'])
    return {
        'headline': headline, 'summary': summary, 'risk': {'score': round(score, 1), 'level': level(score)},
        'doors': [{**d, 'risk': round(_score([d]), 1), 'weaknesses': [w['id'] for w in d['weaknesses']]} for d in doors], 'hidden_doors': graph['hidden_doors'],
        'weaknesses': [w for d in doors for w in d['weaknesses']],
        'consequences': list(outcomes.values()),
        'fixes': fixes, 'scans': [{k: v for k, v in s.items() if k != 'weaknesses'} | {'weakness_count': len(system['scans'][n]['weaknesses'])} for n, s in enumerate(scans)],
        'possible': [row for s in scans for row in unversioned(s['services'])], 'changes': _changes(system['scans'], graph), 'plan': simulate(doors, fixes, chosen),
    }


def _changes(scans: list[dict], now: dict) -> dict | None:
    """What a repeated check found gone or new, compared with the state just before it."""
    if len(scans) < 2 or not any(s['kind'] == scans[-1]['kind'] and s['kind'] != 'import' for s in scans[:-1]):
        return None
    names = lambda doors: {(d['port'], w.get('cve') or w['title']) for d in doors for w in d['weaknesses']}
    before, after = names(_doors(current([{**s, 'id': ''} for s in scans[:-1]]))), names(now['doors'])
    return {'gone': len(before - after), 'new': len(after - before)}


def simulate(doors: list[dict], fixes: list[dict], chosen: list[str]) -> dict:
    picked = [f for f in fixes if f['id'] in set(chosen)]
    score, closed, gone = _score(doors, picked), {d for f in picked for d in f['closes']}, {w for f in picked for w in f['removes']}
    return {'chosen': [f['id'] for f in picked], 'score': round(score, 1), 'level': level(score), 'closed_doors': sorted(closed),
            'left': [w['id'] for d in doors if d['id'] not in closed for w in d['weaknesses'] if w['id'] not in gone]}
