"""What the assistant may say about one system."""

import re

from ..wording import about_security, listed

WORDS = re.compile(r"[a-z0-9']+")
OUTCOMES = {'data': ('steal', 'stolen', 'leak', 'data', 'read'), 'takeover': ('control', 'takeover', 'take over', 'hack', 'hacked', 'break in', 'get in'), 'outage': ('crash', 'offline', 'outage', 'down'),
            'account': ('sign in as', 'log in as', 'impersonate', 'account', 'accounts')}


def line(text, *cites):
    return {'text': text, 'cites': list(cites)}


def _door(d):
    return f'{d["label"]} on port {d["port"]}' if d['port'] else d['label']


def facts(system: dict, summary: dict) -> dict[str, str]:
    rows = {'R1': f'{summary["headline"]} {summary["summary"]} Score {summary["risk"]["score"]:.0f} of 100, {summary["risk"]["level"]}. The level is that of the most serious weak point left.'}
    rows |= {d['id']: f'{_door(d)}, {d["product"] or "unknown program"} {d["version"]}. {len(d["weaknesses"])} weak points.' for d in summary['doors'][:15]}
    rows |= {w['id']: f'{w["severity"]}: {w["title"]}' + (f' ({w["cve"]})' if w.get('cve') and w['cve'] not in w['title'] else '') + f', behind {w["door"]}. {w["evidence"]}' for w in summary['weaknesses'][:25]}
    return rows | {f'F{n}': f'Step {n}: {f["title"]}. {f["why"]} Score goes from {f["before"]:.0f} to {f["after"]:.0f}. {f["effort_words"]}. {" ".join(f["steps"])}' for n, f in enumerate(_steps(summary)[:8], 1)}


def _steps(summary):
    return [f for f in summary['fixes'] if not f['alternative']]


def _could(summary, outcome):
    found = next((c for c in summary['consequences'] if c['id'] == outcome), None)
    if not found:
        return [line('Nothing found so far leads there. That covers only what was checked.', 'R1')]
    weak = {w['id']: w for w in summary['weaknesses']}
    return [line('Possibly. These weak points could lead to it, the most serious first.')] + [line(f'- {weak[w]["title"]}. {weak[w]["evidence"]}', w) for w in found['weaknesses'][:4]] + [
        line('The scanner only looks for weak points. It cannot tell whether anyone has used them.')]


def answer(question: str, summary: dict) -> list[dict] | None:
    """An answer from the checks alone, or None when the question is about something else."""
    text, doors, weak = question.lower(), summary['doors'], {w['id']: w for w in summary['weaknesses']}
    words = set(WORDS.findall(text))
    has = lambda *options: any(o in text if ' ' in o else o in words for o in options)
    ref, port = re.search(r'\b([pwf]\d{1,3})\b', text), re.search(r'\bport (\d{1,5})\b', text)
    named = ref[1].upper() if ref else None
    general = about_security(text) or has('injection', 'xss')
    door = next((d for d in doors if d['id'] == named or (port and d['port'] == int(port[1])) or (not general and len(d['label']) > 2 and d['label'].lower() in words)), None)
    steps = _steps(summary)
    if named in weak:
        w = weak[named]
        return [line(f'**{w["title"]}**. {w["detail"]}', named), line(w['evidence'], named)]
    if named and named[0] == 'F' and int(named[1:]) <= len(steps):
        f = steps[int(named[1:]) - 1]
        return [line(f'**{f["title"]}**. {f["why"]}', named), line('\n'.join(f'{n}. {s}' for n, s in enumerate(f['steps'], 1)), named)]
    outcome = next((k for k, options in OUTCOMES.items() if has(*options)), None)
    if outcome and has('can', 'could', 'would', 'might', 'did') and not general:
        return _could(summary, outcome)
    if door:
        fix = next((f for f in steps if door['id'] in f['closes'] or set(door['weaknesses']) & set(f['removes'])), None)
        return [line(f'{_door(door)}' + (f' runs {door["product"]} {door["version"]}'.rstrip() if door['product'] else '') + f' and has {len(door["weaknesses"])} weak points.', door['id']),
                *(line(f'- {weak[w]["title"]}', w) for w in door['weaknesses'][:4]), *([line(f'Best fix: {fix["title"][0].lower()}{fix["title"][1:]}.', f'F{steps.index(fix) + 1}')] if fix else [])]
    if has('fix', 'first', 'priority', 'prioritise', 'prioritize', 'next', 'what should', 'recommend') and not general:
        return [line(f'{n}. {f["title"]}. The score goes from {f["before"]:.0f} to {f["after"]:.0f}. {f["effort_words"]} of work.', f'F{n}') for n, f in enumerate(steps[:3], 1)] or [line('Nothing found so far needs fixing.', 'R1')]
    if has('false', 'sure', 'trust', 'accurate', 'wrong', 'confident'):
        return [line('Known flaws are matched by the exact version a service reports. Some systems fix a flaw without changing the version, so confirm it before acting.', 'R1')]
    if has('risk', 'score', 'bad', 'serious', 'worst', 'danger', 'dangerous', 'safe', 'summary', 'overview', 'this system') and not general:
        worst = summary['consequences'][:3]
        return [line(f'{summary["headline"]} The score is {summary["risk"]["score"]:.0f} out of 100, which is {summary["risk"]["level"]}.', 'R1')] + (
            [line(f'The worst of it could mean: {listed([c["title"][0].lower() + c["title"][1:] for c in worst])}.', *(c['weaknesses'][0] for c in worst))] if worst else [])
    if has('open', 'exposed', 'ports', 'services', 'doors', 'running') and not general:
        real = [d for d in doors if d['port']]
        return [line('\n'.join(f'- {_door(d)}' + (f', {d["product"]} {d["version"]}'.rstrip() if d['product'] else '') + f': {len(d["weaknesses"])} weak points' for d in real[:10]), *(d['id'] for d in real[:10]))] if real else [line('No open doors were found.', 'R1')]
    return None


def suggestions(summary: dict) -> list[str]:
    if not summary['weaknesses']:
        return ['What is open?', 'How safe is this system?']
    cve = next((w['cve'] for w in summary['weaknesses'] if w.get('cve')), None)
    return ['What should I fix first?', *([f'What is {cve}?'] if cve else []), 'Could someone steal data?', 'What is open?']
