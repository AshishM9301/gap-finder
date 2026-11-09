"""The worker body: claim the job, emit events, finish it.

There is no analysis handler yet (T-024/T-025/T-026 build it); the default handler emits a single
"not wired yet" step and finishes the job `done`. A real handler is passed by the tests today and
by the pipeline tomorrow.
"""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.events.writer import emit_event
from app.queue.models import Job
from app.queue.redis import redis_client

TERMINAL_STATUSES = frozenset({"done", "failed", "cancelled"})


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class JobContext:
    db: AsyncSession
    redis: Redis
    job: Job

    async def emit(
        self,
        *,
        step: str,
        status: str,
        message: str,
        payload: dict[str, Any] | None = None,
    ):
        return await emit_event(
            self.db,
            self.redis,
            job_id=self.job.id,
            step=step,
            status=status,
            message=message,
            payload=payload,
        )


Handler = Callable[[JobContext], Awaitable[None]]


async def process_job(job_id: uuid.UUID, *, handler: Handler | None = None) -> None:
    settings = get_settings()
    redis = redis_client()

    try:
        async with async_session_factory() as db:
            job = await db.get(Job, job_id)
            if job is None or job.status in TERMINAL_STATUSES:
                return

            job.status = "running"
            job.attempt += 1
            job.step = "starting"
            job.progress_pct = 5
            job.lease_until = utcnow() + timedelta(seconds=settings.job_lease_seconds)
            await db.commit()
            await db.refresh(job)

            context = JobContext(db=db, redis=redis, job=job)
            await context.emit(step="starting", status="started", message="Job started.")

            try:
                if handler is None:
                    await context.emit(
                        step="placeholder",
                        status="info",
                        message="The analysis pipeline is not wired yet.",
                        payload={},
                    )
                else:
                    await handler(context)

                job = await db.get(Job, job_id)
                if job is not None:
                    job.status = "done"
                    job.step = "done"
                    job.progress_pct = 100
                    job.finished_at = utcnow()
                    job.lease_until = None
                    await db.commit()
                await context.emit(
                    step="done",
                    status="ok",
                    message="Analysis complete.",
                    payload={"progress_pct": 100},
                )
            except Exception as error:
                await db.rollback()
                job = await db.get(Job, job_id)
                if job is not None:
                    job.status = "failed"
                    job.step = "failed"
                    job.progress_pct = 100
                    job.error = "The analysis failed."
                    job.finished_at = utcnow()
                    job.lease_until = None
                    await db.commit()
                await context.emit(
                    step="failed",
                    status="failed",
                    message="The analysis failed.",
                    payload={"error_class": type(error).__name__},
                )
    finally:
        await redis.aclose()
