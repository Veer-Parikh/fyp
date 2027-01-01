"""Tell what happened in one recording: who did what, in which order, and what to do first. Uses traffic only."""

from collections import defaultdict

from ..wording import duration, listed
from .wording import STAGES, outcome, place, response, what_it_did

# A sign-in that worked is the worst thing to overlook, so guessing comes before a flood that has already ended.
URGENCY = ('password_guessing', 'web_flood', 'syn_flood', 'udp_flood', 'port_scan', 'unclear')
CLEAN = 'Very slow attacks can look like a person, so this is not a guarantee.'


def build(analysis: dict) -> dict:
    found = [{**d, 'id': f'D{n}', 'offset': d['start'] - analysis['start'], 'outcome': outcome(d), 'response': response(d), 'place': place(d)}
             for n, d in enumerate(sorted(analysis['detections'], key=lambda d: d['start']), 1)]
    known = [d for d in found if d['label'] != 'unclear']
    headline, summary = _tell(found, known)
    return {
        'headline': headline, 'summary': summary, 'detections': found, 'targets': list(dict.fromkeys(d['target'] for d in found)),
        'stages': [{'id': key, 'title': title, 'detections': [d['id'] for d in known if d['stage'] == key]} for key, title in STAGES],
        'first': min(found, key=lambda d: URGENCY.index(d['label']))['id'] if found else None,
    }


def conversations(analysis: dict) -> list[dict]:
    """Who talked to whom, with every attack found between the two. The detector's last verdict stands in where a crowd attacked together."""
    between = defaultdict(list)
    for d in sorted(analysis['detections'], key=lambda d: d['start']):
        if d['label'] not in between[d['source'], d['target']]:
            between[d['source'], d['target']].append(d['label'])
    return [{**c, 'attacks': [] if c['verdict'] == 'normal' else between.get((c['source'], c['target'])) or [c['verdict']]} for c in analysis['conversations']]


def _tell(found: list[dict], known: list[dict]) -> tuple[str, str]:
    if not found:
        return 'No attack was found in this recording.', CLEAN
    targets = list(dict.fromkeys(d['target'] for d in found))
    place = targets[0] if len(targets) == 1 else f'{len(targets)} systems'
    if not known:
        return f'Something unusual happened on {place}.', 'The detector was not sure enough to name it. Have a person look.'
    did = defaultdict(list)
    for d in known:
        who = d['source'] if d['source_count'] == 1 else f'A crowd of {d["source_count"]:,} machines'
        if (what := what_it_did(d)) not in did[who]:
            did[who].append(what)
    who, what = next(iter(did.items()))
    others = len(did) - 1
    headline = f'{who} {listed(what)}' + (f', and {others} other{"s" if others > 1 else ""} joined in.' if others else '.')
    n, unclear = len(known), len(found) - len(known)
    took = duration(max(d['end'] for d in known) - min(d['start'] for d in known))
    return headline, (f'{n} attack{"s" if n > 1 else ""} on {place} in {took}.' + (f' {unclear} more {"were" if unclear > 1 else "was"} too unclear to name.' if unclear else ''))
