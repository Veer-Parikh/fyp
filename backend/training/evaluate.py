"""Score the detector on real captures it never trained on, and test its explanations."""

import json
import sys
import time
from collections import Counter
from pathlib import Path
from random import Random

import numpy as np

from parallax.ids.behaviour import NAMES
from parallax.ids.detector import DATA, Detector, judgeable

from .realdata import ATTACKER, BENIGN_SPLIT, REAL_ATTACKS, REAL_NORMAL, SAMPLES, benign_split, capture_windows
from .train import SEED, dataset

# Early misses that led to a design change. These captures are not blind tests, and the product says so.
DESIGN_NOTES = {
    'CIC-DDoS-2019-SynFlood': 'First called a port scan, because it sprays 8,450 ports. Repeated, scattered floods were added to the simulator.',
    'CIC-DDoS-2019-WebDDoS': 'Missed. At about one connection a second it looks like a person browsing. Known limit.',
    'Hydra guessing FTP passwords': 'First missed, because Hydra sends many passwords over one connection. A sign-in estimate was added.',
    'Nmap UDP scan, 60 ports': 'First called a UDP flood. Slow, mostly unanswered UDP scans were added to the simulator.',
    'Nmap SYN scan, 20,000 ports': 'Unclear in one version, because 20,000 ports in a second resembles a flood. Faster scans were added to the simulator.',
    'Ncrack guessing FTP passwords': 'Missed in the first blind round. It made 93 guesses a second over one connection and the simulator stopped at 40. The range was widened.',
    'Hydra, one guess a second': 'Missed in the first blind round. Without reading the contents, this looks like a mail program. Known limit.',
    'Medusa guessing FTP passwords': 'Unclear in the second blind round. Speed and connection reuse are now simulated independently for every sign-in and web attack.',
    'wrk, 20 visitors at full speed': 'Missed in the second blind round. It sent 11,000 requests a second over 20 connections, and no simulated flood reused connections.',
    'ApacheBench, 4,000 requests': 'Unclear in one version, because the simulator stopped at 900 requests a second. The range was widened.',
}
LAB = Path('/samples/lab')  # recordings of real tools inside the practice lab


def one_rule(w):
    """The rule this project used before: mostly SYN packets, judged one connection at a time."""
    per_flow = w.features['packets_per_connection']
    return w.features['unanswered'] > .8 and per_flow >= 5


def score(detector, rows):
    rows = [w for w in rows if judgeable(w)]
    return rows, detector.explain([w.features for w in rows])


def real_attacks(detector):
    cases = [(SAMPLES / name, label, name.removesuffix('.pcap'), 'CIC-DDoS-2019', 'design', lambda w: w.source == ATTACKER) for name, label in REAL_ATTACKS.items()]
    if (LAB / 'labels.json').exists():
        for item in json.loads((LAB / 'labels.json').read_text()):
            attacker = item['attacker']
            cases.append((LAB / item['file'], item['label'], item['name'], item['tool'], item['set'], lambda w, a=attacker: w.source == a))
    results, examples = [], {}
    for path, label, name, origin, group, hostile in cases:
        rows, verdicts = score(detector, [w for w in capture_windows(path) if hostile(w)])
        seen = Counter(v.label for v in verdicts)
        for w, v in zip(rows, verdicts):
            if v.label == label and v.confidence > examples.get(label, {'confidence': 0})['confidence']:
                examples[label] = {'name': name, 'confidence': v.confidence, 'features': {n: round(x, 4) for n, x in w.features.items()}}
        results.append({'name': name, 'origin': origin, 'set': group, 'truth': label, 'windows': len(rows), 'correct': seen[label], 'verdicts': dict(seen),
                        'flagged': sum(n for k, n in seen.items() if k not in ('normal', 'unclear')),
                        'detected': seen[label] > 0, 'old_rule': sum(map(one_rule, rows)), 'note': DESIGN_NOTES.get(name, '')})
    return results, examples


def real_normal(detector):
    results = []
    sources = [(name, None) for name in REAL_NORMAL]
    if (LAB / 'demo.pcap').exists():
        sources.append(('Practice lab visitors', ('10.77.0.20', '10.77.0.216')))
    for name, only in sources:
        rows = [w for w in capture_windows(LAB / 'demo.pcap') if w.source in only] if only else benign_split()[1] if 'Benign' in name else capture_windows(SAMPLES / name)
        rows, verdicts = score(detector, rows)
        seen = Counter(v.label for v in verdicts)
        wrong = [(w.source, w.target, v.label, round(v.confidence, 2)) for w, v in zip(rows, verdicts) if v.label not in ('normal', 'unclear')]
        results.append({'name': name.removesuffix('.pcap') + (f' (last {1 - BENIGN_SPLIT:.0%})' if 'Benign' in name else ''), 'windows': len(rows),
                        'false_alarms': len(wrong), 'unclear': seen['unclear'], 'old_rule': sum(map(one_rule, rows)), 'examples': wrong[:5]})
    return results


def simulated(detector):
    y, x, _ = dataset(SEED + 1, scale=.3)
    predicted = detector.model.predict(x).argmax(axis=1)
    truth = np.array([detector.labels.index(label) for label in y])
    size = len(detector.labels)
    matrix = np.zeros((size, size), int)
    np.add.at(matrix, (truth, predicted), 1)
    return {'labels': detector.labels, 'matrix': matrix.tolist(),
            'recall': {name: round(float(matrix[i, i] / matrix[i].sum()), 4) for i, name in enumerate(detector.labels)},
            'precision': {name: round(float(matrix[i, i] / max(1, matrix[:, i].sum())), 4) for i, name in enumerate(detector.labels)}}


def faithfulness(detector, per_class=40):
    """Do the named reasons matter? Reset the top 3 to normal and compare with resetting 3 at random."""
    y, x, _ = dataset(SEED + 2, scale=.12)
    r, top, chance = Random(1), [], []
    for label in detector.labels[1:]:
        rows = [dict(zip(NAMES, row)) for name, row in zip(y, x) if name == label][:per_class]
        for row, v in zip(rows, detector.explain(rows)):
            if v.leading != label:
                continue
            k = detector.labels.index(label)
            reasons = sorted(NAMES, key=lambda n: -v.contributions[n])[:3]
            for chosen, store in ((reasons, top), (r.sample(NAMES, 3), chance)):
                changed = {**row, **{n: detector.normal[n] for n in chosen}}
                store.append(v.confidence - float(detector.probabilities([changed])[0][k]))
    return {'cases': len(top), 'top3_drop': round(float(np.mean(top)), 3), 'random3_drop': round(float(np.mean(chance)), 3)}


def main():
    detector = Detector()
    (attacks, examples), normal = real_attacks(detector), real_normal(detector)
    rows = [w.features for w in capture_windows(SAMPLES / 'tcp.pcap')] * 20
    began = time.perf_counter()
    detector.explain(rows)
    speed = len(rows) / (time.perf_counter() - began)
    windows, alarms = sum(r['windows'] for r in normal), sum(r['false_alarms'] for r in normal)
    result = {'real_attacks': attacks, 'examples': examples, 'real_normal': normal,
              'false_alarm_rate': round(alarms / windows, 4), 'normal_windows': windows, 'false_alarms': alarms,
              'simulated': simulated(detector), 'faithfulness': faithfulness(detector), 'windows_per_second': round(speed)}
    card = json.loads((DATA / 'model_card.json').read_text(encoding='utf-8'))
    result['blind_rounds'] = json.loads((LAB / 'blind-rounds.json').read_text()) if (LAB / 'blind-rounds.json').exists() else []
    card['evaluation'] = result
    (DATA / 'model_card.json').write_text(json.dumps(card, indent=1), encoding='utf-8')
    for r in attacks:
        print(f"{r['set']:7}{r['name']:38} {r['truth']:18} {r['correct']}/{r['windows']} right  {r['verdicts']}  old rule {r['old_rule']}", file=sys.stderr)
    for r in normal:
        print(f"{r['name']:40} false alarms {r['false_alarms']}/{r['windows']} unclear {r['unclear']} old rule {r['old_rule']} {r['examples']}", file=sys.stderr)
    print('false alarm rate', result['false_alarm_rate'], 'simulated recall', result['simulated']['recall'], result['faithfulness'], f'{speed:.0f} windows/s', file=sys.stderr)


if __name__ == '__main__':
    main()
