"""What the routes of both tools share: the store, running jobs and file uploads."""

import os
import re

from fastapi import HTTPException, Response, UploadFile

from .store import Jobs, Store

CAPTURE_LIMIT, REPORT_LIMIT = 200_000_000, 20_000_000
LAB_RUNNER = os.getenv('LAB_RUNNER_URL', '')


class State:
    store: Store
    jobs: Jobs


state = State()


def too_large(limit: int) -> HTTPException:
    return HTTPException(413, f'This file is larger than {limit // 1_000_000} MB. Split it or export a shorter period.')


async def read_file(file: UploadFile, limit: int) -> tuple[bytes, str]:
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise too_large(limit)
    if not data:
        raise HTTPException(422, 'This file is empty.')
    return data, re.sub(r'[^\w .()-]', '_', (file.filename or 'file').replace('\\', '/').split('/')[-1])[:80]


def pdf(data: bytes, title: str) -> Response:
    name = re.sub(r'[^A-Za-z0-9]+', '-', title).strip('-').lower() or 'report'
    return Response(data, media_type='application/pdf', headers={'Content-Disposition': f'inline; filename="parallax-{name}.pdf"'})
