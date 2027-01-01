"""What the assistant may say about one recording."""

import re

from ..wording import about_security, duration
from .detector import detector
from .wording import ATTACKS, sure

WORDS = re.compile(r"[a-z0-9']+")
NAMED = {'port_scan': ('scan', 'scans', 'scanned', 'scanning', 'probe'), 'password_guessing': ('password', 'passwords', 'guess', 'guessed', 'guessing', 'brute'), 'syn_flood': ('syn',), 'udp_flood': ('udp',), 'web_flood': ('flood', 'floods', 'flooded', 'ddos', 'dos')}


def line(text, *cites):
    return {'text': text, 'cites': list(cites)}


def facts(recording: dict, incident: dict) -> dict[str, str]:
    """Short summaries. Never packets, and never a whole conversation."""
    a = recording['analysis']
    rows = {'R1': f'{incident["headline"]} {incident["summary"]} The recording holds {a["packets"]:,} packets between {a["hosts"]:,} machines over {duration(a["end"] - a["start"])}.'}
    for d in incident['detections'][:12]:
        rows[d['id']] = f'{d["title"]}. {d["headline"]} {d["outcome"]} Why it was flagged: {" ".join(d["explanation"]["reasons"])} Lasted {duration(d["end"] - d["start"])}. {sure(d["confidence"])}. What to do: {" ".join(d["response"])}'
    return rows


def _why(d):
    e = d['explanation']
    return [line(f'**{d["title"]}**, {sure(d["confidence"]).lower()}.', d['id']), line('\n'.join(f'- {r}' for r in e['reasons']), d['id']), line(e['flip_sentence'], d['id'])] + (
        [line(f'Some values are far outside what the detector was trained on: {", ".join(e["unfamiliar"]).lower()}. Treat the confidence with care.', d['id'])] if e['unfamiliar'] else [])


def _act(d):
    return [line(f'**{d["title"]}** from {d["source"] if d["source_count"] == 1 else str(d["source_count"]) + " machines"}: {d["outcome"]}', d['id']), line('\n'.join(f'{n}. {step}' for n, step in enumerate(d['response'], 1)), d['id'])]


def _who(found):
    by = {}
    for d in found:
        by.setdefault(d['source'] if d['source_count'] == 1 else f'{d["source_count"]:,} machines', []).append(d)
    return [line(f'{who}: {", ".join(x["title"].lower() for x in did)}.', *(x['id'] for x in did)) for who, did in list(by.items())[:6]] + [
        line('An address is not a person. It may be a hacked machine or a shared connection.')]


def _trust(found):
    last = detector().card['evaluation']['blind_rounds'][-1]['cases']
    return [*(line(f'{d["title"]}: {sure(d["confidence"]).lower()}.', d['id']) for d in found[:5]),
            line(f'In its last blind test the detector caught {sum(c["caught"] for c in last)} of {len(last)} attack tools it had never met. It can still miss very slow attacks. The Detector page lists every result.')]


def answer(question: str, incident: dict) -> list[dict] | None:
    """An answer from the recording alone, or None when the question is about something else."""
    text, found = question.lower(), incident['detections']
    words = set(WORDS.findall(text))
    has = lambda *options: any(o in text if ' ' in o else o in words for o in options)
    ref = re.search(r'\bd(\d{1,3})\b', text)
    label = next((k for k, options in NAMED.items() if words & set(options)), None)
    urgent = next((d for d in found if d['id'] == incident['first']), None)
    # An attack named by kind means the most urgent one of that kind.
    named = next((d for d in ([urgent, *found] if urgent else found) if (ref and d['id'] == f'D{ref[1]}') or (not ref and d['label'] == label)), None)
    first = named or urgent
    general = about_security(text)
    if has('what happened', 'summary', 'summarise', 'summarize', 'going on', 'overview', 'this recording', 'explain this'):
        return [line(incident['headline'], 'R1')] + [line(f'{d["headline"]} {d["outcome"]}', d['id']) for d in found[:6]]
    if has('why', 'how') and has('flagged', 'flag', 'detected', 'detect', 'know', 'decide', 'decided'):
        return _why(first) if first else [line('Nothing was flagged in this recording, so there is nothing to explain.', 'R1')]
    if has('false', 'sure', 'trust', 'accurate', 'wrong', 'confident', 'certain'):
        return _trust(found)
    if has('who', 'attacker', 'attackers', 'source', 'where from') and not general:
        return _who(found) if found else [line('No attacker was seen in this recording.', 'R1')]
    if has('work', 'worked', 'succeed', 'succeeded', 'successful', 'get in', 'got in', 'damage', 'steal', 'stolen', 'break in') and not general:
        return [line(f'{d["headline"]} {d["outcome"]}', d['id']) for d in ([named] if named else found[:4])] + [line('The recording shows packet headers, not contents, so check the logs of the service itself.')] if found else None
    if first and not general and has('do', 'stop', 'fix', 'first', 'respond', 'block', 'next', 'prevent', 'protect') and (named or not has('injection', 'xss')):
        return _act(first)
    if named and ref:
        return [line(f'{named["headline"]} {named["outcome"]}', named['id']), *_why(named)[1:2]]
    if named and general:
        return [line(ATTACKS[named['label']]['meaning']), line(f'It happened in this recording. {named["headline"]}', named['id'])]
    return None


def suggestions(incident: dict) -> list[str]:
    found = incident['detections']
    if not found:
        return ['What happened in this recording?', 'How sure is the detector?']
    d = next(d for d in found if d['id'] == incident['first'])
    name = d['title'] if d['title'].isupper() or d['title'][:2].isupper() else d['title'].lower()
    return ['What happened?', f'What should I do about the {name}?', f'Why was the {name} flagged?', 'Did any of it work?']
