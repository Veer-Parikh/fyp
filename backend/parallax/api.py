"""HTTP interface. Only the web container talks to it."""

import json
import os
import re
import secrets
import socket
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from . import ask, knowledge, report, story
from .behaviour import FEATURES, NAMES
from .detections import analyse_capture, analyse_table, explain
from .behaviour import Window
from .detector import detector
from .exposure import imports, ports, scope, web, zap
from .live import NAMES as FEED_NAMES, Feed, Replay
from .packets import CaptureError, Packet, PacketTable
from .store import DATA, Busy, Jobs, Store
from .wording import ATTACKS

CAPTURE_LIMIT, REPORT_LIMIT, SENSOR_LIMIT = 200_000_000, 20_000_000, 8_000_000
LAB_RUNNER, LAB_TARGET, LAB_NETWORK = os.getenv('LAB_RUNNER_URL', ''), scope.DECOY, '10.77.0.'
DEMO = Path(__file__).parents[1] / 'data' / 'demo'
DEMO_ID = 'practice-lab'


class State:
    store: Store
    jobs: Jobs
    feeds: dict[str, Feed]
    replay: Replay
    key: str


state = State()


def own_address() -> str:
    """The address our own checks of the decoy come from."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((LAB_TARGET, 9))  # chooses a route, sends nothing
            return s.getsockname()[0]
    except OSError:
        return ''


def sensor_key() -> str:
    """Made once and shared with the lab sensor through a volume only the two containers can read."""
    path = Path(os.getenv('SENSOR_KEY_FILE', DATA / 'sensor.key'))
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or not path.read_text().strip():
        path.write_text(secrets.token_urlsafe(32))
        path.chmod(0o644)
    return path.read_text().strip()


def seed():
    """The first investigation is a real recording of the practice lab, so there is something true to look at."""
    marker = DATA / 'seeded'
    if marker.exists() or not (DEMO / 'capture.pcap').exists():
        return
    analysis, table = analyse_capture((DEMO / 'capture.pcap').read_bytes(), detector())
    scans = json.loads((DEMO / 'scans.json').read_text(encoding='utf-8'))
    for s in scans:  # match again, so an updated archive is used
        if s['kind'] == 'ports':
            s['weaknesses'] = ports.weaknesses(s['services'])
    capture = uuid.uuid4().hex[:8]
    item = state.store.create('Practice lab attack', 'demo', captures=[{'id': capture, 'name': 'Recorded in the practice lab', 'added': time.time(), 'analysis': analysis}], scans=scans)
    state.store.save_packets(item['id'], capture, table.dump())
    marker.write_text(item['id'])


@asynccontextmanager
async def lifespan(_):
    state.store, state.jobs, state.key = Store(), Jobs(), sensor_key()
    state.feeds = {name: Feed(name, detector(), own_address() if name == 'lab' and LAB_RUNNER else '') for name in FEED_NAMES}
    state.replay = Replay(state.feeds['replay'])
    await run_in_threadpool(seed)
    yield
    state.replay.stop()


app = FastAPI(title='Parallax', docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


class Guard:
    """Runs before a request is read. Machines on the lab network may only deliver packets, and an upload stops at the limit."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, request, receive, send):
        if request['type'] != 'http':
            return await self.inner(request, receive, send)
        sender, read = (request.get('client') or ('',))[0], 0
        if sender.startswith(LAB_NETWORK) and not request['path'].startswith('/api/sensor/'):
            return await Response('{"detail":"The practice lab may not use this."}', 403, media_type='application/json')(request, receive, send)

        async def counted():
            nonlocal read
            message = await receive()
            read += len(message.get('body', b''))
            if read > CAPTURE_LIMIT + 1_000_000:
                raise HTTPException(413, f'This file is larger than {CAPTURE_LIMIT // 1_000_000} MB. Split it or export a shorter period.')
            return message
        await self.inner(request, counted, send)


app.add_middleware(Guard)


@app.exception_handler(Busy)
async def busy(_, error):
    return Response(json.dumps({'detail': str(error)}), 429, media_type='application/json')


def investigation(key: str) -> dict:
    item = state.store.get(key)
    if item is None:
        raise HTTPException(404, 'This investigation no longer exists.')
    return item


async def read_file(file: UploadFile, limit: int) -> tuple[bytes, str]:
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f'This file is larger than {limit // 1_000_000} MB. Split it or export a shorter period.')
    if not data:
        raise HTTPException(422, 'This file is empty.')
    name = re.sub(r'[^\w .()-]', '_', (file.filename or 'file').replace('\\', '/').split('/')[-1])[:80]
    return data, name


# ---- general ----

@app.get('/api/health')
def health():
    card = detector().card
    return {'ok': True, 'zap': zap.available(), 'gemini': bool(os.getenv('GEMINI_API_KEY')), 'public_targets': scope.public_allowed(), 'lab': bool(LAB_RUNNER),
            'model': card['version'], 'archive': knowledge.COVERAGE}


@app.get('/api/model')
def model():
    card = detector().card
    return {**card, 'catalogue': {k: {'name': v[0], 'unit': v[1]} for k, v in FEATURES.items()},
            'attacks': {k: {'title': v['title'], 'meaning': v['meaning'], 'technique': v['technique']} for k, v in ATTACKS.items()}}


class Features(BaseModel):
    features: dict[str, float]


@app.post('/api/model/explain')
def what_if(body: Features):
    row = {n: body.features.get(n, detector().normal[n]) for n in NAMES}
    if not all(0 <= x <= 1e9 for x in row.values()):
        raise HTTPException(422, 'Values must be zero or more.')
    made = explain(Window('', '', 0, 10, features=row), detector())
    top = made['probabilities'][made['leading']]
    return {**made, 'label': made['leading'] if top >= .6 or made['leading'] == 'normal' else 'unclear', 'confidence': top}


# ---- investigations ----

class NewInvestigation(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class ChangeInvestigation(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=120)
    same_system: bool | None = None


@app.get('/api/investigations')
def list_investigations():
    rows = []
    for item in state.store.all():
        s = story.build(item)
        rows.append({k: item[k] for k in ('id', 'title', 'origin', 'created', 'updated')} | {
            'headline': s['headline'], 'risk': s['risk'], 'host': s['host'], 'captures': len(item['captures']), 'scans': len(item['scans']),
            'attacks': [d['label'] for d in s['detections']][:12], 'weaknesses': len(s['weaknesses']), 'next': next((f['title'] for f in s['fixes'] if not f['alternative']), None)})
    return rows


@app.post('/api/investigations', status_code=201)
def create(body: NewInvestigation):
    return {'id': state.store.create(body.title.strip() or 'Untitled', 'upload')['id']}


@app.get('/api/investigations/{key}')
def read(key: str, host: str | None = None):
    item = investigation(key)
    captures = [{'id': c['id'], 'name': c['name'], 'added': c['added']} | {k: v for k, v in c['analysis'].items() if k not in ('detections', 'open_ports')} for c in item['captures']]
    return {k: item[k] for k in ('id', 'title', 'origin', 'created', 'updated', 'same_system')} | {
        'captures': captures, 'story': story.build(item, host), 'jobs': state.jobs.for_investigation(key), 'zap': zap.available(), 'gemini': bool(os.getenv('GEMINI_API_KEY'))}


@app.patch('/api/investigations/{key}')
def change(key: str, body: ChangeInvestigation):
    edits = body.model_dump(exclude_none=True)
    if state.store.change(key, lambda item: item.update(edits)) is None:
        raise HTTPException(404, 'This investigation no longer exists.')
    return {'ok': True}


@app.delete('/api/investigations/{key}')
def delete(key: str):
    if not state.store.delete(key):
        raise HTTPException(404, 'This investigation no longer exists.')
    return {'ok': True}


def _append(key, field, value):
    if state.store.change(key, lambda item: item[field].append(value)) is None:
        raise CaptureError('The investigation was deleted while this was running.')


@app.post('/api/investigations/{key}/captures', status_code=202)
async def add_capture(key: str, file: UploadFile = File()):
    item = investigation(key)
    if len(item['captures']) >= 10:
        raise HTTPException(409, 'An investigation can hold 10 captures. Start a new one for more.')
    data, name = await read_file(file, CAPTURE_LIMIT)

    def work(progress):
        analysis, table = analyse_capture(data, detector(), progress)
        capture = uuid.uuid4().hex[:8]
        _append(key, 'captures', {'id': capture, 'name': name, 'added': time.time(), 'analysis': analysis})
        state.store.save_packets(key, capture, table.dump())
    return state.jobs.start('capture', key, work, (CaptureError,))


class Scan(BaseModel):
    target: str = Field(min_length=1, max_length=255)
    kind: str = Field('ports', pattern='^(ports|web|zap)$')
    mode: str = Field('quick', pattern='^(quick|full)$')
    confirmed: bool = False


def run_scan(key, target, body_kind, mode, progress):
    now = time.time()
    if body_kind == 'ports':
        progress(f'Looking for open doors on {target.host}')
        found = ports.scan(target, mode)
        progress('Checking for known flaws')
        row = {'kind': 'ports', 'name': 'Port scan', 'services': found['services'], 'weaknesses': ports.weaknesses(found['services']), 'covered': found['covered'], 'incomplete': found['incomplete']}
    else:
        secure = target.scheme == 'https' or target.port in (443, 8443)
        port = target.port or (443 if secure else 80)
        if body_kind == 'web':
            progress(f'Visiting pages on {target.host}')
            found = web.check(target, port, secure)
            if found.get('error'):
                raise ports.ScanError(found['error'])
            row = {'kind': 'web', 'name': 'Web check', 'services': [], 'weaknesses': found['weaknesses'], 'pages': found['pages'], 'site': found['site'], 'covered': f'{len(found["pages"])} pages', 'incomplete': not found['finished']}
        else:
            found = zap.scan(target, port, secure, progress)
            row = {'kind': 'zap', 'name': 'ZAP scan', 'services': [], 'weaknesses': found['weaknesses'], 'site': found['site'], 'covered': 'pages ZAP could reach', 'incomplete': not found['finished']}
    row['weaknesses'], row['shortened'] = ports.bounded(row['weaknesses'])
    _append(key, 'scans', {**row, 'target': target.host, 'address': target.address, 'added': now})


@app.post('/api/investigations/{key}/scans', status_code=202)
def add_scan(key: str, body: Scan):
    item = investigation(key)
    if not body.confirmed:
        raise HTTPException(422, 'Confirm that you own this system or have permission to check it.')
    if len(item['scans']) >= 20:
        raise HTTPException(409, 'An investigation can hold 20 scans. Start a new one for more.')
    if body.kind == 'zap' and not zap.available():
        raise HTTPException(409, 'ZAP is not running. Start it with the steps in the guide, or use the web check.')
    try:
        target = scope.resolve(body.target)
    except scope.ScopeError as error:
        raise HTTPException(422, str(error)) from None
    return state.jobs.start(body.kind, key, lambda progress: run_scan(key, target, body.kind, body.mode, progress), (ports.ScanError, CaptureError))


@app.post('/api/investigations/{key}/reports', status_code=201)
async def add_report(key: str, file: UploadFile = File(), address: str = Form('', max_length=64)):
    item = investigation(key)
    if len(item['scans']) >= 20:
        raise HTTPException(409, 'An investigation can hold 20 scans. Start a new one for more.')
    data, name = await read_file(file, REPORT_LIMIT)
    try:
        found = await run_in_threadpool(imports.read, data)
    except ports.ScanError as error:
        raise HTTPException(422, str(error)) from None
    found['weaknesses'], shortened = ports.bounded(found['weaknesses'])
    row = {'kind': 'import', 'shortened': shortened, 'name': found['source'], 'file': name, 'services': found['services'], 'weaknesses': found['weaknesses'], 'covered': name, 'target': address or found['address'], 'address': address or found['address'], 'added': time.time()}
    _append(key, 'scans', row)
    return {'ok': True, 'weaknesses': len(found['weaknesses']), 'services': len(found['services'])}


@app.delete('/api/investigations/{key}/scans/{number}')
def remove_scan(key: str, number: int):
    def edit(item):
        if not 1 <= number <= len(item['scans']):
            raise HTTPException(404, 'That scan is no longer here.')
        del item['scans'][number - 1]
    if state.store.change(key, edit) is None:
        raise HTTPException(404, 'This investigation no longer exists.')
    return {'ok': True}


class Plan(BaseModel):
    fixes: list[str] = Field(max_length=200)
    host: str | None = None


@app.post('/api/investigations/{key}/simulate')
def simulate(key: str, body: Plan):
    s = story.build(investigation(key), body.host, body.fixes)
    return s['plan'] or {'chosen': [], 'score': s['risk']['score'], 'level': s['risk']['level'], 'open_paths': [p['weakness'] for p in s['paths']], 'closed_doors': []}


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    host: str | None = None
    gemini: bool = False


@app.post('/api/investigations/{key}/ask')
def question(key: str, body: Question):
    return ask.answer(body.question, story.build(investigation(key), body.host), body.gemini)


@app.get('/api/investigations/{key}/suggestions')
def suggest(key: str, host: str | None = None):
    return ask.suggestions(story.build(investigation(key), host))


@app.get('/api/investigations/{key}/report.pdf')
def pdf(key: str, host: str | None = None):
    item = investigation(key)
    data = report.render(item, story.build(item, host), detector().card)
    name = re.sub(r'[^A-Za-z0-9]+', '-', item['title']).strip('-').lower() or 'report'
    return Response(data, media_type='application/pdf', headers={'Content-Disposition': f'inline; filename="parallax-{name}.pdf"'})


@app.get('/api/jobs/{key}')
def job(key: str):
    found = state.jobs.get(key)
    if found is None:
        raise HTTPException(404, 'This check was interrupted, probably by a restart. Start it again.')
    return found


# ---- live ----

def feed(name: str) -> Feed:
    if name not in state.feeds:
        raise HTTPException(404, 'There is no such feed.')
    return state.feeds[name]


def lab(method='GET', path='/'):
    if not LAB_RUNNER:
        return None
    try:
        return httpx.request(method, LAB_RUNNER + path, timeout=2, trust_env=False)
    except httpx.HTTPError:
        return None


@app.get('/api/live')
def feeds():
    runner = lab()
    return {'feeds': [{'id': name, 'name': FEED_NAMES[name], 'packets': len(f.table), 'quiet': f.quiet(), 'seen': f.received > 0} for name, f in state.feeds.items()],
            'lab': runner.json() if runner is not None and runner.status_code == 200 else None, 'replay': state.replay.state}


@app.get('/api/live/{name}')
def live(name: str):
    return feed(name).snapshot() | ({'replay': state.replay.state} if name == 'replay' else {})


@app.get('/api/live/host/setup')
def host_setup():
    """The key only lets a sensor add packet headers, and only this machine can ask for it."""
    return {'key': state.key}


@app.post('/api/live/lab/drills/{drill}', status_code=202)
def drill(drill: str):
    if drill not in ('port-scan', 'password-guessing', 'web-flood', 'full-attack'):
        raise HTTPException(404, 'There is no such drill.')
    answer = lab('POST', f'/drills/{drill}')
    if answer is None:
        raise HTTPException(503, 'The practice lab is not running.')
    if answer.status_code == 409:
        raise HTTPException(409, 'A drill is already running.')
    return answer.json()


@app.post('/api/live/{name}/clear')
def clear(name: str):
    if name == 'replay':
        state.replay.stop()
    feed(name).reset()
    return {'ok': True}


class StartReplay(BaseModel):
    investigation: str
    capture: str
    speed: float = Field(1, ge=.5, le=50)


@app.post('/api/live/replay/start', status_code=202)
def start_replay(body: StartReplay):
    item = investigation(body.investigation)
    data = state.store.packets(body.investigation, body.capture)
    if data is None:
        raise HTTPException(404, 'This capture can no longer be replayed.')
    state.replay.start(PacketTable.load(data), next((c['name'] for c in item['captures'] if c['id'] == body.capture), item['title']), body.speed)
    return {'ok': True}


@app.post('/api/live/{name}/save', status_code=202)
def save(name: str):
    source = feed(name)
    table = source.copy()
    if not len(table):
        raise HTTPException(409, 'There is no traffic to save yet.')
    title = {'lab': 'Practice lab drill', 'host': 'Live traffic', 'replay': 'Replayed traffic'}[name]
    item = state.store.create(title, 'live')

    def work(progress):
        analysis = analyse_table(table, detector(), progress)
        capture = uuid.uuid4().hex[:8]
        _append(item['id'], 'captures', {'id': capture, 'name': f'{FEED_NAMES[name]} recording', 'added': time.time(), 'analysis': analysis})
        state.store.save_packets(item['id'], capture, table.dump())
        if name == 'lab':  # our own decoy, so the other half of the story can be added straight away
            target = scope.Target(LAB_TARGET, LAB_TARGET)
            run_scan(item['id'], target, 'ports', 'quick', progress)
            run_scan(item['id'], target, 'web', 'quick', progress)
    return {'id': item['id'], 'job': state.jobs.start('save', item['id'], work, (CaptureError, ports.ScanError))}


@app.post('/api/sensor/{name}')
async def sensor(name: str, request: Request):
    if name not in ('lab', 'host') or not secrets.compare_digest(request.headers.get('x-sensor-key', ''), state.key):
        raise HTTPException(403, 'This sensor is not allowed.')
    if int(request.headers.get('content-length') or 0) > SENSOR_LIMIT:
        raise HTTPException(413, 'Too many packets in one message.')
    raw = b''
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > SENSOR_LIMIT:
            raise HTTPException(413, 'Too many packets in one message.')
    try:
        body = json.loads(raw)
        packets = [_packet(row) for row in body['packets'][:20_000]]
        dropped = max(0, int(body.get('dropped', 0)))
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise HTTPException(422, 'The packets could not be read.') from None
    await run_in_threadpool(state.feeds[name].add, packets, dropped)
    return {'ok': True}


def _packet(row) -> Packet:
    when, src, dst, protocol, sport, dport, flags, size, payload = row
    if protocol not in PacketTable.PROTOCOLS or not (isinstance(src, str) and isinstance(dst, str) and len(src) <= 45 and len(dst) <= 45):
        raise ValueError
    if not abs(float(when) - time.time()) <= 3600:  # written this way round so that "not a number" fails too
        raise ValueError
    return Packet(float(when), src, dst, protocol, int(sport) & 0xFFFF, int(dport) & 0xFFFF, int(flags) & 0xFF, min(max(int(size), 0), 1_000_000), min(max(int(payload), 0), 1_000_000))
