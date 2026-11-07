"""Logging rules that protect the privacy promise."""

import json
import logging

from app.core.logging import JsonFormatter, configure_logging


def test_httpx_logger_is_silenced() -> None:
    """httpx logs every outbound request at INFO with the full URL.

    Our URLs carry the session id (`/internal/sessions/{id}/usage`), and we do not keep session ids
    in the clear anywhere — the audit row stores sha256 of the id for exactly that reason. Without
    this, every purge wrote the session id into the log.
    """
    configure_logging("INFO")
    assert logging.getLogger("httpx").level >= logging.WARNING


def test_the_formatter_drops_unknown_extra_keys() -> None:
    """The formatter is an allow-list: only the known fields reach stdout."""
    record = logging.LogRecord("test", logging.INFO, __file__, 1, "hello", None, None)
    record.method = "GET"
    record.secret_thing = "must not appear"

    payload = json.loads(JsonFormatter().format(record))

    assert payload["message"] == "hello"
    assert payload["method"] == "GET"
    assert "secret_thing" not in payload
