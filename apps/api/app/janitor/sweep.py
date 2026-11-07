"""The orphan sweep.

Every `janitor_interval_seconds` (60 s by default) it purges:
  * sessions past `delete_after` whose beacon never arrived, and
  * sessions left in `status = deleting` by a crashed purge.

It never raises out of the loop: one bad session must not stop the rest.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, or_, select

from app.db.models import Session as SessionRow
from app.db.session import async_session_factory
from app.services.session_purge import purge_session
from app.services.usage import ai_session_is_running
from app.storage.base import Storage

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class JanitorSnapshot:
    last_swept_at: datetime | None
    rows_swept: int
    failures: int
    running: bool


@dataclass
class _State:
    last_swept_at: datetime | None = None
    rows_swept: int = 0
    failures: int = 0
    running: bool = False


_state = _State()


def janitor_snapshot() -> JanitorSnapshot:
    return JanitorSnapshot(
        last_swept_at=_state.last_swept_at,
        rows_swept=_state.rows_swept,
        failures=_state.failures,
        running=_state.running,
    )


async def _due_session_ids() -> list[UUID]:
    now = datetime.now(UTC)
    async with async_session_factory() as db:
        rows = await db.scalars(
            select(SessionRow.id).where(
                or_(
                    SessionRow.status == "deleting",
                    and_(
                        SessionRow.status == "active",
                        or_(
                            SessionRow.delete_after <= now,
                            SessionRow.hard_expires_at <= now,
                        ),
                    ),
                )
            )
        )
        return list(rows.all())


async def _job_running(session_id: UUID) -> bool:
    """Deferral question (AD-015). Ask first; any error means "proceed" (fail closed)."""
    try:
        return await ai_session_is_running(session_id)
    except Exception:
        return False


async def sweep_once(*, storage: Storage | None = None) -> int:
    """Purge every due session once. Returns how many were actually swept this tick."""
    swept = 0
    failures = 0

    for session_id in await _due_session_ids():
        try:
            if await _job_running(session_id):
                # Deferred: the analysis gets another tick to land. Not counted as swept.
                continue
            await purge_session(session_id, storage=storage)
            swept += 1
        except Exception:
            failures += 1
            logger.exception("janitor_purge_failed")

    _state.last_swept_at = datetime.now(UTC)
    _state.rows_swept = swept
    _state.failures = failures
    return swept


async def run_janitor(stop: asyncio.Event, interval_seconds: int) -> None:
    _state.running = True
    try:
        while not stop.is_set():
            try:
                await sweep_once()
            except Exception:
                logger.exception("janitor_sweep_failed")

            try:
                await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
            except TimeoutError:
                pass
    finally:
        _state.running = False
