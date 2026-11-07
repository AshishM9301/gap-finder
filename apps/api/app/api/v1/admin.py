from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import Document
from app.db.models import Session as SessionRow
from app.db.session import get_session
from app.janitor.sweep import janitor_snapshot
from app.schemas.session import SessionDeleted
from app.services.session_purge import purge_session
from app.storage import get_storage
from app.storage.base import Storage

router = APIRouter(prefix="/admin", tags=["admin"])


class JanitorStatus(BaseModel):
    last_swept_at: datetime | None
    rows_swept: int
    failures: int
    running: bool
    interval_seconds: int


class AdminSession(BaseModel):
    id: UUID
    status: Literal["active", "deleting", "deleted"]
    created_at: datetime
    last_seen_at: datetime
    delete_after: datetime
    document_count: int


@router.get("/janitor", response_model=JanitorStatus)
async def janitor_status() -> JanitorStatus:
    snapshot = janitor_snapshot()
    return JanitorStatus(
        last_swept_at=snapshot.last_swept_at,
        rows_swept=snapshot.rows_swept,
        failures=snapshot.failures,
        running=snapshot.running,
        interval_seconds=get_settings().janitor_interval_seconds,
    )


@router.get("/sessions", response_model=list[AdminSession])
async def list_sessions(db: AsyncSession = Depends(get_session)) -> list[AdminSession]:
    counts = (
        select(Document.session_id, func.count(Document.id).label("document_count"))
        .group_by(Document.session_id)
        .subquery()
    )
    rows = await db.execute(
        select(SessionRow, func.coalesce(counts.c.document_count, 0))
        .outerjoin(counts, counts.c.session_id == SessionRow.id)
        .order_by(SessionRow.created_at.desc())
        .limit(200)
    )

    return [
        AdminSession(
            id=row.id,
            status=row.status,  # type: ignore[arg-type]
            created_at=row.created_at,
            last_seen_at=row.last_seen_at,
            delete_after=row.delete_after,
            document_count=int(document_count or 0),
        )
        for row, document_count in rows.all()
    ]


@router.post("/sessions/{session_id}/purge", response_model=SessionDeleted)
async def force_purge(
    session_id: UUID,
    storage: Storage = Depends(get_storage),
) -> SessionDeleted:
    result = await purge_session(session_id, storage=storage)
    return SessionDeleted(deleted=True, documents_deleted=result.documents_deleted)
