"""Train on simulated attacks and ordinary traffic. Real attacks are kept for evaluate.py."""

import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from random import Random

import lightgbm
import numpy as np

from parallax.ids.behaviour import FEATURES, NAMES, windows
from parallax.ids.detector import judgeable

from .realdata import benign_split
from .simulate import LABELS, scene

OUT = Path(__file__).parents[1] / 'data'
SCENES = {'normal': 2600, 'port_scan': 520, 'password_guessing': 420, 'syn_flood': 420, 'udp_flood': 300, 'web_flood': 300}
SEED = 20270101
PER_SCENE = 12


def build(job):
    label, seed = job
    r = Random(seed)
    packets, target, attackers = scene(r, label)
    rows = []
    for w in windows(packets, origin=0.0):
        if not judgeable(w):
            continue
        # Ordinary machines talking to a flooded target are still ordinary.
        attacked = attackers is not None and w.target == target and w.source in attackers
        rows.append((label if attacked else 'normal', [w.features[n] for n in NAMES]))
    r.shuffle(rows)
    rows = rows[:PER_SCENE]
    # A spoofed flood yields thousands of rows and a single-source flood yields one. Count each scene once.
    return [(name, values, 1 / len(rows)) for name, values in rows]


def dataset(seed, scale=1.0):
    jobs = [(label, seed * 1_000_003 + n * 7 + k) for k, (label, count) in enumerate(SCENES.items()) for n in range(int(count * scale))]
    with Pool(6) as pool:
        rows = [row for part in pool.imap_unordered(build, jobs, chunksize=8) for row in part]
    rows.sort(key=lambda row: (row[0], row[1]))
    return [r[0] for r in rows], np.array([r[1] for r in rows]), np.array([r[2] for r in rows])


def main():
    began = time.time()
    y, x, share = dataset(SEED)
    real, _ = benign_split()
    real = [[w.features[n] for n in NAMES] for w in real if judgeable(w)]
    x, y = np.vstack([x, real]), y + ['normal'] * len(real)
    share = np.append(share, np.full(len(real), .5))
    codes = np.array([LABELS.index(label) for label in y])
    counts = np.bincount(codes, minlength=len(LABELS))
    weights = share / np.bincount(codes, share)[codes] * len(codes) / len(LABELS)
    params = dict(objective='multiclass', num_class=len(LABELS), learning_rate=.08, num_leaves=12, min_data_in_leaf=25,
                  feature_fraction=.6, bagging_fraction=.8, bagging_freq=1, lambda_l2=5.0, verbosity=-1, seed=7, deterministic=True,
                  force_row_wise=True, num_threads=6)
    model = lightgbm.train(params, lightgbm.Dataset(x, codes, weight=weights, feature_name=list(NAMES)), num_boost_round=140)
    OUT.mkdir(exist_ok=True)
    model.save_model(str(OUT / 'model.txt'))
    ordinary = x[codes == 0]
    card = {
        'version': 'behaviour-1', 'labels': list(LABELS), 'features': list(FEATURES),
        'training_windows': {label: int(c) for label, c in zip(LABELS, counts)}, 'real_normal_windows_in_training': len(real),
        'normal': {n: float(np.median(ordinary[:, i])) for i, n in enumerate(NAMES)},
        'normal_high': {n: float(np.percentile(ordinary[:, i], 95)) for i, n in enumerate(NAMES)},
        'limits': {n: float(x[:, i].max()) for i, n in enumerate(NAMES)},
    }
    (OUT / 'model_card.json').write_text(json.dumps(card, indent=1), encoding='utf-8')
    print(f'{len(codes)} windows {dict(zip(LABELS, counts.tolist()))} in {time.time() - began:.0f}s', file=sys.stderr)


if __name__ == '__main__':
    main()
