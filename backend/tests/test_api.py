import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from parallax import api
from parallax.packets import SYN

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


def test_demo_is_seeded_once(client):
    rows = client.get('/api/investigations').json()
    assert [r['title'] for r in rows] == ['Practice lab attack']
    api.seed()
    assert len(client.get('/api/investigations').json()) == 1


def test_upload_read_simulate_report(client):
    key = client.post('/api/investigations', json={'title': 'Mine'}).json()['id']
    job = client.post(f'/api/investigations/{key}/captures', files={'file': ('../../a<b>.pcap', (DEMO / 'capture.pcap').read_bytes())}).json()
    assert wait(client, job['id'])['status'] == 'done'
    item = client.get(f'/api/investigations/{key}').json()
    assert item['captures'][0]['name'] == 'a_b_.pcap' and len(item['story']['detections']) == 3
    fixes = [f['id'] for f in item['story']['fixes']]
    plan = client.post(f'/api/investigations/{key}/simulate', json={'fixes': fixes}).json()
    assert plan['score'] < item['story']['risk']['score']
    assert client.get(f'/api/investigations/{key}/report.pdf').content.startswith(b'%PDF')
    assert client.delete(f'/api/investigations/{key}').status_code == 200
    assert client.get(f'/api/investigations/{key}').status_code == 404


@pytest.mark.parametrize('data,words', [(b'\xd4\xc3\xb2\xa1' + b'\0' * 20, 'no internet traffic'), (b'not a capture at all', '')])
def test_bad_captures_say_why(client, data, words):
    key = client.post('/api/investigations', json={'title': 'Bad'}).json()['id']
    job = client.post(f'/api/investigations/{key}/captures', files={'file': ('x.pcap', data)}).json()
    state = wait(client, job['id'])
    assert state['status'] == 'failed' and words in state['error'] and 'Parallax itself' not in state['error']
    assert client.post(f'/api/investigations/{key}/captures', files={'file': ('x.pcap', b'')}).status_code == 422
    client.delete(f'/api/investigations/{key}')


def test_scan_needs_confirmation_and_private_target(client):
    key = client.get('/api/investigations').json()[0]['id']
    post = lambda **body: client.post(f'/api/investigations/{key}/scans', json=body)
    assert post(target='10.0.0.1').status_code == 422
    assert 'public' in post(target='8.8.8.8', confirmed=True).json()['detail']
    assert post(target='--script=x', confirmed=True).status_code == 422
    assert post(target='10.0.0.1', confirmed=True, kind='zap').status_code == 409


def test_sensor_needs_the_key_and_live_detects(client):
    now = time.time()
    rows = [[now - 5 + n / 400, '10.9.9.9', '10.0.0.1', 'tcp', 40000, n + 1, SYN, 44, 0] for n in range(1500)]
    assert client.post('/api/sensor/host', json={'packets': rows}).status_code == 403
    good = {'X-Sensor-Key': api.state.key}
    assert client.post('/api/sensor/host', json={'packets': rows}, headers=good).status_code == 200
    assert client.post('/api/sensor/replay', json={'packets': rows}, headers=good).status_code == 403
    assert client.post('/api/sensor/host', json={'packets': [[1, 2]]}, headers=good).status_code == 422
    live = client.get('/api/live/host').json()
    assert live['packets'] == 1500 and live['detections'][0]['label'] == 'port_scan' and not live['quiet']
    saved = client.post('/api/live/host/save').json()
    assert wait(client, saved['job']['id'])['status'] == 'done'
    client.delete(f'/api/investigations/{saved["id"]}')
    client.post('/api/live/host/clear')
    assert client.get('/api/live/host').json()['packets'] == 0


def test_replay_reaches_the_same_answer(client):
    item = client.get('/api/investigations').json()[0]
    capture = client.get(f'/api/investigations/{item["id"]}').json()['captures'][0]['id']
    client.post('/api/live/replay/start', json={'investigation': item['id'], 'capture': capture, 'speed': 50})
    for _ in range(100):
        live = client.get('/api/live/replay').json()
        if not live['replay']['running']:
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

    from parallax.detector import detector
    from parallax.live import Feed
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
    assert inside.get('/api/investigations').status_code == 403
    assert inside.get('/api/live/host/setup').status_code == 403
    rows = [[time.time(), '10.0.0.9', '10.0.0.1', 'tcp', 4000, 80, SYN, 44, 0]]
    assert inside.post('/api/sensor/host', json={'packets': rows}, headers={'x-sensor-key': api.state.key}).status_code == 200


def test_an_upload_stops_at_the_limit(client, monkeypatch):
    monkeypatch.setattr(api, 'CAPTURE_LIMIT', 1_000_000)
    key, sent = client.post('/api/investigations', json={'title': 'Large'}).json()['id'], []

    def body():
        yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.pcap"\r\n\r\n'
        for _ in range(100):
            sent.append(1)
            yield b'0' * 1_000_000
        yield b'\r\n--x--\r\n'
    answer = client.post(f'/api/investigations/{key}/captures', content=body(), headers={'content-type': 'multipart/form-data; boundary=x'})
    assert answer.status_code == 413 and 'larger than 1 MB' in answer.json()['detail']
    client.delete(f'/api/investigations/{key}')


def test_times_that_are_not_numbers_are_refused(client):
    for bad in ('NaN', 'Infinity', '-Infinity'):
        raw = f'{{"packets": [[{bad}, "10.0.0.9", "10.0.0.1", "tcp", 1, 2, 2, 44, 0]]}}'
        assert client.post('/api/sensor/host', content=raw, headers={'x-sensor-key': api.state.key}).status_code == 422
