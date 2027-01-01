"""Recordings, live traffic and the detector over HTTP."""

import json
import os
import secrets
import socket
import time
from pathlib import Path

import httpx
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from .. import service
from ..service import LAB_RUNNER, pdf, read_file, state
from ..store import DATA, new_id
from . import incident, report
from .behaviour import FEATURES, NAMES, Window
from .detections import analyse_capture, analyse_table, explain
from .detector import detector
from .live import NAMES as FEED_NAMES, Feed, Replay
from .packets import CaptureError, Packet, PacketTable
from .wording import ATTACKS

SENSOR_LIMIT = 8_000_000
LAB_TARGET = '10.77.0.10'
DRILLS = ('port-scan', 'password-guessing', 'web-flood', 'full-attack')
router = APIRouter(prefix='/api')


class Live:
    feeds: dict[str, Feed]
    replay: Replay
    key: str


live = Live()


def own_address() -> str:
    """Our address on the lab network. Checks Parallax makes of its own decoy are not attacks on it."""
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


def start():
    live.key = sensor_key()
    live.feeds = {name: Feed(name, detector(), own_address() if name == 'lab' and LAB_RUNNER else '') for name in FEED_NAMES}
    live.replay = Replay(live.feeds['replay'])


def stop():
    live.replay.stop()


def seed(folder: Path):
    """A real recording of the practice lab, so there is something true to look at."""
    analysis, table = analyse_capture((folder / 'capture.pcap').read_bytes(), detector())
    keep('Practice lab attack', 'demo', 'Recorded in the practice lab', analysis, table)


def keep(title: str, origin: str, name: str, analysis: dict, table: PacketTable, key: str | None = None):
    item = state.store.recordings.create(title, origin, key, name=name, analysis=analysis)
    state.store.save_packets(item['id'], table.dump())


# ---- recordings ----

def recording(key: str) -> dict:
    item = state.store.recordings.get(key)
    if item is None:
        raise HTTPException(404, 'This recording no longer exists.')
    return item


@router.get('/recordings')
def recordings():
    rows = []
    for item in state.store.recordings.all():
        told, a = incident.build(item['analysis']), item['analysis']
        rows.append({k: item[k] for k in ('id', 'title', 'origin', 'created', 'name')} | {
            'headline': told['headline'], 'attacks': list(dict.fromkeys(d['label'] for d in told['detections'])), 'detections': len(told['detections']),
            'packets': a['packets'], 'hosts': a['hosts'], 'start': a['start'], 'end': a['end'], 'timeline': a['timeline']})
    return rows


@router.post('/recordings', status_code=202)
async def add(file: UploadFile = File()):
    data, name = await read_file(file, service.CAPTURE_LIMIT)
    key = new_id()

    def work(progress):
        analysis, table = analyse_capture(data, detector(), progress)
        keep(name.rsplit('.', 1)[0] or name, 'upload', name, analysis, table, key)
    return state.jobs.start('recording', key, work, (CaptureError,))


@router.get('/recordings/{key}')
def read(key: str):
    item = recording(key)
    a = item['analysis']
    return {k: item[k] for k in ('id', 'title', 'origin', 'created', 'name')} | {k: a[k] for k in ('packets', 'hosts', 'windows', 'start', 'end', 'reading', 'timeline')} | {'conversations': incident.conversations(a), 'incident': incident.build(a)}


class Title(BaseModel):
    title: str = Field(min_length=1, max_length=120)


@router.patch('/recordings/{key}')
def rename(key: str, body: Title):
    if state.store.recordings.change(key, lambda item: item.update(title=body.title.strip() or item['title'])) is None:
        raise HTTPException(404, 'This recording no longer exists.')
    return {'ok': True}


@router.delete('/recordings/{key}')
def delete(key: str):
    if not state.store.recordings.delete(key):
        raise HTTPException(404, 'This recording no longer exists.')
    return {'ok': True}


@router.get('/recordings/{key}/report.pdf')
def report_pdf(key: str):
    item = recording(key)
    return pdf(report.render(item, incident.build(item['analysis']), detector().card), item['title'])


# ---- the detector ----

@router.get('/model')
def model():
    card = detector().card
    return {**card, 'catalogue': {k: {'name': v[0], 'unit': v[1]} for k, v in FEATURES.items()},
            'attacks': {k: {'title': v['title'], 'meaning': v['meaning'], 'technique': v['technique']} for k, v in ATTACKS.items()}}


class Features(BaseModel):
    features: dict[str, float]


@router.post('/model/explain')
def what_if(body: Features):
    row = {n: body.features.get(n, detector().normal[n]) for n in NAMES}
    if not all(0 <= x <= 1e9 for x in row.values()):
        raise HTTPException(422, 'Values must be zero or more.')
    made = explain(Window('', '', 0, 10, features=row), detector())
    top = made['probabilities'][made['leading']]
    return {**made, 'label': made['leading'] if top >= .6 or made['leading'] == 'normal' else 'unclear', 'confidence': top}


# ---- live ----

def feed(name: str) -> Feed:
    if name not in live.feeds:
        raise HTTPException(404, 'There is no such feed.')
    return live.feeds[name]


def lab(method='GET', path='/'):
    if not LAB_RUNNER:
        return None
    try:
        return httpx.request(method, LAB_RUNNER + path, timeout=2, trust_env=False)
    except httpx.HTTPError:
        return None


@router.get('/live')
def feeds():
    runner = lab()
    return {'feeds': [{'id': name, 'name': FEED_NAMES[name], 'packets': len(f.table), 'quiet': f.quiet(), 'seen': f.received > 0} for name, f in live.feeds.items()],
            'lab': runner.json() if runner is not None and runner.status_code == 200 else None, 'replay': live.replay.state}


@router.get('/live/{name}')
def snapshot(name: str):
    return feed(name).snapshot() | ({'replay': live.replay.state} if name == 'replay' else {})


@router.get('/live/host/setup')
def host_setup():
    """The key only lets a sensor add packet headers, and only this machine can ask for it."""
    return {'key': live.key}


@router.post('/live/lab/drills/{drill}', status_code=202)
def drill(drill: str):
    if drill not in DRILLS:
        raise HTTPException(404, 'There is no such drill.')
    answer = lab('POST', f'/drills/{drill}')
    if answer is None:
        raise HTTPException(503, 'The practice lab is not running.')
    if answer.status_code == 409:
        raise HTTPException(409, 'A drill is already running.')
    return answer.json()


@router.post('/live/{name}/clear')
def clear(name: str):
    if name == 'replay':
        live.replay.stop()
    feed(name).reset()
    return {'ok': True}


class StartReplay(BaseModel):
    recording: str
    speed: float = Field(1, ge=.5, le=50)


@router.post('/live/replay/start', status_code=202)
def start_replay(body: StartReplay):
    item = recording(body.recording)
    data = state.store.packets(body.recording)
    if data is None:
        raise HTTPException(404, 'This recording can no longer be replayed.')
    live.replay.start(PacketTable.load(data), item['title'], body.speed)
    return {'ok': True}


@router.post('/live/{name}/save', status_code=202)
def save(name: str):
    table = feed(name).copy()
    if not len(table):
        raise HTTPException(409, 'There is no traffic to save yet.')
    title = {'lab': 'Practice lab drill', 'host': 'Live traffic', 'replay': 'Replayed traffic'}[name]
    key = new_id()
    return state.jobs.start('recording', key, lambda progress: keep(title, 'live', f'{FEED_NAMES[name]} recording', analyse_table(table, detector(), progress), table, key), (CaptureError,))


@router.post('/sensor/{name}')
async def sensor(name: str, request: Request):
    if name not in ('lab', 'host') or not secrets.compare_digest(request.headers.get('x-sensor-key', ''), live.key):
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
    await run_in_threadpool(live.feeds[name].add, packets, dropped)
    return {'ok': True}


def _packet(row) -> Packet:
    when, src, dst, protocol, sport, dport, flags, size, payload = row
    if protocol not in PacketTable.PROTOCOLS or not (isinstance(src, str) and isinstance(dst, str) and len(src) <= 45 and len(dst) <= 45):
        raise ValueError
    if not abs(float(when) - time.time()) <= 3600:  # written this way round so that "not a number" fails too
        raise ValueError
    return Packet(float(when), src, dst, protocol, int(sport) & 0xFFFF, int(dport) & 0xFFFF, int(flags) & 0xFF, min(max(int(size), 0), 1_000_000), min(max(int(payload), 0), 1_000_000))
