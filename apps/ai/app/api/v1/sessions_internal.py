"""Internal session endpoints the api calls (purge, usage, running, the job list)."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import Analysis
from app.db.session import get_session
from app.queue.models import Job
from app.services.session_endpoints import (
    purge_session_data,
    session_is_running,
    session_usage,
)

router = APIRouter(prefix="/internal/sessions", tags=["internal"])


def artifacts_root() -> Path:
    """Overridable in tests; in the image this is `/app/data/artifacts`."""
    return Path(get_settings().data_dir) / "artifacts"


class PurgeResponse(BaseModel):
    rows_deleted: int
    files_deleted: int


class UsageResponse(BaseModel):
    job_count: int
    tokens_used: int
    cost_usd: Decimal


class RunningResponse(BaseModel):
    running: bool


class SessionJob(BaseModel):
    id: UUID
    #: The resume the analysis used — the report page reuses it for "New JD" (T-046). The
    #: job-status endpoint does not carry it; this list is where the api finds it.
    document_id: UUID
    status: str
    step: str
    progress_pct: int
    score: float | None = None
    band: str | None = None
    #: A failed analysis keeps its fixed, user-safe sentence, so the list can show why (T-046).
    error: str | None = None
    created_at: datetime


@router.post("/{session_id}/purge", response_model=PurgeResponse)
async def purge(
    session_id: UUID,
    db: AsyncSession = Depends(get_session),
    root: Path = Depends(artifacts_root),
) -> PurgeResponse:
    rows_deleted, files_deleted = await purge_session_data(db, session_id, artifacts_root=root)
    return PurgeResponse(rows_deleted=rows_deleted, files_deleted=files_deleted)


@router.get("/{session_id}/usage", response_model=UsageResponse)
async def usage(session_id: UUID, db: AsyncSession = Depends(get_session)) -> UsageResponse:
    job_count, tokens_used, cost_usd = await session_usage(db, session_id)
    return UsageResponse(job_count=job_count, tokens_used=tokens_used, cost_usd=cost_usd)


@router.post("/{session_id}/running", response_model=RunningResponse)
async def running(session_id: UUID, db: AsyncSession = Depends(get_session)) -> RunningResponse:
    return RunningResponse(running=await session_is_running(db, session_id))


@router.get("/{session_id}/jobs", response_model=list[SessionJob])
async def jobs(session_id: UUID, db: AsyncSession = Depends(get_session)) -> list[SessionJob]:
    rows = await db.execute(
        select(Job, Analysis.score, Analysis.band)
        .outerjoin(Analysis, Analysis.job_id == Job.id)
        .where(Job.session_id == session_id)
        .order_by(Job.created_at.desc())
    )
    return [
        SessionJob(
            id=job.id,
            document_id=job.document_id,
            status=job.status,
            step=job.step,
            progress_pct=job.progress_pct,
            score=score,
            band=band,
            error=job.error,
            created_at=job.created_at,
        )
        for job, score, band in rows
    ]
