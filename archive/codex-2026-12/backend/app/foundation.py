"""Credential-free FastAPI runtime for the Docker foundation."""

import asyncio
import os
from contextlib import suppress
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, StringConstraints

from .observability import request_logger
from .jobs import JobStore
from .ids_pipeline import analyze_capture
from .findings import import_findings
from .knowledge import answer_sections, load_knowledge, retrieve_evidence
from .job_routes import check, enrollment_key, router, worker
from .live_capture import LiveCaptures
from .live_routes import router as live_router

log = request_logger()
CORPUS = Path(__file__).resolve().parents[1] / 'data' / 'knowledge.json'
REQUEST_ID = 'X-Request-ID'


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.knowledge = load_knowledge(CORPUS)
    application.state.live = LiveCaptures()
    application.state.jobs = JobStore(Path(os.getenv('IDS_DB_PATH', 'data/workspace.db')))
    application.state.jobs.initialize()
    application.state.enrollment = enrollment_key()
    application.state.processors = {'check': check, 'capture': analyze_capture, 'findings': import_findings}
    task = asyncio.create_task(worker(application))
    log.info('api.ready')
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title='IDS XAI Suite', lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(router)
app.include_router(live_router)


class Question(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Answer(BaseModel):
    response: str
    category: str
    context_used: bool
    source: str | None = None
    citations: list[dict[str, str | int]] = Field(default_factory=list)
    sections: list[dict[str, str | list[str]]] = Field(default_factory=list)


@app.middleware('http')
async def log_request(request: Request, call_next):
    request_id = uuid4().hex
    started = perf_counter()
    fields = {'request_id': request_id}
    try:
        response = await call_next(request)
    except Exception as exc:
        fields['error_type'] = type(exc).__name__
        response = JSONResponse({'detail': 'Internal server error.'}, status_code=500)

    response.headers[REQUEST_ID] = request_id
    route = request.scope.get('route')
    fields.update(
        route=getattr(route, 'path', '<unmatched>'),
        method=request.method if request.method in {'GET', 'HEAD', 'POST', 'OPTIONS'} else 'OTHER',
        status=response.status_code,
        duration_ms=round((perf_counter() - started) * 1000, 2),
    )
    write_event = log.error if response.status_code >= 500 else log.info
    write_event('http.request', extra={'fields': fields})
    return response


@app.exception_handler(RequestValidationError)
async def invalid_question(_request: Request, _exc: RequestValidationError):
    return JSONResponse({'detail': 'Enter a question between 1 and 2000 characters.'}, status_code=422)


@app.get('/health/live')
def live():
    return {'status': 'ok'}


@app.get('/health/ready')
def ready(request: Request):
    if not getattr(request.app.state, 'knowledge', None):
        raise HTTPException(status_code=503, detail='Knowledge preview is unavailable.')
    with request.app.state.jobs.connect() as db:
        db.execute('SELECT id FROM jobs LIMIT 1').fetchone()
    return {'status': 'ready'}


@app.get('/health/metrics')
def metrics(request: Request):
    counts = request.app.state.jobs.counts()
    lines = ['# HELP ids_jobs Number of retained jobs by state.', '# TYPE ids_jobs gauge']
    lines.extend(
        f'ids_jobs{{state="{state}"}} {counts.get(state, 0)}'
        for state in ('queued', 'running', 'succeeded', 'failed')
    )
    return PlainTextResponse('\n'.join(lines) + '\n', headers={'Cache-Control': 'no-store'})


@app.post('/api/chat')
def answer_question(question: Question, request: Request) -> Answer:
    evidence = retrieve_evidence(request.app.state.knowledge, question.message)
    if not evidence:
        return Answer(
            response='I did not find a strong match in the knowledge library. Try naming the control, risk, or configuration you want to understand.',
            category='General',
            context_used=False,
        )

    sections = answer_sections(evidence, question.message)
    return Answer(
        response='\n\n'.join(section['text'] for section in sections),
        category=evidence[0]['id'],
        context_used=True,
        source=evidence[0]['title'],
        citations=[{key: card[key] for key in ('id', 'title', 'revision', 'url', 'sha256')} for card in evidence],
        sections=sections,
    )
