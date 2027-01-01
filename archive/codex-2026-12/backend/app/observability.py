"""Structured request events for the Compose API."""

import json
import logging
import sys
from datetime import UTC, datetime


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = {
            'timestamp': datetime.fromtimestamp(record.created, UTC).isoformat(),
            'level': record.levelname,
            'service': 'api',
            'event': record.getMessage(),
        }
        event.update(getattr(record, 'fields', {}))
        return json.dumps(event, separators=(',', ':'))


def request_logger() -> logging.Logger:
    logger = logging.getLogger('ids.api')
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
