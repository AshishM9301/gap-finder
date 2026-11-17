"""Structured JSON logs. Same privacy rule as the api service: allow-list only, no user content,
no exception message (it can embed request data), no client IP / user agent."""

import json
import logging
import sys
from contextvars import ContextVar
from typing import Any

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_ALLOWED_EXTRA = frozenset(
    {
        "event",
        "method",
        "path",
        "status_code",
        "duration_ms",
        "service",
        "version",
        "role",
        "provider",
        "model",
        "base_url",
        # The worker's failure line: which job died, in which step, with which error CLASS. The
        # class is a type name, never a message - a message can carry the document's text.
        "job_id",
        "step",
        "error_class",
    }
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        for key in _ALLOWED_EXTRA:
            value = record.__dict__.get(key)
            if value is not None:
                payload[key] = value
        if record.exc_info and record.exc_info[0] is not None:
            payload["exc_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())

    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True

    # httpx logs every outbound request at INFO with the full URL. Keep it out of our logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    # The access line carries the client IP and user agent; we do not keep either.
    logging.getLogger("uvicorn.access").disabled = True
