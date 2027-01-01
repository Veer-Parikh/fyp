"""Turns a sentence into numbers so that sentences with the same meaning land close together.

This is the BGE-small English model (BAAI, MIT licence) run with NumPy alone, on this computer.
`training/encoder.py` makes the files it reads, and checks them against the original.
"""

import threading
import unicodedata
from pathlib import Path

import numpy as np

FILES = Path(__file__).parents[2] / 'data' / 'encoder'
QUESTION = 'Represent this sentence for searching relevant passages: '    # the model was trained with this before questions
HEADS, LAYERS, LONGEST = 12, 12, 128


def _split(text: str) -> list[str]:
    """Lower-case words without accents, with each punctuation mark on its own."""
    words, word = [], ''
    for c in unicodedata.normalize('NFD', text.lower()):
        kind = unicodedata.category(c)
        if kind == 'Mn' or (kind.startswith('C') and not c.isspace()):
            continue
        alone = kind.startswith('P') or (c.isascii() and not c.isalnum() and not c.isspace()) or '\u4e00' <= c <= '\u9fff'
        if c.isspace() or alone:
            words += [word] if word else []
            words += [c] if alone else []
            word = ''
        else:
            word += c
    return words + ([word] if word else [])


def _gelu(x):
    # Abramowitz and Stegun 7.1.26: exact to 1.5e-7, far below what rounding the weights costs.
    z = np.abs(x) / np.float32(2 ** .5)
    t = 1 / (1 + np.float32(.3275911) * z)
    tail = t * (.254829592 + t * (-.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * np.exp(-z * z)
    return np.where(x >= 0, x * (1 - tail / 2), x * tail / 2).astype(np.float32)


def _norm(x, scale, shift):
    x = x - x.mean(-1, keepdims=True)
    return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-12) * scale + shift


class Encoder:
    def __init__(self, folder: Path = FILES):
        self.vocab = {w: n for n, w in enumerate((folder / 'vocab.txt').read_text(encoding='utf-8').splitlines())}
        with np.load(folder / 'weights.npz') as f:    # whole numbers from -127 to 127, with one scale for each row
            self.w = {k: f[k] if k.endswith(':scale') else f[k].astype(np.float32) * f[k + ':scale'] if k + ':scale' in f else f[k].astype(np.float32) for k in f.files}

    def tokens(self, text: str) -> list[int]:
        out, vocab = [], self.vocab
        for word in _split(text):
            pieces, start = [], 0
            while start < len(word) <= 100:
                end = len(word)
                while end > start and ('##' if start else '') + word[start:end] not in vocab:
                    end -= 1
                if end == start:
                    pieces = []
                    break
                pieces.append(vocab[('##' if start else '') + word[start:end]])
                start = end
            out += pieces or [vocab['[UNK]']]
            if len(out) >= LONGEST:
                break
        return [vocab['[CLS]'], *out[:LONGEST - 2], vocab['[SEP]']]

    def _run(self, ids: np.ndarray) -> np.ndarray:
        """`ids` holds sentences of one length, so nothing needs to be masked."""
        w, (n, length) = self.w, ids.shape
        x = _norm(w['words'][ids] + w['places'][:length] + w['kind'], w['norm.w'], w['norm.b'])
        for i in range(LAYERS):
            part = lambda name, v: v @ w[f'{i}.{name}.w'].T + w[f'{i}.{name}.b']
            q, k, v = (part(name, x).reshape(n, length, HEADS, -1).transpose(0, 2, 1, 3) for name in 'qkv')
            look = q @ k.transpose(0, 1, 3, 2) / np.float32(q.shape[-1] ** .5)
            look = np.exp(look - look.max(-1, keepdims=True))
            seen = (look / look.sum(-1, keepdims=True) @ v).transpose(0, 2, 1, 3).reshape(n, length, -1)
            x = _norm(x + part('join', seen), w[f'{i}.norm1.w'], w[f'{i}.norm1.b'])
            x = _norm(x + part('down', _gelu(part('up', x))), w[f'{i}.norm2.w'], w[f'{i}.norm2.b'])
        first = x[:, 0]
        return first / np.linalg.norm(first, axis=1, keepdims=True)

    def encode(self, texts: list[str], batch: int = 64) -> np.ndarray:
        ids = [self.tokens(t) for t in texts]
        out, groups = np.zeros((len(texts), self.w['kind'].shape[-1]), np.float32), {}
        for n, row in enumerate(ids):
            groups.setdefault(len(row), []).append(n)
        for rows in groups.values():
            for s in range(0, len(rows), batch):
                out[rows[s:s + batch]] = self._run(np.array([ids[n] for n in rows[s:s + batch]]))
        return out

    def question(self, text: str) -> np.ndarray:
        return self.encode([QUESTION + text])[0]


_ready, _lock = None, threading.Lock()


def encoder() -> Encoder:
    global _ready
    with _lock:
        if _ready is None:
            _ready = Encoder()
    return _ready
