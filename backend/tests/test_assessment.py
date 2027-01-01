from itertools import combinations

import pytest

from parallax.scanner import answers, report
from parallax.scanner.assessment import build, current, level


def scan(added=0, kind='ports', mode='quick', services=(), weaknesses=(), **extra):
    return {'kind': kind, 'name': kind, 'mode': mode, 'services': list(services), 'weaknesses': list(weaknesses), 'covered': 'x', 'incomplete': False, 'added': added, **extra}


def service(port, name='http'):
    return {'port': port, 'protocol': 'tcp', 'name': name, 'product': 'Thing', 'version': '1.0', 'cpe': '', 'label': f'Port {port}'}


def flaw(port, severity='high', title='Flaw', **extra):
    return {'kind': 'cve', 'title': title, 'severity': severity, 'port': port, 'detail': '', 'evidence': '', 'source': 'test', 'cve': title, **extra}


def system(*scans):
    return {'id': 's', 'title': 's', 'target': '10.0.0.5', 'address': '10.0.0.5', 'scans': list(scans), 'problem': None}


def test_the_demo_is_described_from_scans_alone(demo):
    s = build(demo['system'])
    assert {d['port'] for d in s['doors']} == {21, 22, 80, 6379} and s['risk']['level'] == 'critical'
    cves = [w['cve'] for w in s['weaknesses'] if w.get('cve')]
    assert 'CVE-2021-42013' in cves and len(cves) == len(set(cves))
    assert s['headline'].startswith('10.77.0.10 has ')
    assert not {'detections', 'pressure', 'activity'} & (set(s) | set(s['doors'][0]))


def test_the_worst_weak_point_decides_the_level():
    for severity, expected in (('critical', 'critical'), ('high', 'high'), ('medium', 'medium'), ('low', 'low')):
        one = build(system(scan(services=[service(80)], weaknesses=[flaw(80, severity)])))['risk']
        many = build(system(scan(services=[service(80)], weaknesses=[flaw(80, severity, f'F{n}') for n in range(60)])))['risk']
        assert one['level'] == many['level'] == expected and one['score'] < many['score'] <= 100
    assert level(0) == 'low' and build(system())['risk']['score'] == 0


def test_the_score_never_rises_when_a_fix_is_added(demo):
    full = build(demo['system'])
    score = lambda chosen: build(demo['system'], list(chosen))['plan']['score'] if chosen else full['risk']['score']
    fixes, known = [f['id'] for f in full['fixes']], {(): full['risk']['score']}
    assert len(fixes) >= 5
    for size in (1, 2):
        for chosen in combinations(fixes, size):
            known[chosen] = score(chosen)
            assert all(known[chosen] <= known[less] + 1e-6 for less in combinations(chosen, size - 1))


def test_fixes_start_with_the_most_serious_and_chain(demo):
    s = build(demo['system'])
    steps = [f for f in s['fixes'] if not f['alternative']]
    assert all(a['after'] == b['before'] for a, b in zip(steps, steps[1:])) and steps[-1]['after'] == 0
    worst = {w['id'] for w in s['weaknesses'] if w['severity'] == 'critical'}
    assert worst & set(steps[0]['removes'])
    assert s['plan']['score'] == s['risk']['score'] and len(s['plan']['left']) == len(s['weaknesses'])


def test_a_newer_check_replaces_what_it_covers():
    old = scan(1, services=[service(80), service(50000)], weaknesses=[flaw(80), flaw(50000, title='High port')])
    fixed = scan(2, services=[service(80)])
    left = build(system(old, fixed))
    assert [w['title'] for w in left['weaknesses']] == ['High port'], 'a quick check says nothing about port 50000'
    assert left['changes'] == {'gone': 1, 'new': 0}
    assert build(system(old, {**fixed, 'mode': 'full'}))['weaknesses'] == []
    assert len(build(system(old, {**fixed, 'incomplete': True}))['weaknesses']) == 2, 'a check that stopped early proves nothing'
    site = lambda when, weak: scan(when, 'web', site='http://10.0.0.5', weaknesses=weak)
    assert build(system(old, site(2, [flaw(80, title='Header')]), site(3, [])))['risk'] == build(system(old))['risk']
    assert [s['replaced'] for s in current([{**s, 'id': str(n)} for n, s in enumerate((old, fixed, {**fixed, 'mode': 'full'}))])] == [True, True, False]


def test_empty_and_clean_systems_say_what_is_known():
    assert 'not been checked' in build(system())['headline']
    clean = build(system(scan(services=[service(22, 'ssh')])))
    assert clean['headline'] == 'Nothing weak was found on 10.0.0.5.' and 'not a promise' in clean['summary']
    assert build(system(scan()))['headline'] == 'Nothing is open on 10.0.0.5.'


@pytest.mark.parametrize('question,cited', [('What is open?', 'P1'), ('tell me about port 21', 'P'), ('What should I fix first?', 'F1'), ('Could someone steal data?', 'W'), ('tell me about W2', 'W2'), ('how bad is it, what is the risk', 'R1')])
def test_answers_cite_this_system(demo, question, cited):
    s = build(demo['system'])
    facts, said = answers.facts(demo['system'], s), answers.answer(question, s)
    cites = [c for line in said for c in line['cites']]
    assert any(c.startswith(cited) for c in cites) and set(cites) <= set(facts)


def test_other_questions_are_left_to_the_library(demo):
    s = build(demo['system'])
    assert all(answers.answer(q, s) is None for q in ('What is the capital of France?', 'What is SQL injection?', 'How does XSS work?', 'How do attackers find open ports?'))


def test_report_renders(demo):
    assert len(report.render(demo['system'], build(demo['system']))) > 5000
    assert report.render(system(), build(system())).startswith(b'%PDF')
