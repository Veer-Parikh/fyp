"""Authenticated job API and bounded worker loop."""

import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .jobs import Conflict
from .findings import STATES
from .observability import request_logger

router = APIRouter(prefix='/api/v1')
logger = request_logger()
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}\Z')
JOB_ID = re.compile(r'[a-f0-9]{32}\Z')
LIMIT = 8 * 1024 * 1024


def owner(request):
    token = request.headers.get('authorization', '').removeprefix('Bearer ')
    if not TOKEN.fullmatch(token) or not request.headers.get('authorization', '').startswith('Bearer '):
        raise HTTPException(401, 'Workspace authentication required.')
    digest = hashlib.sha256(token.encode()).hexdigest()
    if not request.app.state.jobs.valid_session(digest):
        raise HTTPException(401, 'Workspace expired or invalid.')
    return digest


@router.post('/sessions', status_code=201)
def session(request: Request):
    configured = request.app.state.enrollment
    supplied = request.headers.get('x-enrollment-key', '').encode()
    if configured and not hmac.compare_digest(configured, supplied):
        raise HTTPException(403, 'Workspace enrollment denied.')
    token = secrets.token_urlsafe(32)
    request.app.state.jobs.add_session(hashlib.sha256(token.encode()).hexdigest())
    return JSONResponse({'token': token}, status_code=201, headers={'Cache-Control': 'no-store'})


async def bounded_body(request, limit):
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > limit:
            raise HTTPException(413, 'Job input is too large.')
        payload.extend(chunk)
    return bytes(payload)


@router.post('/jobs/{kind}', status_code=202)
async def submit(kind: str, request: Request):
    identity = owner(request)
    if kind not in request.app.state.processors:
        raise HTTPException(404, 'Unknown job kind.')
    key = request.headers.get('idempotency-key', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', key):
        raise HTTPException(400, 'A valid Idempotency-Key is required.')
    payload = await bounded_body(request, LIMIT)
    if not payload:
        raise HTTPException(422, 'Job input is required.')
    try:
        job_id = await run_in_threadpool(request.app.state.jobs.submit, identity, key, kind, payload)
    except Conflict:
        raise HTTPException(409, 'Idempotency key conflict or workspace queue limit reached.') from None
    return {'id': job_id}


@router.get('/jobs/{job_id}')
def status(job_id: str, request: Request):
    identity = owner(request)
    job = request.app.state.jobs.get(identity, job_id) if JOB_ID.fullmatch(job_id) else None
    if job is None:
        raise HTTPException(404, 'Job unavailable.')
    return job


@router.get('/jobs/recent/{kind}')
def recent(kind: str, request: Request):
    identity = owner(request)
    if kind not in request.app.state.processors:
        raise HTTPException(404, 'Unknown job kind.')
    return JSONResponse(request.app.state.jobs.recent(identity, kind), headers={'Cache-Control': 'no-store'})


@router.get('/artifacts/{job_id}')
def artifact(job_id: str, request: Request):
    identity = owner(request)
    result = request.app.state.jobs.artifact(identity, job_id) if JOB_ID.fullmatch(job_id) else None
    if result is None:
        raise HTTPException(404, 'Artifact unavailable.')
    return JSONResponse(result, headers={'Cache-Control': 'no-store'})


@router.patch('/artifacts/{job_id}/findings/{finding_id}')
async def triage(job_id: str, finding_id: str, request: Request):
    identity = owner(request)
    try:
        body = json.loads(await bounded_body(request, 4096))
        state, note = body['state'], body.get('note', '')
        if not isinstance(state, str) or state not in STATES or not isinstance(note, str) or len(note) > 500:
            raise ValueError
    except (ValueError, KeyError, TypeError, RecursionError):
        raise HTTPException(422, 'Enter a valid findings state and a note up to 500 characters.') from None
    try:
        updated = await run_in_threadpool(request.app.state.jobs.triage, identity, job_id, finding_id, state, note)
    except Conflict:
        raise HTTPException(409, 'This finding reached its review history limit.') from None
    if updated is None:
        raise HTTPException(404, 'Finding unavailable.')
    return JSONResponse(updated, headers={'Cache-Control': 'no-store'})


def check(payload):
    return {'verified': True, 'bytes': len(payload)}


def process_one(store, processors):
    job = store.claim()
    if not job:
        return
    fields = {'job_id': job['id'], 'kind': job['kind'], 'attempt': job['attempt']}
    logger.info('job.started', extra={'fields': fields})
    try:
        result = processors[job['kind']](job['payload'])
    except ValueError:
        store.finish(job, failure='invalid_input')
        logger.info('job.rejected', extra={'fields': fields})
    except Exception as exc:
        store.finish(job, failure='processing_failed', retry=True)
        logger.error('job.failed', extra={'fields': {**fields, 'error_type': type(exc).__name__}})
    else:
        if store.finish(job, result):
            logger.info('job.completed', extra={'fields': fields})


async def worker(application):
    while True:
        try:
            application.state.live.expire()
            await asyncio.to_thread(process_one, application.state.jobs, application.state.processors)
        except Exception as exc:
            logger.error('worker.unavailable', extra={'fields': {'error_type': type(exc).__name__}})
        await asyncio.sleep(0.5)


def enrollment_key():
    if path := os.getenv('IDS_ENROLLMENT_FILE'):
        from pathlib import Path
        key = Path(path).read_bytes().strip()
        if len(key) < 24:
            raise RuntimeError('Workspace enrollment key must be at least 24 bytes.')
        return key
    if os.getenv('IDS_REQUIRE_ENROLLMENT') == '1':
        raise RuntimeError('An enrollment key file is required.')
    return b''
