FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv/ids

COPY backend/requirements-foundation.txt ./
RUN pip install --no-cache-dir -r requirements-foundation.txt

COPY backend/app/__init__.py backend/app/foundation.py backend/app/observability.py backend/app/jobs.py backend/app/job_routes.py backend/app/ids_pipeline.py backend/app/knowledge.py backend/app/findings.py ./app/
COPY backend/data/knowledge.json ./data/
COPY backend/app/backup.py backend/app/evaluate.py ./app/
COPY backend/app/tool_reports.py backend/app/live_capture.py backend/app/live_routes.py ./app/
RUN install -d -o 10001 -g 10001 /var/lib/ids

USER 10001:10001
EXPOSE 9000
CMD ["python", "-m", "uvicorn", "app.foundation:app", "--host", "0.0.0.0", "--port", "9000", "--no-access-log", "--no-proxy-headers"]

FROM runtime AS test
USER root
COPY backend/requirements-test.txt ./
RUN pip install --no-cache-dir -r requirements-test.txt
COPY backend/tests/ ./tests/
USER 10001:10001
CMD ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]

FROM runtime AS production
