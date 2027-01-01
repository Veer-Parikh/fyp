import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from parallax import api, service
from parallax.ids.packets import SYN
from parallax.ids.routes import live
from parallax.scanner import routes

DEMO = Path(__file__).parents[1] / 'data' / 'demo'


@pytest.fixture(scope='module')
def client():
    with TestClient(api.app) as c:
        yield c


def wait(client, job):
    for _ in range(300):
        state = client.get(f'/api/jobs/{job}').json()
        if state['status'] in ('done', 'failed'):
            return state
        time.sleep(.05)
    raise AssertionError('job did not finish')


def upload(client, data, name='x.pcap'):
    job = client.post('/api/recordings', files={'file': (name, data)}).json()
    return wait(client, job['id']), job['subject']


def test_each_tool_gets_its_own_demo_once(client):
    recordings, systems = (lambda: client.get('/api/recordings').json()), (lambda: client.get('/api/systems').json())
    assert [r['title'] for r in recordings()] == ['Practice lab attack'] and [s['title'] for s in systems()] == ['Practice lab decoy']
    api.seed()
    assert len(recordings()) == 1 and len(systems()) == 1


def test_a_recording_from_upload_to_report(client):
    state, key = upload(client, (DEMO / 'capture.pcap').read_bytes(), '../../a<b>.pcap')
    assert state['status'] == 'done'
    item = client.get(f'/api/recordings/{key}').json()
    assert item['name'] == 'a_b_.pcap' and len(item['incident']['detections']) == 3 and 'assessment' not in item
    assert client.get(f'/api/recordings/{key}/report.pdf').content.startswith(b'%PDF')
    client.patch(f'/api/recordings/{key}', json={'title': 'Renamed'})
    assert client.get(f'/api/recordings/{key}').json()['title'] == 'Renamed'
    assert len(client.get('/api/systems').json()) == 1, 'a recording adds nothing to the scanner'
    assert client.delete(f'/api/recordings/{key}').status_code == 200 and client.get(f'/api/recordings/{key}').status_code == 404


@pytest.mark.parametrize('data,words', [(b'\xd4\xc3\xb2\xa1' + b'\0' * 20, 'no internet traffic'), (b'not a capture at all', '')])
def test_bad_recordings_say_why_and_leave_nothing(client, data, words):
    state, key = upload(client, data)
    assert state['status'] == 'failed' and words in state['error'] and 'Parallax itself' not in state['error']
    assert client.get(f'/api/recordings/{key}').status_code == 404
    assert client.post('/api/recordings', files={'file': ('x.pcap', b'')}).status_code == 422


def test_a_check_needs_confirmation_and_a_private_target(client):
    post = lambda **body: client.post('/api/systems', json=body)
    assert post(target='10.0.0.1').status_code == 422
    assert 'public' in post(target='8.8.8.8', confirmed=True).json()['detail']
    assert post(target='--script=x', confirmed=True).status_code == 422 and post(target='', confirmed=True).status_code == 422
    assert post(target='10.0.0.1', confirmed=True, checks=['zap']).status_code == 409
    assert post(target='10.0.0.1', confirmed=True, checks=['rm']).status_code == 422
    assert len(client.get('/api/systems').json()) == 1


def found(*ports):
    return {'services': [{'port': p, 'protocol': 'tcp', 'name': n, 'product': '', 'version': '', 'cpe': '', 'label': n} for p, n in ports], 'covered': 'test ports', 'incomplete': False}


def test_checking_a_system_twice_keeps_one_entry(client, monkeypatch):
    seen = []
    monkeypatch.setattr(routes.ports, 'scan', lambda target, mode: found((80, 'http'), (22, 'ssh')))
    monkeypatch.setattr(routes.web, 'check', lambda target, port, secure: seen.append((port, secure)) or {'weaknesses': [], 'pages': [1], 'site': 'http://10.0.0.7', 'finished': True})
    first = client.post('/api/systems', json={'target': '10.0.0.7', 'confirmed': True}).json()
    assert wait(client, first['job']['id'])['status'] == 'done' and seen == [(80, False)]
    monkeypatch.setattr(routes.ports, 'scan', lambda target, mode: found((22, 'ssh')))
    again = client.post('/api/systems', json={'target': '10.0.0.7', 'confirmed': True}).json()
    assert again['id'] == first['id'] and wait(client, again['job']['id'])['status'] == 'done' and len(seen) == 1, 'no website is open, so none is visited'
    item = client.get(f'/api/systems/{first["id"]}').json()
    assert len(item['assessment']['scans']) == 3 and [d['port'] for d in item['assessment']['doors']] == [22]
    other = client.post(f'/api/systems/{first["id"]}/checks', json={'target': '10.0.0.8', 'confirmed': True})
    assert other.status_code == 409 and 'different system' in other.json()['detail']
    assert client.delete(f'/api/systems/{first["id"]}/checks/3').status_code == 200 and client.delete(f'/api/systems/{first["id"]}/checks/3').status_code == 404
    client.delete(f'/api/systems/{first["id"]}')


def test_a_failed_check_stays_visible_until_one_works(client, monkeypatch):
    def fail(target, mode):
        raise routes.ports.ScanError('The system did not answer.')
    monkeypatch.setattr(routes.ports, 'scan', fail)
    started = client.post('/api/systems', json={'target': '10.0.0.9', 'checks': ['ports'], 'confirmed': True}).json()
    assert wait(client, started['job']['id'])['error'] == 'The system did not answer.'
    assert client.get(f'/api/systems/{started["id"]}').json()['problem']['text'] == 'The system did not answer.'
    monkeypatch.setattr(routes.ports, 'scan', lambda target, mode: found())
    again = client.post(f'/api/systems/{started["id"]}/checks', json={'checks': ['ports'], 'confirmed': True}).json()
    assert wait(client, again['job']['id'])['status'] == 'done'
    item = client.get(f'/api/systems/{started["id"]}').json()
    assert item['problem'] is None and item['assessment']['headline'] == 'Nothing is open on 10.0.0.9.'
    client.delete(f'/api/systems/{started["id"]}')


def test_reports_from_other_tools(client):
    zap = json.dumps({'site': [{'@name': 'http://10.0.0.7:8080', '@port': '8080', 'alerts': [{'alert': 'Missing header', 'riskdesc': 'Medium (High)'}]}]}).encode()
    made = client.post('/api/systems/report', files={'file': ('zap.json', zap)}).json()
    item = client.get(f'/api/systems/{made["id"]}').json()
    assert item['target'] == '10.0.0.7' and made['weaknesses'] == 1
    other = zap.replace(b'10.0.0.7', b'10.0.0.8')
    refused = client.post(f'/api/systems/{made["id"]}/reports', files={'file': ('b.json', other)})
    assert refused.status_code == 409 and '10.0.0.8' in refused.json()['detail']
    assert client.post(f'/api/systems/{made["id"]}/reports', files={'file': ('b.json', other)}, data={'same': 'true'}).status_code == 201
    code = json.dumps({'runs': [{'results': [{'ruleId': 'sql', 'level': 'error', 'message': {'text': 'Bad query'}}]}]}).encode()
    named = client.post('/api/systems/report', files={'file': ('c.sarif', code)}, data={'name': 'Shop code'}).json()
    assert client.get(f'/api/systems/{named["id"]}').json()['title'] == 'Shop code'
    assert client.post('/api/systems/report', files={'file': ('d.txt', b'hello')}).status_code == 422
    for key in (made['id'], named['id']):
        client.delete(f'/api/systems/{key}')


def test_plan_and_report_of_a_system(client):
    item = client.get(f'/api/systems/{client.get("/api/systems").json()[0]["id"]}').json()
    fixes = [f['id'] for f in item['assessment']['fixes']]
    assert client.post(f'/api/systems/{item["id"]}/simulate', json={'fixes': fixes}).json()['score'] == 0
    assert client.get(f'/api/systems/{item["id"]}/report.pdf').content.startswith(b'%PDF')


def test_the_assistant_sees_only_the_record_that_is_open(client):
    recording, system = (client.get(f'/api/{k}').json()[0]['id'] for k in ('recordings', 'systems'))
    ask = lambda question, **what: client.post('/api/chat', json={'question': question, **what}).json()
    cited = lambda answer: {s['id'] for s in answer['sources'] if s['kind'] == 'record'}
    assert 'D1' in cited(ask('What happened?', open={'kind': 'recording', 'id': recording}))
    assert 'F1' in cited(ask('What should I fix first?', open={'kind': 'system', 'id': system}))
    assert not cited(ask('What should I fix first?')) and not cited(ask('What is open?', open={'kind': 'recording', 'id': recording}))
    assert client.post('/api/chat', json={'question': '  '}).status_code == 422
    assert client.post('/api/chat', json={'question': 'x', 'open': {'kind': 'system', 'id': 'gone'}}).status_code == 404
    start = client.get('/api/chat', params={'kind': 'system', 'id': system}).json()
    assert start['record'] == {'noun': 'system', 'title': 'Practice lab decoy'} and start['suggestions'][0] == 'What should I fix first?'


def test_sensor_needs_the_key_and_live_detects(client):
    now = time.time()
    rows = [[now - 5 + n / 400, '10.9.9.9', '10.0.0.1', 'tcp', 40000, n + 1, SYN, 44, 0] for n in range(1500)]
    assert client.post('/api/sensor/host', json={'packets': rows}).status_code == 403
    good = {'X-Sensor-Key': live.key}
    assert client.post('/api/sensor/host', json={'packets': rows}, headers=good).status_code == 200
    assert client.post('/api/sensor/replay', json={'packets': rows}, headers=good).status_code == 403
    assert client.post('/api/sensor/host', json={'packets': [[1, 2]]}, headers=good).status_code == 422
    now = client.get('/api/live/host').json()
    assert now['packets'] == 1500 and now['detections'][0]['label'] == 'port_scan' and not now['quiet']
    saved = client.post('/api/live/host/save').json()
    assert wait(client, saved['id'])['status'] == 'done'
    assert client.delete(f'/api/recordings/{saved["subject"]}').status_code == 200
    client.post('/api/live/host/clear')
    assert client.get('/api/live/host').json()['packets'] == 0


def test_replay_reaches_the_same_answer(client):
    client.post('/api/live/replay/start', json={'recording': client.get('/api/recordings').json()[0]['id'], 'speed': 50})
    for _ in range(100):
        now = client.get('/api/live/replay').json()
        if not now['replay']['running']:
            break
        time.sleep(.1)
    assert [d['label'] for d in client.get('/api/live/replay').json()['detections']] == ['port_scan', 'password_guessing', 'web_flood']


def test_what_if(client):
    card = client.get('/api/model').json()
    ordinary = client.post('/api/model/explain', json={'features': card['normal']}).json()
    assert ordinary['label'] == 'normal'
    assert client.post('/api/model/explain', json={'features': {'ports_tried': -1}}).status_code == 422


def test_the_lab_feed_ignores_our_own_checks():
    from conftest import scan_packets

    from parallax.ids.detector import detector
    from parallax.ids.live import Feed
    packets = list(scan_packets())
    attacker = packets[0].src
    assert Feed('lab', detector()).ignore == ''
    ours, theirs = Feed('lab', detector(), attacker), Feed('lab', detector(), '10.9.9.9')
    ours.add(packets)
    theirs.add(packets)
    assert len(ours.table) == 0 and [d['label'] for d in theirs.snapshot()['detections']] == ['port_scan']


def test_sensor_counts_what_it_cannot_send(tmp_path):
    import importlib.util
    from pathlib import Path
    path = Path('/srv/sensor/sensor.py')
    if not path.exists():
        pytest.skip('sensor not mounted')
    spec = importlib.util.spec_from_file_location('sensor', path)
    sensor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sensor)
    waiting = sensor.Pending(most=10)
    for n in range(12):
        waiting.add([n])
    rows, missed = waiting.take()
    assert (len(rows), missed) == (10, 2)
    waiting.lost(len(rows) + missed)
    assert waiting.take() == ([], 12)


def test_the_lab_network_may_only_deliver_packets(client):
    inside = TestClient(api.app, client=('10.77.0.30', 5000))
    assert inside.get('/api/recordings').status_code == 403
    assert inside.get('/api/live/host/setup').status_code == 403
    rows = [[time.time(), '10.0.0.9', '10.0.0.1', 'tcp', 4000, 80, SYN, 44, 0]]
    assert inside.post('/api/sensor/host', json={'packets': rows}, headers={'x-sensor-key': live.key}).status_code == 200


def test_an_upload_stops_at_the_limit(client, monkeypatch):
    monkeypatch.setattr(service, 'CAPTURE_LIMIT', 1_000_000)
    sent = []

    def body():
        yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.pcap"\r\n\r\n'
        for _ in range(100):
            sent.append(1)
            yield b'0' * 1_000_000
        yield b'\r\n--x--\r\n'
    answer = client.post('/api/recordings', content=body(), headers={'content-type': 'multipart/form-data; boundary=x'})
    assert answer.status_code == 413 and 'larger than 1 MB' in answer.json()['detail']


def test_times_that_are_not_numbers_are_refused(client):
    for bad in ('NaN', 'Infinity', '-Infinity'):
        raw = f'{{"packets": [[{bad}, "10.0.0.9", "10.0.0.1", "tcp", 1, 2, 2, 44, 0]]}}'
        assert client.post('/api/sensor/host', content=raw, headers={'x-sensor-key': live.key}).status_code == 422
