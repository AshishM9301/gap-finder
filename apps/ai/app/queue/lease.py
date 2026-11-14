"""The lease sweeper: a crashed worker's job is requeued once, then failed for good."""

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.events.writer import emit_event
from app.queue.jobs import enqueue_job
from app.queue.models import Job
from app.queue.redis import redis_client

logger = logging.getLogger(__name__)


async def sweep_expired_leases(
    *,
    now: datetime | None = None,
    enqueue: Callable[..., Awaitable[bool]] = enqueue_job,
) -> int:
    """Requeue running jobs whose lease expired; fail them once attempts are exhausted.

    `enqueue` is injectable so a unit test never pushes work into the live queue: the running
    worker would pick the job up and race the test's own assertions.
    """
    settings = get_settings()
    moment = now or datetime.now(UTC)
    handled = 0

    async with async_session_factory() as db:
        jobs = list(
            await db.scalars(
                select(Job).where(
                    Job.status == "running",
                    Job.lease_until.is_not(None),
                    Job.lease_until < moment,
                )
            )
        )

        for job in jobs:
            redis = redis_client()
            try:
                if job.attempt >= settings.job_max_attempts:
                    job.status = "failed"
                    job.step = "failed"
                    job.progress_pct = 100
                    job.error = "The analysis was interrupted twice."
                    job.finished_at = moment
                    job.lease_until = None
                    await db.commit()
                    await emit_event(
                        db,
                        redis,
                        job_id=job.id,
                        step="failed",
                        status="failed",
                        message="The analysis was interrupted twice.",
                        payload={"error_class": "LeaseExpired"},
                    )
                else:
                    job.status = "queued"
                    job.step = "queued"
                    job.progress_pct = 0
                    job.lease_until = None
                    await db.commit()
                    await enqueue(job.id, attempt=job.attempt + 1)
                    await emit_event(
                        db,
                        redis,
                        job_id=job.id,
                        step="queued",
                        status="info",
                        message="The job was requeued after an interruption.",
                        payload={"attempt": job.attempt + 1},
                    )
                handled += 1
            except Exception:
                logger.exception("lease_sweep_failed")
                await db.rollback()
            finally:
                await redis.aclose()

    return handled
