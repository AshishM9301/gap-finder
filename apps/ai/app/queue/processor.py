"""The worker body: claim the job, run the handler, emit events, finish it.

The default handler is the real pipeline (`app.services.pipeline.run_analysis_pipeline`): parse →
profile → requirements → artefacts → report. Tests pass their own handler to exercise the
worker's own behaviour (leases, events, safe failures).
"""

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Self

from redis.asyncio import Redis
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.profile import ProfileExtractionError
from app.chains.requirements import RequirementsExtractionError
from app.core.config import get_settings
from app.db.session import async_session_factory
from app.events.writer import emit_event
from app.queue.models import Job
from app.queue.redis import redis_client
from app.services.pipeline import PipelineError, run_analysis_pipeline, run_late_checks

TERMINAL_STATUSES = frozenset({"done", "failed", "cancelled"})

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class JobContext:
    db: AsyncSession
    redis: Redis
    job: Job
    #: Models the handler wants the late pass to use (T-071). The real pipeline fills these from
    #: its test seams; production leaves them empty and the late pass uses the registry.
    late_models: dict[str, Any] = field(default_factory=dict)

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


class LeaseHeartbeat:
    """Keep a running job's lease alive while a long handler works.

    A real pipeline makes several provider calls and one can outlast the lease. Without a
    heartbeat the lease sweeper would requeue a job that is still working, and the second attempt
    would duplicate the spend. The beat uses its own session so the job's transaction is never
    blocked by it, and it stops as soon as the job is no longer `running`.
    """

    def __init__(
        self,
        job_id: uuid.UUID,
        *,
        interval: float | None = None,
        lease_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        self._job_id = job_id
        self._lease_seconds = lease_seconds or settings.job_lease_seconds
        self._interval = interval if interval is not None else max(1.0, self._lease_seconds / 3)
        self._task: asyncio.Task[None] | None = None

    async def _beat(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            try:
                async with async_session_factory() as db:
                    # The write carries `WHERE status = 'running'`, so the database decides: a
                    # beat that lost the race with `_finish_job` must not resurrect a lease on a
                    # job that is already done (the T-083 flake, and the same rule `_finish_job`
                    # follows). A read-then-write cannot see it.
                    result = await db.execute(
                        update(Job)
                        .where(Job.id == self._job_id, Job.status == "running")
                        .values(lease_until=utcnow() + timedelta(seconds=self._lease_seconds))
                        .execution_options(synchronize_session=False)
                    )
                    await db.commit()
                    if not result.rowcount:
                        return
            except Exception:
                # One missed beat is not fatal - the lease is still the sweeper's guard.
                logger.exception("lease_heartbeat_failed", extra={"job_id": str(self._job_id)})

    async def __aenter__(self) -> Self:
        self._task = asyncio.create_task(self._beat())
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._task is None:
            return
        self._task.cancel()
        with suppress(asyncio.CancelledError):
            await self._task
        self._task = None


#: The late passes running in this process. They are deliberately **not** arq jobs: the report is
#: already served and the queue must move on (T-083). The set keeps a strong reference (a bare
#: `create_task` can be garbage-collected mid-call) and lets tests drain them.
_late_tasks: set[asyncio.Task[None]] = set()


async def _run_late_checks(
    job_id: uuid.UUID,
    *,
    narrative_model: Any = None,
    critic_model: Any = None,
) -> None:
    try:
        await run_late_checks(job_id, narrative_model=narrative_model, critic_model=critic_model)
    except Exception as error:
        # The class only: a message can carry the document's text (T-051). The report is already
        # served, so this line is the whole cost of a failed late pass.
        logger.warning(
            "late_checks_failed job=%s error_class=%s",
            job_id,
            type(error).__name__,
            extra={"job_id": str(job_id), "error_class": type(error).__name__},
        )


def start_late_checks(
    job_id: uuid.UUID,
    *,
    narrative_model: Any = None,
    critic_model: Any = None,
) -> asyncio.Task[None]:
    """Schedule the late pass and return at once — the job is already `done` (T-083)."""
    task = asyncio.create_task(
        _run_late_checks(job_id, narrative_model=narrative_model, critic_model=critic_model),
        name=f"late-checks:{job_id}",
    )
    _late_tasks.add(task)
    task.add_done_callback(_late_tasks.discard)
    return task


async def drain_late_checks() -> None:
    """Wait for the late passes this process started (tests).

    Production does not drain: a shutdown cancels an in-flight pass, which is acceptable — the
    report is already served and the pass is optional. The report never waits (T-083).
    """
    pending = list(_late_tasks)
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


async def _finish_job(
    db: AsyncSession,
    job_id: uuid.UUID,
    *,
    status: str,
    step: str,
    progress_pct: int,
    error: str | None = None,
) -> bool:
    """Write the terminal state only while the job is still ours.

    The write carries `WHERE status = 'running'`, so the **database** decides: a job that was
    requeued or cancelled while this attempt was still working is left alone. A read-then-write
    cannot see it — the session keeps its loaded values (`expire_on_commit=False`), so the row in
    hand is the one from the claim, not the one in the table.
    """
    result = await db.execute(
        update(Job)
        .where(Job.id == job_id, Job.status == "running")
        .values(
            status=status,
            step=step,
            progress_pct=progress_pct,
            error=error,
            finished_at=utcnow(),
            lease_until=None,
        )
        .execution_options(synchronize_session=False)
    )
    await db.commit()
    return bool(result.rowcount)


async def process_job(
    job_id: uuid.UUID, *, handler: Handler | None = None, late_checks: bool = True
) -> None:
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

            async with LeaseHeartbeat(job_id):
                try:
                    active_handler = handler or run_analysis_pipeline
                    await active_handler(context)

                    # A later attempt (or the sweeper) may own the job now: a stale run must not
                    # overwrite a state it no longer owns.
                    if await _finish_job(db, job_id, status="done", step="done", progress_pct=100):
                        await context.emit(
                            step="done",
                            status="ok",
                            message="Analysis complete.",
                            payload={"progress_pct": 100},
                        )
                        # T-071: the report is now served. The prose polish and the advisory verdict
                        # run after this point — they are not on the user's clock. A late failure
                        # never turns a finished job back into a failed one.
                        # T-083: schedule it and return. A local reasoning model can take minutes
                        # to polish one paragraph; the next job must not wait behind it.
                        if late_checks:
                            start_late_checks(
                                job_id,
                                narrative_model=context.late_models.get("narrative"),
                                critic_model=context.late_models.get("critic"),
                            )
                except Exception as error:
                    failed_step = job.step
                    error_class = type(error).__name__
                    await db.rollback()
                    safe_reason = (
                        str(error)
                        if isinstance(
                            error,
                            (PipelineError, ProfileExtractionError, RequirementsExtractionError),
                        )
                        else "The analysis failed."
                    )
                    # A failed job leaves exactly one trace: its row - and the row is deleted with
                    # the session (the purge takes the events, the artefacts and the ledger rows
                    # too). Log the error CLASS and the step it died in, so the failure can still be
                    # diagnosed after the session is gone. Never the message: it can carry the
                    # document's text.
                    #
                    # The facts are in the MESSAGE as well as in the extras (T-051): a formatter
                    # that drops extras (arq's default) prints the message, and the line must still
                    # be greppable — `analysis_failed job=… step=extract_profile
                    # error_class=EvidenceError`.
                    logger.warning(
                        "analysis_failed job=%s step=%s error_class=%s",
                        job_id,
                        failed_step,
                        error_class,
                        extra={
                            "job_id": str(job_id),
                            "step": failed_step,
                            "error_class": error_class,
                        },
                    )
                    job = await db.get(Job, job_id)
                    if await _finish_job(
                        db,
                        job_id,
                        status="failed",
                        step="failed",
                        progress_pct=100,
                        error=safe_reason,
                    ):
                        await context.emit(
                            step="failed",
                            status="failed",
                            message="The analysis failed.",
                            payload={
                                "error_class": type(error).__name__,
                                "reason": safe_reason,
                            },
                        )
    finally:
        await redis.aclose()
