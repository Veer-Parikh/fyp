"""Checks a running stack from the outside: refusals, a real drill caught live, a real check of the decoy, and an answer from the library."""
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
expect(call('recordings', host='evil.test')[0] == 403, 'another host name is refused')
expect(call('chat', {'question': 'x'}, origin='http://evil.test')[0] == 403, 'another website is refused')
expect(call('systems', {'target': '8.8.8.8', 'confirmed': True})[0] == 422, 'a public address is refused')
expect(call('systems', {'target': '10.77.0.10', 'confirmed': False})[0] == 422, 'an unconfirmed check is refused')
answer = call('chat', {'question': 'How do I stop SQL injection?', 'gemini': False})[1]
expect(answer['by'] == 'library' and any(s['title'].startswith('OWASP A03') for s in answer['sources']), 'the assistant answers from the library')

call('live/lab/clear', {})
expect(call('live/lab/drills/port-scan', {})[0] in (200, 202), 'the drill starts')
until(lambda: any(d['label'] == 'port_scan' for d in call('live/lab')[1]['detections']), 40, 'the port scan to be noticed')
expect(True, 'the port scan is caught while it happens')
saved = call('live/lab/save', {})[1]['subject']
recording = until(lambda: call(f'recordings/{saved}')[1], 60, 'the saved recording')
expect(len(recording['incident']['detections']) == 1, f'saved as a recording: {recording["incident"]["headline"]}')
expect('assessment' not in recording, 'the recording holds nothing from the scanner')
call(f'recordings/{saved}', method='DELETE')

before = {s['id']: s['checks'] for s in call('systems')[1]}
started = call('systems', {'target': '10.77.0.10', 'checks': ['ports', 'web'], 'confirmed': True})[1]
job = until(lambda: (lambda j: j if j.get('status') in ('done', 'failed') else None)(call(f'jobs/{started["job"]["id"]}')[1]), 120, 'the check of the decoy')
system = call(f'systems/{started["id"]}')[1]
expect(job['status'] == 'done' and len(system['assessment']['weaknesses']) > 3, f'the decoy is checked: {system["assessment"]["headline"]}')
lab = call('live/lab')[1]
expect(lab['dropped'] == 0 and len(lab['detections']) == 1, 'no packets were missed, and our own check is not shown as an attack')
if started['id'] not in before:
    call(f'systems/{started["id"]}', method='DELETE')
else:    # leave the person's own list as it was
    while len(call(f'systems/{started["id"]}')[1]['assessment']['scans']) > before[started['id']]:
        call(f'systems/{started["id"]}/checks/{before[started["id"]] + 1}', method='DELETE')
