"""Turn scored windows into detections a person can read and check."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from .behaviour import FEATURES, MOST_WINDOWS, NAMES, SECONDS, Window, windows
from .detector import CONFIDENT, Detector, judgeable
from .packets import CaptureError, CaptureReader, PacketTable
from .wording import ATTACKS, flip_sentence, headline, reason

GAP = 30.0
CROWD = 5
BINS = 120
MOST_DETECTIONS = 300    # each takes a few milliseconds to explain, and nobody reads more


@dataclass
class Scored:
    window: Window
    label: str      # a class, or 'unclear'
    leading: str    # the likeliest class, even when unclear
    confidence: float
    between: bool = False  # caught the end of one attack and the start of another


def score(rows: list[Window], detector: Detector) -> list[Scored]:
    """Judge every window. Explanations are worked out later, only for the window that represents a detection."""
    rows = [w for w in rows if judgeable(w)]
    result = []
    for w, p in zip(rows, detector.probabilities([w.features for w in rows])):
        k = int(p.argmax())
        label = detector.labels[k]
        result.append(Scored(w, label if p[k] >= CONFIDENT or label == 'normal' else 'unclear', label, float(p[k])))
    return result


def _merge(label: str, target: str, parts: list[Scored], detector: Detector, explained) -> dict:
    best = max(parts, key=lambda s: (round(s.confidence, 2), s.window.packets))
    if label in ('password_guessing', 'web_flood') and best.window.ports:
        # One attack on one door. A window mostly about another door belongs to a different attack.
        door = max(best.window.ports, key=best.window.ports.get)
        parts = [s for s in parts if s.window.ports and max(s.window.ports, key=s.window.ports.get) == door]
    ports, answered, closed = Counter(), set(), set()
    for s in parts:
        ports.update(s.window.ports)
        answered |= s.window.answered
        closed |= s.window.closed
    windows_ = [s.window for s in parts]
    packets = sum(w.packets for w in windows_)
    main, hits = ports.most_common(1)[0] if ports else (0, 0)
    d = {
        'label': label, 'title': ATTACKS[label]['title'], 'stage': ATTACKS[label]['stage'], 'technique': ATTACKS[label]['technique'],
        'meaning': ATTACKS[label]['meaning'], 'target': target, 'source': best.window.source, 'source_count': len({w.source for w in windows_}),
        'start': min(w.start for w in windows_), 'end': max(w.end for w in windows_), 'windows': len(parts),
        'packets': packets, 'bytes': sum(w.bytes for w in windows_), 'replies': sum(w.replies for w in windows_),
        'connections': sum(w.connections for w in windows_), 'requests': sum(w.requests for w in windows_),
        'ports_tried': len(ports), 'main_port': main if hits / max(1, sum(ports.values())) >= .2 else 0,
        'focused': len(ports) <= 20, 'top_ports': [p for p, _ in ports.most_common(12)],
        'answered': sorted(answered)[:200], 'closed': len(closed - answered),
        'confidence': round(best.confidence, 4),
    }
    d['headline'] = headline(d)
    # Live feeds ask again every second about windows that have not changed.
    key = best.window.source, best.window.target, best.window.start, best.window.end, best.window.packets, best.window.features['sources']
    if explained is None or key not in explained:
        made = explain(best.window, detector)
        if explained is None:
            return {**d, 'explanation': made}
        explained[key] = made
        while len(explained) > 400:
            explained.popitem(last=False)
    return {**d, 'explanation': explained[key]}


def explain(window: Window, detector: Detector) -> dict:
    f = window.features
    verdict = detector.explain([f])[0]
    factors = [{'feature': n, 'name': FEATURES[n][0], 'unit': FEATURES[n][1], 'value': round(f[n], 4), 'normal': round(detector.normal[n], 4),
                'push': round(verdict.contributions[n], 4)} for n in NAMES]
    factors.sort(key=lambda x: -abs(x['push']))
    # A value that is close to ordinary can still matter to the model in combination, but it is no use as a reason.
    telling = [x for x in factors if x['push'] > .05 and abs(x['value'] - x['normal']) > .15 * max(abs(x['value']), abs(x['normal']), .05)]
    reasons = [reason(x['feature'], x['value'], x['normal']) for x in telling][:3]
    flip = None if verdict.leading == 'normal' else detector.flip(f, verdict.leading)
    return {'reasons': reasons, 'factors': factors, 'base': round(verdict.base, 4), 'raw': round(verdict.raw, 4),
            'probabilities': {k: round(v, 4) for k, v in verdict.probabilities.items()}, 'leading': verdict.leading,
            'flip': flip, 'flip_sentence': flip_sentence(flip), 'features': {n: round(f[n], 4) for n in NAMES},
            'unfamiliar': [FEATURES[n][0] for n in verdict.unfamiliar], 'window': [window.start, window.end]}


def settle(scored: list[Scored]):
    """A window that catches two attacks is unclear alone, but not beside its neighbours."""
    certain = defaultdict(list)
    for s in scored:
        if s.label not in ('normal', 'unclear'):
            certain[s.window.source, s.window.target].append(s.window)
    for s in scored:
        w = s.window
        if s.label == 'unclear' and any(w.start - n.end <= SECONDS and n.start - w.end <= SECONDS for n in certain[w.source, w.target]):
            s.between, s.label = True, s.leading if s.leading != 'normal' else 'unclear'


def marks(scored: list[Scored], origin: float) -> dict[tuple, str]:
    """Which conversations were hostile, in which ten seconds."""
    return {(int((s.window.start - origin) // SECONDS), s.window.source, s.window.target): s.label for s in scored if s.label != 'normal'}


AT_ONE_DOOR = ('password_guessing', 'web_flood')


def doors(found: list[dict]) -> dict[tuple, tuple[str, float, float]]:
    """Attacks aimed at one door, and when. Ten seconds can hold two attacks, and the door tells their packets apart."""
    return {(d['source'], d['target'], d['main_port']): (d['label'], d['start'], d['end']) for d in found if d['main_port'] and d['source_count'] == 1 and d['label'] in AT_ONE_DOOR}


def attack_on(aimed: dict, when: float, a, b, sport: int, dport: int, otherwise: str) -> str:
    label, start, end = aimed.get((a, b, dport)) or aimed.get((b, a, sport)) or (otherwise, when, when)
    # A window that belongs to one door can hold the first moments of an attack on another.
    slack = SECONDS if otherwise in AT_ONE_DOOR else 1
    return label if start - slack <= when <= end + slack else otherwise


def runs(scored: list[Scored]) -> list[tuple[str, str, list[Scored]]]:
    """Join neighbouring windows that tell the same story."""
    settle(scored)
    groups: dict[tuple, dict[str, list[Scored]]] = defaultdict(lambda: defaultdict(list))
    for s in scored:
        # Its counts would mix two attacks, so a window in between colours the timeline but is not added up.
        if s.label != 'normal' and not s.between:
            groups[s.label, s.window.target][s.window.source].append(s)
    found = []
    for (label, target), by_source in groups.items():
        crowd = len(by_source) >= CROWD and label != 'unclear'
        for parts in [[s for rows in by_source.values() for s in rows]] if crowd else by_source.values():
            parts.sort(key=lambda s: s.window.start)
            run, until = [parts[0]], parts[0].window.end
            for s in parts[1:]:
                if s.window.start - until > GAP:
                    found.append((label, target, run))
                    run = []
                run.append(s)
                until = max(until, s.window.end)
            found.append((label, target, run))
    return found


def describe(joined: list[tuple], detector: Detector, explained=None, most: int = MOST_DETECTIONS) -> list[dict]:
    """Explain the detections. When there are too many to read, keep the named and largest ones."""
    if len(joined) > most:
        joined = sorted(joined, key=lambda j: (j[0] == 'unclear', -sum(s.window.packets for s in j[2])))[:most]
    return sorted((_merge(label, target, run, detector, explained) for label, target, run in joined), key=lambda d: d['start'])


def detect(scored: list[Scored], detector: Detector) -> list[dict]:
    return describe(runs(scored), detector)


def analyse_capture(data: bytes, detector: Detector, progress=lambda stage: None) -> tuple[dict, PacketTable]:
    progress('Reading packets')
    reader, table = CaptureReader(data), PacketTable()
    for p in reader:
        table.add(p)
    if not len(table):
        raise CaptureError('This capture has no internet traffic in it (no IPv4 or IPv6 packets).')
    return analyse_table(table, detector, progress, {'total': reader.total, 'skipped': reader.skipped, 'truncated': reader.truncated, 'limited': reader.limited}), table


def analyse_table(table: PacketTable, detector: Detector, progress=lambda stage: None, reading: dict | None = None) -> dict:
    progress('Describing behaviour')
    rows = windows(table)
    progress('Looking for attacks')
    scored = score(rows, detector)
    joined = runs(scored)
    found = describe(joined, detector)
    progress('Writing it up')
    start, end = min(table.columns['time']), max(table.columns['time'])
    origin = table.columns['time'][0]
    hostile = {(s.window.source, s.window.target): s.label for s in scored if s.label != 'normal'}
    return {
        'packets': len(table), 'start': start, 'end': end, 'hosts': len(table.hosts), 'windows': len(rows),
        'reading': (reading or {'total': len(table), 'skipped': 0, 'truncated': False, 'limited': False}) | {'crowded': len(rows) >= MOST_WINDOWS, 'unlisted': len(joined) - len(found)},
        'detections': found, 'timeline': _timeline(table, marks(scored, origin), doors(found), origin, start, end),
        'conversations': _conversations(rows, hostile), 'open_ports': _open_ports(rows, {d['target'] for d in found}),
    }


def _timeline(table: PacketTable, hostile: dict, aimed: dict, origin: float, start: float, end: float) -> dict:
    span = max(end - start, .001)
    numbers = {h: n for n, h in enumerate(table.hosts)}
    marked = {}
    for (slot, a, b), label in hostile.items():
        a, b = numbers[a], numbers[b]
        marked[slot, a, b] = marked[slot, b, a] = label
    aimed = {(numbers[a], numbers[b], port): found for (a, b, port), found in aimed.items() if a in numbers and b in numbers}
    ordinary, attack = [0] * BINS, defaultdict(lambda: [0] * BINS)
    c = table.columns
    for when, a, b, sport, dport in zip(c['time'], c['src'], c['dst'], c['sport'], c['dport']):
        place = min(BINS - 1, int((when - start) / span * BINS))
        label = marked.get((int((when - origin) // SECONDS), a, b))
        if label:
            attack[attack_on(aimed, when, a, b, sport, dport, label)][place] += 1
        else:
            ordinary[place] += 1
    return {'start': start, 'end': end, 'ordinary': ordinary, 'attacks': dict(attack)}


def _conversations(rows: list[Window], hostile: dict, limit: int = 150) -> list[dict]:
    merged: dict[tuple, dict] = {}
    for w in rows:
        c = merged.setdefault((w.source, w.target), {'source': w.source, 'target': w.target, 'packets': 0, 'replies': 0, 'bytes': 0, 'start': w.start, 'end': w.end, 'ports': set(), 'protocols': Counter()})
        c['packets'] += w.packets
        c['replies'] += w.replies
        c['bytes'] += w.bytes + w.bytes_back
        c['end'] = max(c['end'], w.end)
        c['ports'] |= set(list(w.ports)[:50])
        c['protocols'].update(w.protocols)
    result = [{**c, 'ports': sorted(c['ports'])[:8], 'port_count': len(c['ports']), 'protocols': [k for k, _ in c['protocols'].most_common()], 'verdict': hostile.get(key, 'normal')}
              for key, c in merged.items()]
    result.sort(key=lambda c: (c['verdict'] == 'normal', -c['packets']))
    return result[:limit]


def _open_ports(rows: list[Window], attacked: set[str]) -> dict[str, list[int]]:
    """Ports seen accepting connections, per machine. Attacked machines come first if there are thousands."""
    found = defaultdict(set)
    for w in rows:
        found[w.target] |= w.answered
    hosts = sorted((h for h, ports in found.items() if ports), key=lambda h: (h not in attacked, -len(found[h])))[:2000]
    return {host: sorted(found[host])[:200] for host in hosts}
