"""Owner-authenticated dashboard and write-only collector pairing."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .job_routes import TOKEN, bounded_body, owner
from .live_capture import PacketBatch

router = APIRouter(prefix='/api/v1/live')
NO_STORE = {'Cache-Control': 'no-store'}


@router.post('/start')
def start(request: Request):
    identity = owner(request)
    try:
        key = request.app.state.live.start(identity)
    except OverflowError:
        raise HTTPException(409, 'A session is already active or live capture capacity is full.') from None
    return JSONResponse({'key': key}, status_code=201, headers=NO_STORE)


@router.get('/snapshot')
def snapshot(request: Request):
    return JSONResponse(request.app.state.live.snapshot(owner(request)), headers=NO_STORE)


@router.post('/stop')
def stop(request: Request):
    request.app.state.live.stop(owner(request))
    return JSONResponse({'status': 'idle'}, headers=NO_STORE)


@router.post('/ingest')
async def ingest(request: Request):
    key = request.headers.get('x-capture-key', '')
    if not TOKEN.fullmatch(key):
        raise HTTPException(403, 'Capture key is invalid or expired.')
    data = await bounded_body(request, 48 * 1024)
    try:
        batch = PacketBatch.model_validate_json(data)
    except ValidationError:
        raise HTTPException(422, 'Invalid packet metadata batch.') from None
    try:
        accepted = request.app.state.live.ingest(key, batch)
    except OverflowError:
        raise HTTPException(429, 'Packet metadata batch rate exceeded.') from None
    if not accepted:
        raise HTTPException(403, 'Capture key is invalid, expired or no longer active.')
    return JSONResponse({'accepted': len(batch.packets)}, headers=NO_STORE)
