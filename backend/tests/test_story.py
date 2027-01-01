from itertools import combinations

import pytest

from parallax import ask, report, story
from parallax.detector import detector


def investigation(demo, **change):
    return {'captures': demo['captures'], 'scans': demo['scans'], 'same_system': False, **change}


def test_demo_joins_both_angles(demo):
    s = story.build(investigation(demo))
    assert s['host'] == '10.77.0.10'
    assert {d['port'] for d in s['doors']} == {21, 22, 80, 6379}
    web = next(d for d in s['doors'] if d['port'] == 80)
    assert web['pressure'] == pytest.approx(.8) and {'D1', 'D3'} <= set(web['activity'])
    cves = [w['cve'] for w in s['weaknesses'] if w.get('cve')]
    assert 'CVE-2021-42013' in cves and len(cves) == len(set(cves))
    assert any(w['source'] == 'Both angles' for w in s['weaknesses'])
    assert s['risk']['level'] == 'critical'


def test_scan_only_and_capture_only(demo):
    red = story.build(investigation(demo, captures=[]))
    assert red['gaps']['no_capture'] and red['doors'] and not red['detections'] and 'nobody has been seen' in red['headline']
    cyan = story.build(investigation(demo, scans=[]))
    assert cyan['gaps']['no_scan'] and cyan['detections'] and cyan['doors']
    assert red['risk']['score'] < story.build(investigation(demo))['risk']['score']
    empty = story.build(investigation(demo, captures=[], scans=[]))
    assert empty['host'] is None and empty['risk']['score'] == 0


def test_risk_never_rises_when_a_fix_is_added(demo):
    inv = investigation(demo)
    fixes = [f['id'] for f in story.build(inv)['fixes']]
    full = story.build(inv)
    score = lambda chosen: story.build(inv, None, list(chosen))['plan']['score'] if chosen else full['risk']['score']
    assert len(fixes) >= 5
    known = {(): score(())}
    for size in (1, 2):
        for chosen in combinations(fixes, size):
            known[chosen] = score(chosen)
            assert all(known[chosen] <= known[less] + 1e-6 for less in combinations(chosen, size - 1))


def test_fixes_are_ordered_and_chain(demo):
    steps = [f for f in story.build(investigation(demo))['fixes'] if not f['alternative']]
    assert all(a['after'] == b['before'] for a, b in zip(steps, steps[1:]))
    assert steps[-1]['after'] < 25


def test_different_systems_are_reported_then_joined(demo):
    scans = [{**s, 'address': '192.168.1.5'} for s in demo['scans']]
    apart = story.build(investigation(demo, scans=scans))
    assert apart['gaps']['different_systems'] and len(apart['hosts']) == 2
    joined = story.build(investigation(demo, scans=scans, same_system=True))
    assert not joined['gaps']['different_systems']
    assert next(d for d in joined['doors'] if d['port'] == 80)['pressure'] == pytest.approx(.8)


def test_quiet_capture(demo):
    quiet = {**demo['captures'][0], 'analysis': {**demo['captures'][0]['analysis'], 'detections': []}}
    s = story.build(investigation(demo, captures=[quiet], scans=[]))
    assert s['headline'].startswith('No attacks')


@pytest.mark.parametrize('question,expected', [
    ('What happened?', 'D1'), ('Why was D1 flagged?', 'D1'), ('who attacked us', 'D2'), ('what is open', 'P1'),
    ('What is CVE-2021-42013?', 'CVE-2021-42013'), ('tell me about port 21', 'P')])
def test_answers_cite_real_evidence(demo, question, expected):
    s = story.build(investigation(demo))
    a = ask.answer(question, s)
    cites = [c for line in a['lines'] for c in line['cites']]
    real = {x['id'] for k in ('detections', 'doors', 'weaknesses') for x in s[k]} | {x['id'] for x in a['sources']}
    assert any(c.startswith(expected) for c in cites) and set(cites) <= real


def test_answers_use_this_investigation(demo):
    s = story.build(investigation(demo))
    said = lambda q: ' '.join(line['text'] for line in ask.answer(q, s)['lines'])
    assert 'Possibly' in said('Can they steal data?') and 'blind test' in said('How sure are you?')
    assert 'Here: ' in said('How do I stop password guessing?')
    assert 'Nothing found so far' in ' '.join(line['text'] for line in ask.answer('Can they steal data?', story.build(investigation(demo, scans=[])))['lines'])


def test_unrelated_question_is_refused(demo):
    a = ask.answer('What is the capital of France?', story.build(investigation(demo)))
    assert not a['answered'] and "can't answer" in a['lines'][0]['text']


def test_gemini_answers_are_checked(demo, monkeypatch):
    import json

    import httpx
    s = story.build(investigation(demo))

    def reply(lines):
        return lambda *a, **k: httpx.Response(200, json={'candidates': [{'content': {'parts': [{'text': json.dumps(lines)}]}}]}, request=httpx.Request('POST', 'http://x'))
    monkeypatch.setenv('GEMINI_API_KEY', 'test')
    monkeypatch.setattr(httpx, 'post', reply([{'text': 'Invented.', 'cites': ['D99']}]))
    bad = ask.answer('What happened?', s, gemini=True)
    assert bad['by'] == 'Parallax' and 'discarded' in bad['note']
    monkeypatch.setattr(httpx, 'post', reply([{'text': 'A scan came first.', 'cites': ['D1']}]))
    assert ask.answer('What happened?', s, gemini=True)['by'].startswith('Gemini')

    def down(*a, **k):
        raise httpx.ConnectError('no network')
    monkeypatch.setattr(httpx, 'post', down)
    assert 'did not answer' in ask.answer('What happened?', s, gemini=True)['note']


def test_report_renders(demo):
    inv = investigation(demo, title='Practice <b>lab</b> & more')
    pdf = report.render(inv, story.build(inv), detector().card)
    assert pdf.startswith(b'%PDF') and len(pdf) > 5000
    empty = investigation(demo, captures=[], scans=[], title='Empty')
    assert report.render(empty, story.build(empty), detector().card).startswith(b'%PDF')


@pytest.mark.parametrize('port,label', [(0, 'Whole system'), (53, 'DNS')])
def test_a_flood_counts_even_when_no_door_is_known(demo, port, label):
    analysis = demo['captures'][0]['analysis']
    flood = {**analysis['detections'][0], 'label': 'syn_flood', 'title': 'SYN flood', 'main_port': port, 'answered': [], 'replies': 0, 'top_ports': []}
    s = story.build(investigation(demo, scans=[], captures=[{**demo['captures'][0], 'analysis': {**analysis, 'detections': [flood], 'open_ports': {}}}]))
    assert s['risk']['score'] > 40 and s['headline'] == '10.77.0.66 flooded 10.77.0.10 with connection requests.'
    assert [(d['label'], len(d['weaknesses'])) for d in s['doors']] == [(label, 1)]
    assert any(f['title'] == 'Filter floods before they reach 10.77.0.10' for f in s['fixes'])
    assert not any('port 0' in str(x) or 'port -1' in str(x) for x in (s['fixes'], s['summary'], ask.answer('what is open', s), ask.answer('tell me about P1', s)))
