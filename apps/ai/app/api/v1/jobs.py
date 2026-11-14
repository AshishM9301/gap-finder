"""Internal job endpoints (API.md §2). The browser reaches these through the api service (T-029)."""

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Analysis
from app.db.session import get_session
from app.events.sse import event_stream
from app.queue.jobs import create_job, enqueue_job
from app.queue.models import Job, JobEvent

router = APIRouter(prefix="/internal/jobs", tags=["internal"])


class JobCreateRequest(BaseModel):
    session_id: UUID
    document_id: UUID
    jd_text: str | None = None
    jd_document_id: UUID | None = None


class JobAccepted(BaseModel):
    id: UUID
    status: Literal["queued"]


class JobStatusResponse(BaseModel):
    id: UUID
    status: str
    step: str
    progress_pct: int
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class JobEventResponse(BaseModel):
    job_id: UUID
    seq: int
    step: str
    status: str
    message: str
    payload: dict[str, Any]
    created_at: datetime


async def _get_job(db: AsyncSession, job_id: UUID) -> Job:
    job = await db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="The job does not exist.")
    return job


@router.post("", status_code=202, response_model=JobAccepted)
async def create(
    request: JobCreateRequest,
    db: AsyncSession = Depends(get_session),
) -> JobAccepted:
    if (request.jd_text is None) == (request.jd_document_id is None):
        raise HTTPException(
            status_code=422,
            detail="Exactly one of jd_text or jd_document_id is required.",
        )
    if request.jd_text is not None and len(request.jd_text) > 20_000:
        raise HTTPException(status_code=413, detail="The job description is too long.")

    job = await create_job(
        db,
        session_id=request.session_id,
        document_id=request.document_id,
        jd_text=request.jd_text,
        jd_document_id=request.jd_document_id,
    )

    try:
        await enqueue_job(job.id)
    except Exception:
        job.status = "failed"
        job.error = "The queue is unavailable."
        job.finished_at = datetime.now(UTC)
        await db.commit()
        raise HTTPException(status_code=503, detail="The queue is unavailable.") from None

    return JobAccepted(id=job.id, status="queued")


@router.get("/{job_id}", response_model=JobStatusResponse)
async def status(job_id: UUID, db: AsyncSession = Depends(get_session)) -> JobStatusResponse:
    job = await _get_job(db, job_id)
    return JobStatusResponse(
        id=job.id,
        status=job.status,
        step=job.step,
        progress_pct=job.progress_pct,
        error=job.error,
        created_at=job.created_at,
        finished_at=job.finished_at,
    )


@router.get("/{job_id}/events", response_model=list[JobEventResponse])
async def events(
    job_id: UUID,
    after: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_session),
) -> list[JobEventResponse]:
    await _get_job(db, job_id)
    rows = await db.scalars(
        select(JobEvent)
        .where(JobEvent.job_id == job_id, JobEvent.seq > after)
        .order_by(JobEvent.seq)
    )
    return [
        JobEventResponse(
            job_id=row.job_id,
            seq=row.seq,
            step=row.step,
            status=row.status,
            message=row.message,
            payload=row.payload or {},
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/{job_id}/result")
async def result(job_id: UUID, db: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    job = await _get_job(db, job_id)
    if job.status != "done":
        raise HTTPException(status_code=409, detail="The job is not finished.")

    analysis = await db.scalar(select(Analysis).where(Analysis.job_id == job_id))
    if analysis is None:
        raise HTTPException(status_code=404, detail="No result is available yet.")
    return analysis.payload


@router.get("/{job_id}/stream")
async def stream(job_id: UUID, after: int = Query(0, ge=0)) -> StreamingResponse:
    """SSE for the api to proxy. Frames carry `id: <seq>`; the stream closes at a terminal state."""
    return StreamingResponse(
        event_stream(job_id, after=after),
        media_type="text/event-stream",
        headers={"cache-control": "no-cache", "x-accel-buffering": "no"},
    )
