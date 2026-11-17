"""The sweeper: a crashed worker's job is requeued once, then failed for good — and a job whose
queue message is gone is noticed instead of hanging forever (T-052)."""

import logging
import uuid
from collections.abc import Awaitable, Callable, Iterable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.events.writer import emit_event
from app.queue.jobs import enqueue_job, live_job_ids
from app.queue.models import Job
from app.queue.redis import redis_client

logger = logging.getLogger(__name__)

#: How old a `queued` row must be before its absence from the queue is suspicious. It covers the two
#: windows in which a row is legitimately not in the queue yet: between the endpoint's commit and
#: its enqueue, and between arq's pop and the worker's `running` write. Both are milliseconds; two
#: minutes is generous and costs nothing.
LOST_QUEUE_GRACE = timedelta(minutes=2)

#: The fixed, user-safe sentence for a job that can never run. No document text, no internals.
QUEUE_LOST_REASON = "The analysis could not start because the queue lost the job."


async def sweep_jobs(
    *,
    now: datetime | None = None,
    enqueue: Callable[..., Awaitable[bool]] = enqueue_job,
    live_ids: Callable[[], Awaitable[Iterable[uuid.UUID]]] = live_job_ids,
) -> int:
    """The cron's one call: running jobs whose lease expired, then queued jobs with no message."""
    moment = now or datetime.now(UTC)
    expired = await sweep_expired_leases(now=moment, enqueue=enqueue)
    lost = await sweep_lost_jobs(now=moment, enqueue=enqueue, live_ids=live_ids)
    return expired + lost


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


async def sweep_lost_jobs(
    *,
    now: datetime | None = None,
    enqueue: Callable[..., Awaitable[bool]] = enqueue_job,
    live_ids: Callable[[], Awaitable[Iterable[uuid.UUID]]] = live_job_ids,
    grace: timedelta = LOST_QUEUE_GRACE,
) -> int:
    """Notice a `queued` row whose arq message is gone: re-enqueue it once, then fail it.

    Two cheap reads, whatever the row count: one indexed query over the `queued` rows, one read of
    the queue. A job that is in the queue is **never** enqueued again — a duplicate delivery would
    run the pipeline twice and spend twice — and one that is running is not a `queued` row at all.

    Both collaborators are injectable (`enqueue`, `live_ids`) so a test never pushes work into the
    live queue: the running worker would pick the job up and race the assertions.
    """
    settings = get_settings()
    moment = now or datetime.now(UTC)
    handled = 0

    async with async_session_factory() as db:
        jobs = list(
            await db.scalars(
                select(Job).where(Job.status == "queued", Job.created_at < moment - grace)
            )
        )
        if not jobs:
            return 0

        try:
            in_queue = set(await live_ids())
        except Exception:
            # Redis cannot be read: a live message is indistinguishable from a lost one, and
            # failing a job because the queue blinked would cost the user a whole analysis. Wait
            # for the next sweep instead.
            logger.exception("lost_job_sweep_unavailable")
            return 0

        for job in jobs:
            if job.id in in_queue:
                continue
            try:
                if await _recover_or_fail(
                    db,
                    job,
                    moment,
                    enqueue=enqueue,
                    max_attempts=settings.job_max_attempts,
                ):
                    handled += 1
            except Exception:
                logger.exception("lost_job_sweep_failed", extra={"job_id": str(job.id)})
                await db.rollback()

    return handled


async def _recover_or_fail(
    db: AsyncSession,
    job: Job,
    moment: datetime,
    *,
    enqueue: Callable[..., Awaitable[bool]],
    max_attempts: int,
) -> bool:
    """Spend one start on a fresh arq id; when there is no budget, or the enqueue fails, say so.

    `attempt` is the budget of **starts**. The sweeper spends one to get a *fresh* arq id, because
    the old id's key (`arq:job:<id>:<attempt>`) can outlive a lost message, and arq refuses to
    enqueue an id that already exists — the job would stay `queued` for a whole day. The bump is
    committed **before** the enqueue, so a crash in between cannot loop forever either.
    """
    if job.attempt + 1 >= max_attempts:
        return await _finish_as_lost(db, job, moment)

    job.attempt += 1
    await db.commit()

    try:
        queued = await enqueue(job.id, attempt=job.attempt + 1)
    except Exception as error:
        # The error CLASS, never the message (it can carry a connection string or worse).
        logger.warning(
            "lost_job_requeue_failed job=%s error_class=%s",
            job.id,
            type(error).__name__,
            extra={"job_id": str(job.id), "error_class": type(error).__name__},
        )
        return await _finish_as_lost(db, job, moment)

    if not queued:
        # arq already holds this id (a stale key from a lost delivery): this job cannot be started.
        return await _finish_as_lost(db, job, moment)

    await _emit(
        db,
        job,
        step="queued",
        status="info",
        message="The job was requeued after its queue message was lost.",
        payload={"attempt": job.attempt + 1},
    )
    return True


async def _finish_as_lost(db: AsyncSession, job: Job, moment: datetime) -> bool:
    """The terminal state: a fixed sentence the page prints, and an event that closes the stream.

    The write carries `WHERE status = 'queued'`, so the **database** decides: if a delayed message
    arrived and a worker claimed the job while this sweep was running, the running job is left
    alone — the same rule the processor's `_finish_job` follows.
    """
    result = await db.execute(
        update(Job)
        .where(Job.id == job.id, Job.status == "queued")
        .values(
            status="failed",
            step="failed",
            progress_pct=100,
            error=QUEUE_LOST_REASON,
            finished_at=moment,
            lease_until=None,
        )
        .execution_options(synchronize_session=False)
    )
    await db.commit()
    if not result.rowcount:
        return False

    await _emit(
        db,
        job,
        step="failed",
        status="failed",
        message=QUEUE_LOST_REASON,
        payload={"error_class": "QueueLost"},
    )
    return True


async def _emit(
    db: AsyncSession,
    job: Job,
    *,
    step: str,
    status: str,
    message: str,
    payload: dict[str, object] | None = None,
) -> None:
    redis = redis_client()
    try:
        await emit_event(
            db,
            redis,
            job_id=job.id,
            step=step,
            status=status,
            message=message,
            payload=payload,
        )
    finally:
        await redis.aclose()
