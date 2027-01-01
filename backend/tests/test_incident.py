import pytest

from parallax.ids import answers, incident, report
from parallax.ids.detector import detector


@pytest.fixture(scope='module')
def told(demo):
    return incident.build(demo['recording']['analysis'])


def test_the_demo_is_told_from_traffic_alone(told):
    assert [d['label'] for d in told['detections']] == ['port_scan', 'password_guessing', 'web_flood']
    assert [s['detections'] for s in told['stages']] == [['D1'], ['D2'], ['D3']] and told['first'] == 'D2'
    assert all(d['outcome'] and d['response'] for d in told['detections'])
    assert not {'risk', 'doors', 'weaknesses', 'fixes'} & set(told)


def test_it_says_where_each_attack_landed(told):
    assert [(d['place']['port'], d['place']['name']) for d in told['detections']] == [(None, '2,500 ports'), (21, 'FTP'), (80, 'Web')]


def test_the_traffic_table_names_every_attack_between_two_machines(demo):
    talk = {c['source']: c['attacks'] for c in incident.conversations(demo['recording']['analysis'])}
    assert talk['10.77.0.66'] == ['port_scan', 'password_guessing', 'web_flood'] and talk['10.77.0.20'] == []


def test_suggested_questions_name_the_attack_and_get_an_answer(told):
    asked = answers.suggestions(told)
    assert 'What should I do about the password guessing?' in asked and not any(d['id'] in q for d in told['detections'] for q in asked)
    assert all(answers.answer(q, told) for q in asked)
    assert answers.answer(asked[1], told)[0]['cites'] == ['D2']


def test_an_attack_named_by_kind_means_the_most_urgent_one(told):
    d2 = told['detections'][1]
    twice = {**told, 'detections': [{**d2, 'id': 'D1'}, {**d2, 'id': 'D2'}], 'first': 'D2'}
    assert answers.answer('What should I do about the password guessing?', twice)[0]['cites'] == ['D2']


def test_a_quiet_recording_says_so_without_a_promise(demo):
    quiet = incident.build({**demo['recording']['analysis'], 'detections': []})
    assert quiet['headline'] == 'No attack was found in this recording.' and 'not a guarantee' in quiet['summary'] and quiet['first'] is None
    assert answers.suggestions(quiet) and answers.answer('who attacked us', quiet)[0]['text'].startswith('No attacker')


@pytest.mark.parametrize('port', [0, 53])
def test_a_flood_without_a_known_service(demo, port):
    a = demo['recording']['analysis']
    flood = {**a['detections'][0], 'label': 'syn_flood', 'title': 'SYN flood', 'main_port': port, 'answered': [], 'replies': 0, 'top_ports': []}
    one = incident.build({**a, 'detections': [flood]})
    assert one['headline'] == '10.77.0.66 flooded 10.77.0.10 with connection requests.'
    assert 'port 0' not in str([one['summary'], [(d['outcome'], d['response']) for d in one['detections']]]).lower()


@pytest.mark.parametrize('question,cited', [('What happened?', 'D1'), ('Why was D1 flagged?', 'D1'), ('who attacked us', 'D2'), ('What should I do about D3?', 'D3'), ('Did the password guessing work?', 'D2')])
def test_answers_cite_this_recording(demo, told, question, cited):
    cites = [c for line in answers.answer(question, told) for c in line['cites']]
    assert cited in cites and set(cites) <= set(answers.facts(demo['recording'], told))


def test_a_question_about_attacks_in_general_is_not_taken_for_this_one(told):
    said = answers.answer('How do port scans work?', told)
    assert said[0]['cites'] == [] and said[1]['cites'] == ['D1'] and len(said) == 2
    assert answers.answer('How do UDP floods work?', told) is None
    assert answers.answer('Did it work?', told)[0]['cites'] == ['D1'] and answers.answer('How do I stop this?', told)[0]['cites'] == ['D2']


def test_other_questions_are_left_to_the_library(told):
    assert all(answers.answer(q, told) is None for q in ('What is the capital of France?', 'What is SQL injection?', 'How do I prevent XSS?'))


def test_report_renders(demo, told):
    assert len(report.render(demo['recording'], told, detector().card)) > 5000
    quiet = {**demo['recording'], 'analysis': {**demo['recording']['analysis'], 'detections': [], 'conversations': []}}
    assert report.render(quiet, incident.build(quiet['analysis']), detector().card).startswith(b'%PDF')
