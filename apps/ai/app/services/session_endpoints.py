"""The AI service's session-scoped operations, called by the api defensively (T-012/T-015).

These are the only cross-service reads: the api cannot touch these tables (`AD-005`), so it asks.
Everything here is keyed by `session_id` and returns counts/totals — never user content.
"""

import asyncio
import shutil
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Decision,
    LLMCall,
    ScanDiagnostics,
    Task,
    TaskReport,
    TaskVerification,
)
from app.queue.models import Job, JobEvent
from app.retrieval.models import Chunk


async def session_job_ids(db: AsyncSession, session_id: UUID) -> list[UUID]:
    return list(await db.scalars(select(Job.id).where(Job.session_id == session_id)))


async def purge_session_data(
    db: AsyncSession, session_id: UUID, *, artifacts_root: Path
) -> tuple[int, int]:
    """Delete every ai-owned row for the session, then its artefact folders. Idempotent."""
    job_ids = await session_job_ids(db, session_id)
    rows_deleted = 0

    if job_ids:
        task_ids = select(Task.id).where(Task.job_id.in_(job_ids))

        deletes = [
            delete(TaskReport).where(TaskReport.task_id.in_(task_ids)),
            delete(TaskVerification).where(TaskVerification.task_id.in_(task_ids)),
            delete(Task).where(Task.job_id.in_(job_ids)),
            delete(Decision).where(Decision.job_id.in_(job_ids)),
            delete(JobEvent).where(JobEvent.job_id.in_(job_ids)),
            delete(Chunk).where(Chunk.job_id.in_(job_ids)),
            delete(LLMCall).where(LLMCall.job_id.in_(job_ids)),
            # The scan's counters are derived from the session's document (T-070): they go with it
            # for the same reason the ledger does — "nothing is kept" is the promise.
            delete(ScanDiagnostics).where(ScanDiagnostics.job_id.in_(job_ids)),
        ]
        for statement in deletes:
            result = await db.execute(statement)
            rows_deleted += int(result.rowcount or 0)

        # `analyses` arrives with the report work (Q4); delete only if the table exists.
        if await db.scalar(text("select to_regclass('public.analyses')")):
            result = await db.execute(
                text("delete from analyses where job_id = any(:job_ids)"),
                {"job_ids": job_ids},
            )
            rows_deleted += int(result.rowcount or 0)

        result = await db.execute(delete(Job).where(Job.id.in_(job_ids)))
        rows_deleted += int(result.rowcount or 0)

    await db.commit()

    files_deleted = 0
    for job_id in job_ids:
        folder = artifacts_root / str(job_id)
        if not folder.exists():
            continue
        files_deleted += sum(1 for path in folder.rglob("*") if path.is_file())
        await asyncio.to_thread(shutil.rmtree, folder)
    return rows_deleted, files_deleted


async def session_usage(db: AsyncSession, session_id: UUID) -> tuple[int, int, Decimal]:
    job_ids = select(Job.id).where(Job.session_id == session_id)
    job_count = await db.scalar(
        select(func.count()).select_from(Job).where(Job.session_id == session_id)
    )
    totals = await db.execute(
        select(
            func.coalesce(func.sum(LLMCall.input_tokens + LLMCall.output_tokens), 0),
            func.coalesce(func.sum(LLMCall.cost_usd), 0),
        ).where(LLMCall.job_id.in_(job_ids))
    )
    tokens_used, cost_usd = totals.one()
    return int(job_count or 0), int(tokens_used or 0), Decimal(cost_usd or 0)


async def session_is_running(db: AsyncSession, session_id: UUID) -> bool:
    count = await db.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.session_id == session_id, Job.status.in_(("queued", "running")))
    )
    return bool(count)


async def session_jobs(db: AsyncSession, session_id: UUID) -> list[Job]:
    return list(
        await db.scalars(
            select(Job).where(Job.session_id == session_id).order_by(Job.created_at.desc())
        )
    )
