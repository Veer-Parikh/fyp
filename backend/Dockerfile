FROM python:3.12-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends nmap libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/parallax
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM base AS dev
RUN pip install --no-cache-dir pytest

FROM base AS production
COPY parallax/ ./parallax/
COPY data/ ./data/
RUN python -m parallax.knowledge build data /srv/parallax/archive.sqlite \
 && install -d -o 10001 -g 10001 /data /run/parallax
ENV PARALLAX_ARCHIVE=/srv/parallax/archive.sqlite PARALLAX_DATA=/data
USER 10001:10001
EXPOSE 9000
CMD ["python", "-m", "uvicorn", "parallax.api:app", "--host", "0.0.0.0", "--port", "9000", "--no-access-log"]
