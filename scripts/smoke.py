"""Checks a running stack from the outside: refusals, then a real drill caught live and saved as an investigation."""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:3300').rstrip('/')


def call(path, body=None, method=None, origin=BASE, host=None):
    headers = {'Origin': origin, 'Content-Type': 'application/json', **({'Host': host} if host else {})}
    request = urllib.request.Request(f'{BASE}/api/{path}', data=None if body is None else json.dumps(body).encode(), headers=headers, method=method or ('GET' if body is None else 'POST'))
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return answer.status, json.loads(answer.read())
    except urllib.error.HTTPError as error:
        return error.code, {}


def until(test, seconds, what):
    end = time.time() + seconds
    while time.time() < end:
        if (found := test()):
            return found
        time.sleep(1)
    sys.exit(f'Timed out waiting for {what}.')


def expect(ok, what):
    print('ok ' if ok else 'BAD', what)
    if not ok:
        sys.exit(1)


expect(call('health')[1].get('ok'), 'the interface reaches the API')
expect(call('investigations', host='evil.test')[0] == 403, 'another host name is refused')
expect(call('investigations', {'title': 'x'}, origin='http://evil.test')[0] == 403, 'another website is refused')
created = call('investigations', {'title': 'Smoke check'})[1]['id']
expect(call(f'investigations/{created}/scans', {'target': '8.8.8.8', 'kind': 'ports', 'confirmed': True})[0] == 422, 'a public address is refused')
expect(call(f'investigations/{created}/scans', {'target': '10.77.0.10', 'kind': 'ports', 'confirmed': False})[0] == 422, 'an unconfirmed scan is refused')
call(f'investigations/{created}', method='DELETE')

call('live/lab/clear', {})
expect(call('live/lab/drills/port-scan', {})[0] in (200, 202), 'the drill starts')
until(lambda: any(d['label'] == 'port_scan' for d in call('live/lab')[1]['detections']), 40, 'the port scan to be noticed')
expect(True, 'the port scan is caught while it happens')
saved = call('live/lab/save', {})[1]['id']
story = until(lambda: (lambda i: i['story'] if not i['jobs'] and i['story']['doors'] and i['story']['detections'] else None)(call(f'investigations/{saved}')[1]), 60, 'the saved investigation')
expect(len(story['weaknesses']) > 3 and story['risk']['score'] > 0, f'saved as an investigation: {story["headline"]}')
time.sleep(2)
lab = call('live/lab')[1]
expect(lab['dropped'] == 0 and len(lab['detections']) == 1, 'no packets were missed, and our own scan is not shown as an attack')
call(f'investigations/{saved}', method='DELETE')
