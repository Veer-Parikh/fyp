"""Prepare the files the chatbot's search reads.

    python -m training.encoder weights <folder with BGE-small's model.safetensors and vocab.txt>
    python -m training.encoder passages

`weights` shrinks the published model to whole numbers (133 MB becomes about 30 MB).
`passages` gives every question and answer its numbers, which takes a few minutes. Run it after changing
owasp.json.gz, or `passages guide` after changing guide.json.
The model is BAAI/bge-small-en-v1.5 at revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a, MIT licence.
"""

import gzip
import json
import shutil
import sys
from pathlib import Path

import numpy as np

from parallax.chat.encoder import FILES, LAYERS, Encoder

NAMES = {'attention.self.query': 'q', 'attention.self.key': 'k', 'attention.self.value': 'v', 'attention.output.dense': 'join',
         'attention.output.LayerNorm': 'norm1', 'intermediate.dense': 'up', 'output.dense': 'down', 'output.LayerNorm': 'norm2'}


def read(path: Path) -> dict[str, np.ndarray]:
    raw = path.read_bytes()
    size = int.from_bytes(raw[:8], 'little')
    return {k: np.frombuffer(raw, np.float32, offset=8 + size + v['data_offsets'][0], count=int(np.prod(v['shape']))).reshape(v['shape'])
            for k, v in json.loads(raw[8:8 + size]).items() if v.get('dtype') == 'F32'}


def shrink(source: Path):
    model, out = read(source / 'model.safetensors'), {}

    def keep(name, value):
        if value.ndim == 1:
            out[name] = value
            return
        scale = np.abs(value).max(1, keepdims=True) / 127
        out[name], out[name + ':scale'] = np.round(value / np.maximum(scale, 1e-12)).astype(np.int8), scale.astype(np.float32)
    keep('words', model['embeddings.word_embeddings.weight'])
    keep('places', model['embeddings.position_embeddings.weight'])
    out['kind'] = model['embeddings.token_type_embeddings.weight'][0]
    out['norm.w'], out['norm.b'] = model['embeddings.LayerNorm.weight'], model['embeddings.LayerNorm.bias']
    for i in range(LAYERS):
        for theirs, ours in NAMES.items():
            keep(f'{i}.{ours}.w', model[f'encoder.layer.{i}.{theirs}.weight'])
            out[f'{i}.{ours}.b'] = model[f'encoder.layer.{i}.{theirs}.bias']
    FILES.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(FILES / 'weights.npz', **out)
    shutil.copyfile(source / 'vocab.txt', FILES / 'vocab.txt')


def passages(name: str):
    if name == 'owasp':
        with gzip.open(FILES.parent / 'owasp.json.gz', 'rt', encoding='utf-8') as f:
            pairs = json.load(f)['pairs']
    else:
        pairs = json.loads((FILES.parent / 'guide.json').read_text(encoding='utf-8'))
    found = Encoder().encode([f'{q} {a}' for _, q, a in pairs])
    np.save(FILES / f'{name}.npy', np.round(found * 127 / np.abs(found).max()).astype(np.int8))
    print(len(pairs), 'passages')


if __name__ == '__main__':
    if sys.argv[1] == 'weights':
        shrink(Path(sys.argv[2]))
    else:
        for name in sys.argv[2:] or ('owasp', 'guide'):
            passages(name)
