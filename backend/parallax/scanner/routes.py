"""Systems and their checks over HTTP."""

import json
import time
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from ..service import LAB_RUNNER, REPORT_LIMIT, pdf, read_file, state
from ..store import new_id
from . import assessment, imports, ports, report, scope, web, zap

MOST_CHECKS = 20
WEB_PORTS = (80, 443, 8080, 8443)
FULL = f'This system already has {MOST_CHECKS} checks. Remove one you no longer need.'
GONE = 'This system no longer exists.'
router = APIRouter(prefix='/api/systems')


def seed(folder: Path):
    """Real checks of the practice lab's decoy, matched again so that an updated archive is used."""
    scans = json.loads((folder / 'scans.json').read_text(encoding='utf-8'))
    for s in scans:
        if s['kind'] == 'ports':
            s['weaknesses'] = ports.weaknesses(s['services'])
    state.store.systems.create('Practice lab decoy', 'demo', target=scans[0]['target'], address=scans[0]['address'], scans=scans, problem=None)


def system(key: str) -> dict:
    item = state.store.systems.get(key)
    if item is None:
        raise HTTPException(404, GONE)
    return item


def find(target: str, address: str) -> dict | None:
    """A system is listed once, however often it is checked."""
    return next((s for s in state.store.systems.all() if (address and s['address'] == address) or s['target'].lower() == target.lower()), None)


@router.get('')
def systems():
    rows = []
    for item in state.store.systems.all():
        s = assessment.build(item)
        levels = [w['severity'] for w in s['weaknesses']]
        rows.append({k: item[k] for k in ('id', 'title', 'origin', 'updated', 'target', 'address', 'problem')} | {
            'headline': s['headline'], 'risk': s['risk'], 'doors': sum(d['port'] > 0 for d in s['doors']), 'severities': {k: levels.count(k) for k in assessment.ORDER if k in levels},
            'checks': len(item['scans']), 'next': next((f['title'] for f in s['fixes'] if not f['alternative']), None), 'job': state.jobs.running(item['id'])})
    return rows


@router.get('/practice')
def practice():
    """The one system that is always safe to check, when the lab is running."""

    return {'address': scope.DECOY if LAB_RUNNER else None, 'zap': zap.available(), 'public_targets': scope.public_allowed()}


@router.get('/{key}')
def read(key: str):
    item = system(key)
    return {k: item[k] for k in ('id', 'title', 'origin', 'created', 'updated', 'target', 'address', 'problem')} | {'assessment': assessment.build(item), 'job': state.jobs.running(key), 'zap': zap.available()}


# ---- checks ----

class Check(BaseModel):
    target: str = Field('', max_length=255)
    checks: list[Literal['ports', 'web', 'zap']] = Field(['ports', 'web'], min_length=1, max_length=3)
    mode: Literal['quick', 'full'] = 'quick'
    confirmed: bool = False


def _allowed(body: Check, text: str) -> scope.Target:
    if not body.confirmed:
        raise HTTPException(422, 'Confirm that you own this system or have permission to check it.')
    if 'zap' in body.checks and not zap.available():
        raise HTTPException(409, 'ZAP is not running. Start it with the steps in the guide, or use the website check.')
    try:
        return scope.resolve(text)
    except scope.ScopeError as error:
        raise HTTPException(422, str(error)) from None


def _add(key: str, scan: dict):
    def edit(item):
        item['scans'].append(scan)
        item.update(problem=None, address=item['address'] or scan['address'], target=item['target'] or scan['target'])
    if state.store.systems.change(key, edit) is None:
        raise ports.ScanError('The system was removed while this was running.')


def _ports(target: scope.Target, mode: str, progress) -> dict:
    progress(f'Looking for open doors on {target.host}')
    found = ports.scan(target, mode)
    progress('Checking for known flaws')
    return {'kind': 'ports', 'name': 'Port scan', 'mode': mode, 'services': found['services'], 'weaknesses': ports.weaknesses(found['services']), 'covered': found['covered'], 'incomplete': found['incomplete']}


def _website(target: scope.Target, kind: str, services: list[dict] | None, progress) -> dict | None:
    """`services` is what a port scan just found. With it, a system without a website is not an error."""
    port = target.port
    if port is None and target.scheme is None and services is not None:
        open_web = [s['port'] for s in services if 'http' in s['name'] or s['port'] in WEB_PORTS]
        if not open_web:
            return None
        port = next((p for p in WEB_PORTS if p in open_web), open_web[0])
    secure = target.scheme == 'https' or port in (443, 8443)
    port = port or (443 if secure else 80)
    if kind == 'web':
        progress(f'Visiting pages on {target.host}')
        found = web.check(target, port, secure)
        if found.get('error'):
            raise ports.ScanError(found['error'])
        return {'kind': 'web', 'name': 'Website check', 'services': [], 'weaknesses': found['weaknesses'], 'pages': found['pages'], 'site': found['site'], 'covered': f'{len(found["pages"])} pages', 'incomplete': not found['finished']}
    found = zap.scan(target, port, secure, progress)
    return {'kind': 'zap', 'name': 'ZAP scan', 'services': [], 'weaknesses': found['weaknesses'], 'site': found['site'], 'covered': 'pages ZAP could reach', 'incomplete': not found['finished']}


def _run(key: str, target: scope.Target, body: Check, progress):
    services = None
    try:
        for kind in (k for k in ('ports', 'web', 'zap') if k in body.checks):
            row = _ports(target, body.mode, progress) if kind == 'ports' else _website(target, kind, services, progress)
            if row is None:
                continue
            services = row['services'] if kind == 'ports' else services
            row['weaknesses'], row['shortened'] = ports.bounded(row['weaknesses'])
            _add(key, {**row, 'target': target.host, 'address': target.address, 'added': time.time()})
    except ports.ScanError as error:
        # Kept with the system, so a failed check is still visible after the page is closed.
        problem = {'text': str(error), 'when': time.time()}
        state.store.systems.change(key, lambda item: item.update(problem=problem))
        raise


def _begin(key: str, target: scope.Target, body: Check) -> dict:
    if state.jobs.running(key):
        raise HTTPException(409, 'A check of this system is already running.')
    return {'id': key, 'job': state.jobs.start('check', key, lambda progress: _run(key, target, body, progress), (ports.ScanError,))}


@router.post('', status_code=202)
def check_new(body: Check):
    target = _allowed(body, body.target)
    item = find(target.host, target.address)
    if item and len(item['scans']) >= MOST_CHECKS:
        raise HTTPException(409, FULL)
    if item:
        return _begin(item['id'], target, body)
    key = new_id()
    state.store.systems.create(target.host, 'check', key, target=target.host, address=target.address, scans=[], problem=None)
    try:
        return _begin(key, target, body)
    except BaseException:
        state.store.systems.delete(key)
        raise


@router.post('/{key}/checks', status_code=202)
def check_again(key: str, body: Check):
    item = system(key)
    if len(item['scans']) >= MOST_CHECKS:
        raise HTTPException(409, FULL)
    target = _allowed(body, body.target or item['target'] or item['address'])
    if item['address'] and target.address != item['address'] and target.host.lower() != item['target'].lower():
        raise HTTPException(409, f'That is a different system. This one is {item["target"]}. Check the other from the scanner page.')
    return _begin(key, target, body)


@router.delete('/{key}/checks/{number}')
def remove_check(key: str, number: int):
    def edit(item):
        if not 1 <= number <= len(item['scans']):
            raise HTTPException(404, 'That check is no longer here.')
        del item['scans'][number - 1]
    if state.store.systems.change(key, edit) is None:
        raise HTTPException(404, GONE)
    return {'ok': True}


# ---- reports from other tools ----

async def _read_report(file: UploadFile) -> dict:
    data, name = await read_file(file, REPORT_LIMIT)
    try:
        found = await run_in_threadpool(imports.read, data)
    except ports.ScanError as error:
        raise HTTPException(422, str(error)) from None
    weak, shortened = ports.bounded(found['weaknesses'])
    return {'kind': 'import', 'name': found['source'], 'file': name, 'services': found['services'], 'weaknesses': weak, 'shortened': shortened, 'covered': f'what is in {name}',
            'target': found['address'], 'address': found['address'], 'added': time.time()}


@router.post('/report', status_code=201)
async def report_new(file: UploadFile = File(), name: str = Form('', max_length=120)):
    """A report names its system itself, or the person does."""
    scan, name = await _read_report(file), name.strip()
    target = scan['target'] or name or scan['file']
    item = find(target, scan['address'])
    if item is None:
        item = state.store.systems.create(name or target, 'report', target=target, address=scan['address'], scans=[], problem=None)
    if len(item['scans']) >= MOST_CHECKS:
        raise HTTPException(409, FULL)
    _add(item['id'], scan | {'target': target})
    return {'id': item['id'], 'weaknesses': len(scan['weaknesses']), 'services': len(scan['services'])}


@router.post('/{key}/reports', status_code=201)
async def report_add(key: str, file: UploadFile = File(), same: bool = Form(False)):
    item = system(key)
    if len(item['scans']) >= MOST_CHECKS:
        raise HTTPException(409, FULL)
    scan = await _read_report(file)
    if scan['address'] and item['address'] and scan['address'] not in (item['address'], item['target']) and not same:
        raise HTTPException(409, f'This report is about {scan["address"]}, and this system is {item["address"]}. Tick "It is the same system" if one machine has both addresses.')
    _add(key, scan | {'target': item['target'], 'address': item['address'] or scan['address']})
    return {'id': key, 'weaknesses': len(scan['weaknesses']), 'services': len(scan['services'])}


# ---- one system ----

class Title(BaseModel):
    title: str = Field(min_length=1, max_length=120)


@router.patch('/{key}')
def rename(key: str, body: Title):
    if state.store.systems.change(key, lambda item: item.update(title=body.title.strip() or item['title'])) is None:
        raise HTTPException(404, GONE)
    return {'ok': True}


@router.delete('/{key}')
def delete(key: str):
    if not state.store.systems.delete(key):
        raise HTTPException(404, GONE)
    return {'ok': True}


class Plan(BaseModel):
    fixes: list[str] = Field(max_length=200)


@router.post('/{key}/simulate')
def simulate(key: str, body: Plan):
    return assessment.build(system(key), body.fixes)['plan']


@router.get('/{key}/report.pdf')
def report_pdf(key: str):
    item = system(key)
    return pdf(report.render(item, assessment.build(item)), item['title'])
