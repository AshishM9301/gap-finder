"""Ask the AI service for a session's usage totals, and for its purge.

The API never reads the AI service's tables (AD-002/AD-005). Both calls are defensive: a missing
endpoint (T-023) or a down AI service must never block the local purge — the audit row just carries
zeros for the AI-owned figures.
"""

import logging
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from uuid import UUID

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SessionUsage:
    job_count: int = 0
    tokens_used: int = 0
    cost_usd: Decimal = Decimal("0")


def _base_url() -> str:
    return get_settings().ai_service_url.rstrip("/")


async def fetch_session_usage(session_id: UUID) -> SessionUsage:
    url = f"{_base_url()}/internal/sessions/{session_id}/usage"
    try:
        async with httpx.AsyncClient(timeout=get_settings().dependency_timeout_seconds) as client:
            response = await client.get(url)
    except Exception:
        return SessionUsage()

    if response.status_code != 200:
        return SessionUsage()

    try:
        data = response.json()
        return SessionUsage(
            job_count=int(data.get("job_count", 0) or 0),
            tokens_used=int(data.get("tokens_used", 0) or 0),
            cost_usd=Decimal(str(data.get("cost_usd", "0") or "0")),
        )
    except (ValueError, TypeError, AttributeError, InvalidOperation):
        return SessionUsage()


async def purge_ai_session(session_id: UUID) -> None:
    url = f"{_base_url()}/internal/sessions/{session_id}/purge"
    try:
        async with httpx.AsyncClient(timeout=get_settings().dependency_timeout_seconds) as client:
            response = await client.post(url)
    except Exception:
        logger.warning("ai_purge_unavailable")
        return

    if response.status_code >= 400:
        logger.warning("ai_purge_unavailable", extra={"status_code": response.status_code})


async def ai_session_is_running(session_id: UUID) -> bool:
    """Ask the AI service whether a job is in flight for this session.

    Forward contract (Q2/T-023): `{"running": bool}`. Any failure — 404, timeout, garbage —
    answers False so the purge fails closed (AD-015).
    """
    url = f"{_base_url()}/internal/sessions/{session_id}/running"
    try:
        async with httpx.AsyncClient(timeout=get_settings().dependency_timeout_seconds) as client:
            response = await client.post(url)
    except Exception:
        return False

    if response.status_code != 200:
        return False

    try:
        return bool(response.json().get("running", False))
    except (ValueError, AttributeError):
        return False
