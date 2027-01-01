"""The HTTP interface. Only the web container talks to it.

This is the one place that knows both tools. It mounts their routes side by side and hands the
assistant the facts of the one record that is open. Nothing here combines them.
"""

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from . import knowledge, service
from .chat import assistant
from .ids import answers as recording_answers, incident, routes as ids
from .scanner import answers as system_answers, assessment, routes as scanner
from .service import state, too_large
from .store import DATA, Busy, Jobs, Store

LAB_NETWORK = '10.77.0.'
DEMO = Path(__file__).parents[1] / 'data' / 'demo'


def seed():
    marker = DATA / 'seeded'
    if marker.exists() or not (DEMO / 'capture.pcap').exists():
        return
    ids.seed(DEMO)
    scanner.seed(DEMO)
    marker.write_text('yes')


@asynccontextmanager
async def lifespan(_):
    state.store, state.jobs = Store(), Jobs()
    ids.start()
    await run_in_threadpool(seed)
    yield
    ids.stop()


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
            if read > service.CAPTURE_LIMIT + 1_000_000:
                raise too_large(service.CAPTURE_LIMIT)
            return message
        await self.inner(request, counted, send)


app.add_middleware(Guard)
app.include_router(ids.router)
app.include_router(scanner.router)


@app.exception_handler(Busy)
async def busy(_, error):
    return Response(json.dumps({'detail': str(error)}), 429, media_type='application/json')


@app.get('/api/health')
def health():
    return {'ok': True}


@app.get('/api/jobs/{key}')
def job(key: str):
    found = state.jobs.get(key)
    if found is None:
        raise HTTPException(404, 'This was interrupted, probably by a restart. Start it again.')
    return found


# ---- the assistant ----

class Open(BaseModel):
    kind: Literal['recording', 'system']
    id: str = Field(max_length=40)


class Message(BaseModel):
    role: Literal['you', 'assistant']
    text: str = Field(max_length=20_000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Message] = Field([], max_length=40)
    open: Open | None = None
    gemini: bool = False


def opened(what: Open | None) -> assistant.Record | None:
    """The facts of one record, from the tool it belongs to."""
    if what is None:
        return None
    if what.kind == 'recording':
        item = ids.recording(what.id)
        told = incident.build(item['analysis'])
        return assistant.Record('recording', item['title'], recording_answers.facts(item, told), lambda q: recording_answers.answer(q, told), recording_answers.suggestions(told))
    item = scanner.system(what.id)
    found = assessment.build(item)
    return assistant.Record('system', item['title'], system_answers.facts(item, found), lambda q: system_answers.answer(q, found), system_answers.suggestions(found))


@app.post('/api/chat')
def chat(body: Question):
    if not body.question.strip():
        raise HTTPException(422, 'Type a question first.')
    return assistant.reply(body.question.strip(), [m.model_dump() for m in body.history], opened(body.open), body.gemini)


@app.get('/api/chat')
def chat_start(kind: Literal['recording', 'system'] | None = None, id: str = ''):
    record = opened(Open(kind=kind, id=id)) if kind else None
    return {'gemini': bool(os.getenv('GEMINI_API_KEY')), 'covers': knowledge.COVERAGE, 'record': {'noun': record.noun, 'title': record.title} if record else None, 'suggestions': assistant.openers(record)}
