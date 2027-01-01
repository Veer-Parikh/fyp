"""Score behaviour windows and explain every score."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from .behaviour import NAMES, Window

DATA = Path(__file__).parents[1] / 'data'
CONFIDENT = 0.6
ENOUGH_PACKETS = 8
MANY_SOURCES = 20


def judgeable(w: Window) -> bool:
    """A handful of packets says nothing, unless many machines each sent a handful."""
    return w.packets + w.replies >= ENOUGH_PACKETS or w.features['sources'] >= MANY_SOURCES


@dataclass
class Verdict:
    label: str                       # a class, or 'unclear'
    confidence: float
    probabilities: dict[str, float]
    leading: str                     # the top class even when unclear
    contributions: dict[str, float]  # log-odds pushed toward `leading`, per feature
    base: float
    raw: float
    unfamiliar: list[str]


class Detector:
    def __init__(self, folder: Path = DATA):
        import lightgbm
        self.card = json.loads((folder / 'model_card.json').read_text(encoding='utf-8'))
        if tuple(self.card['features']) != NAMES:
            raise RuntimeError('The model was trained on different features. Run training again.')
        self.model = lightgbm.Booster(model_file=str(folder / 'model.txt'))
        self.labels = self.card['labels']
        self.normal = self.card['normal']      # typical values for ordinary traffic
        self.limits = self.card['limits']      # widest values seen in training

    def _matrix(self, rows: list[dict]) -> np.ndarray:
        return np.array([[row[n] for n in NAMES] for row in rows], dtype=float).reshape(-1, len(NAMES))

    def probabilities(self, rows: list[dict]) -> np.ndarray:
        return self.model.predict(self._matrix(rows), num_threads=1) if rows else np.zeros((0, len(self.labels)))

    def explain(self, rows: list[dict]) -> list[Verdict]:
        if not rows:
            return []
        scores = self.probabilities(rows)
        # Exact tree SHAP: one value per feature plus the base, for each class.
        parts = self.model.predict(self._matrix(rows), pred_contrib=True, num_threads=1)
        parts = np.asarray(parts).reshape(len(rows), len(self.labels), len(NAMES) + 1)
        verdicts = []
        for row, p, part in zip(rows, scores, parts):
            k = int(p.argmax())
            unfamiliar = [n for n in NAMES if row[n] > self.limits[n] * 3 + 1]
            clear = p[k] >= CONFIDENT or self.labels[k] == 'normal'
            verdicts.append(Verdict(
                self.labels[k] if clear else 'unclear', float(p[k]),
                {name: float(x) for name, x in zip(self.labels, p)}, self.labels[k],
                {n: float(x) for n, x in zip(NAMES, part[k][:-1])}, float(part[k][-1]), float(part[k].sum()), unfamiliar))
        return verdicts

    def flip(self, row: dict, label: str) -> dict | None:
        """The smallest single change that would have made this look normal.

        Walks each influential feature toward its normal value and keeps the one
        needing the least movement. Returns None when no single change is enough.
        """
        normal = self.labels.index('normal')
        best = None
        for name in NAMES:
            start, goal = row[name], self.normal[name]
            if abs(start - goal) < 1e-9:
                continue
            steps = np.linspace(0, 1, 41)[1:]
            trial = [{**row, name: start + (goal - start) * s} for s in steps]
            hits = np.flatnonzero(self.probabilities(trial).argmax(axis=1) == normal)
            if len(hits) and (best is None or steps[hits[0]] < best['moved']):
                best = {'feature': name, 'from': start, 'to': trial[hits[0]][name], 'moved': float(steps[hits[0]])}
        return best


@lru_cache(maxsize=1)
def detector() -> Detector:
    return Detector()
