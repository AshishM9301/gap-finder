"""The `job_events` writer. `seq` is assigned under a per-job row lock, so it is gap-free."""

import uuid
from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.publisher import publish_event
from app.queue.models import Job, JobEvent


def utcnow() -> datetime:
    return datetime.now(UTC)


async def emit_event(
    db: AsyncSession,
    redis: Redis,
    *,
    job_id: uuid.UUID,
    step: str,
    status: str,
    message: str,
    payload: dict[str, object] | None = None,
) -> JobEvent:
    """Append one durable event and publish it. `message`/`payload` are user-safe labels only."""
    job = await db.get(Job, job_id, with_for_update=True)
    if job is None:
        raise LookupError("The job does not exist.")

    max_seq = await db.scalar(select(func.max(JobEvent.seq)).where(JobEvent.job_id == job_id))
    seq = int(max_seq or 0) + 1

    event = JobEvent(
        job_id=job_id,
        seq=seq,
        step=step,
        status=status,
        message=message,
        payload=payload or {},
        created_at=utcnow(),
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)

    await publish_event(redis, event)
    return event
