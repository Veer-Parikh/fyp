"""Evaluate declared IDS labels or reference retrieval without network access."""

import argparse
import hashlib
import json
from pathlib import Path

from .ids_pipeline import analyze_capture
from .knowledge import keyword_baseline, load_knowledge, retrieve, retrieve_evidence


def retrieval_report(corpus, cases):
    index = load_knowledge(corpus)
    if not cases:
        raise ValueError('At least one evaluation case is required.')
    matches = sum((retrieve(index, row['question']) or {}).get('id') == row['expected'] for row in cases)
    unsupported = [row for row in cases if row['expected'] is None]
    return {
        'cases': len(cases), 'correct': matches, 'accuracy': matches / len(cases),
        'unsupported': len(unsupported),
        'false_coverage': sum(retrieve(index, row['question']) is not None for row in unsupported),
    }


def ids_report(manifest):
    records = json.loads(manifest.read_text(encoding='utf-8'))
    if not records:
        raise ValueError('At least one independently labeled capture is required.')
    report = {'tp': 0, 'fp': 0, 'tn': 0, 'fn': 0, 'unsupported': 0}
    digests = set()
    for row in records:
        source = manifest.parent / row['file']
        if type(row['review']) is not bool or source.stat().st_size > 8 * 1024 * 1024:
            raise ValueError('Capture label or size is invalid.')
        data = source.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest in digests or row['sha256'] != digest:
            raise ValueError('Capture digest mismatch or duplicate evaluation sample.')
        digests.add(digest)
        result = analyze_capture(data)
        if not result['packets_analyzed']:
            report['unsupported'] += 1
            continue
        predicted = result['flagged_flows'] > 0
        report[('t' if predicted == row['review'] else 'f') + ('p' if predicted else 'n')] += 1
    for metric, numerator, denominator in (
        ('precision', report['tp'], report['tp'] + report['fp']),
        ('recall', report['tp'], report['tp'] + report['fn']),
        ('false_positive_rate', report['fp'], report['fp'] + report['tn']),
    ):
        report[metric] = numerator / denominator if denominator else None
    return report


def ranking_comparison(corpus, cases):
    if not cases:
        raise ValueError('At least one evaluation case is required.')
    index = load_knowledge(corpus)
    comparison = {}
    for name in ('keyword_baseline', 'ranked_retrieval'):
        exact = found = returned = required = false_coverage = 0
        for row in cases:
            if name == 'keyword_baseline':
                card = keyword_baseline(index, row['question'])
                ids = [card['id']] if card else []
            else:
                ids = [card['id'] for card in retrieve_evidence(index, row['question'])]
            expected = set(row['expected'])
            found += len(expected & set(ids))
            required += len(expected)
            returned += len(ids)
            exact += set(ids) == expected
            false_coverage += not expected and bool(ids)
        comparison[name] = {
            'cases': len(cases), 'exact': exact, 'false_coverage': false_coverage,
            'citation_recall': found / required if required else None,
            'citation_precision': found / returned if returned else None,
        }
    return comparison


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['knowledge', 'ranking', 'ids'])
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--corpus', type=Path, default=Path(__file__).parent.parent / 'data/knowledge.json')
    args = parser.parse_args()
    if args.mode == 'knowledge':
        result = retrieval_report(args.corpus, json.loads(args.manifest.read_text(encoding='utf-8')))
    elif args.mode == 'ranking':
        result = ranking_comparison(args.corpus, json.loads(args.manifest.read_text(encoding='utf-8')))
    else:
        result = ids_report(args.manifest)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
