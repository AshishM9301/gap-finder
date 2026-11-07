"""Structured JSON logs.

Privacy rule (AGENTS.md §2 rule 7): a log line may never contain user content. This formatter is an
allow-list: only the fields below plus a static, code-authored message ever reach stdout. Unknown
`extra={...}` keys are dropped, and exceptions log their type but not their message or traceback
(a provider/database error message can embed request data).
"""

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

    # uvicorn installs its own plain-text handlers; send them through the JSON formatter instead.
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True

    # httpx logs every outbound request at INFO with the full URL — and our URLs carry the session
    # id (`/internal/sessions/{id}/usage`). We do not keep session ids in the clear anywhere, so
    # that logger is silenced. Our own request line already records the outcome.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    # The access line carries the client IP and user agent, which we do not keep. The request-id
    # middleware already logs a safe line without either.
    logging.getLogger("uvicorn.access").disabled = True
