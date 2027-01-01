FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends nmap && rm -rf /var/lib/apt/lists/*
WORKDIR /lab
COPY lab/*.py sensor/sensor.py ./
COPY backend/parallax/__init__.py ./parallax/
COPY backend/parallax/ids/__init__.py backend/parallax/ids/packets.py ./parallax/ids/
CMD ["python", "runner.py"]
