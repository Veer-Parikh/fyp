"""Local hybrid retrieval and extractive answers over versioned defensive sources."""

import hashlib
import json
import re
from collections import Counter
from math import log


def words(text):
    return ' '.join(re.findall(r'[a-z0-9]+', text.casefold()))


def load_knowledge(path):
    cards = json.loads(path.read_text(encoding='utf-8'))
    index = {}
    for card in cards:
        if card['id'] in index or not card['answer'].strip() or not card['terms']:
            raise RuntimeError('Invalid or duplicate knowledge card.')
        content = json.dumps(card, sort_keys=True, ensure_ascii=False).encode()
        digest = hashlib.sha256(content).hexdigest()
        chunks = tuple(
            {'id': f"{card['id']}:{card['revision']}:{digest[:12]}:{number}", 'text': sentence}
            for number, sentence in enumerate(re.split(r'(?<=[.!?])\s+', card['answer'].strip()), start=1)
        )
        index[card['id']] = {
            **card, 'sha256': digest, 'chunks': chunks,
            'aliases': tuple(tuple(words(term).split()) for term in card['terms']),
            'search_counts': Counter(words(' '.join([card['title'], *card['terms'], card['answer']])).split()),
        }
    if not index:
        raise RuntimeError('The knowledge manifest is empty.')
    return index


def keyword_baseline(index, question):
    normalized = words(question)
    query = f' {normalized} '
    tokens = set(normalized.split())

    def relevance(card):
        score = 0
        for term in card['terms']:
            text = words(term)
            pieces = set(text.split())
            if f' {text} ' in query:
                score += 2 * len(pieces)
            elif len(pieces) >= 2 and pieces <= tokens:
                score += len(pieces)
        return score

    ranked = sorted(((relevance(card), card['id']) for card in index.values()), reverse=True)
    if not ranked or not ranked[0][0] or len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
        return None
    return index[ranked[0][1]]


def trigrams(token):
    padded = f' {token} '
    return frozenset(padded[n:n + 3] for n in range(len(padded) - 2))


def token_match(term, tokens):
    if term in tokens:
        return 1
    if len(term) < 6:
        return 0
    expected = trigrams(term)
    for token in tokens:
        if len(token) < 6 or abs(len(token) - len(term)) > 2 or term[0] != token[0]:
            continue
        actual = trigrams(token)
        if 2 * len(expected & actual) / (len(expected) + len(actual)) >= 0.58:
            return 0.55
    return 0


def ranked_match(index, text):
    phrase = f' {words(text)} '
    tokens = set(phrase.split()[:160])
    if not tokens:
        return None
    frequency = Counter(word for card in index.values() for word in card['search_counts'] if word in tokens)
    average = sum(sum(card['search_counts'].values()) for card in index.values()) / len(index)
    candidates = []
    for card in index.values():
        cues = []
        for alias in card['aliases']:
            if f" {' '.join(alias)} " in phrase:
                cues.append(2 * len(alias))
                continue
            matches = [token_match(term, tokens) for term in alias]
            if all(matches):
                cues.append(sum(matches))
        if not cues:
            continue
        counts = card['search_counts']
        normalization = 1.2 * (0.25 + 0.75 * sum(counts.values()) / average)
        lexical = sum(
            log(1 + (len(index) - frequency[token] + 0.5) / (frequency[token] + 0.5))
            * (counts[token] * 2.2) / (counts[token] + normalization)
            for token in sorted(tokens & counts.keys())
        )
        cue_score = max(cues)
        score = cue_score + min(sum(cues) - cue_score, 4) / 3 + lexical * 0.15
        candidates.append((score, cue_score, card['id']))
    candidates.sort(reverse=True)
    if not candidates:
        return None
    if len(candidates) > 1 and candidates[0][0] - candidates[1][0] < 0.42:
        return None
    return index[candidates[0][2]]


def retrieve_evidence(index, question):
    pieces = re.split(r'(?i)\band\b|[;?]', question, maxsplit=6)
    clauses = [part for part in pieces if len(words(part).split()) >= 4]
    selected = {}
    if len(clauses) >= 2:
        for clause in clauses:
            if card := ranked_match(index, clause):
                selected.setdefault(card['id'], card)
    if len(selected) < 2:
        card = ranked_match(index, question)
        return [card] if card else []
    return list(selected.values())[:3]


def retrieve(index, question):
    return next(iter(retrieve_evidence(index, question)), None)


def answer_sections(evidence, question):
    tokens = set(words(question).split())
    sections = []
    for card in evidence:
        ranked = sorted(
            enumerate(card['chunks']),
            key=lambda item: (-len(tokens & set(words(item[1]['text']).split())), item[0]),
        )
        selected = sorted(ranked[:3] if len(evidence) == 1 else ranked[:2])
        sections.append({
            'citation_id': card['id'],
            'text': ' '.join(chunk['text'] for _, chunk in selected),
            'chunk_ids': [chunk['id'] for _, chunk in selected],
        })
    return sections
