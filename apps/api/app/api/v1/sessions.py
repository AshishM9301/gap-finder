from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import current_session
from app.core.security import clear_session_cookie, set_session_cookie
from app.db.models import Session as SessionRow
from app.db.session import get_session
from app.schemas.session import SessionCreated, SessionDeleted, SessionState
from app.services.session import (
    count_documents,
    create_session,
    delete_session,
    touch_session,
)

router = APIRouter(prefix="/session", tags=["session"])


def _state(row: SessionRow, document_count: int) -> SessionState:
    return SessionState(
        id=row.id,
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
        delete_after=row.delete_after,
        status=row.status,  # type: ignore[arg-type]
        document_count=document_count,
    )


def _refresh_cookie(request: Request, response: Response) -> None:
    """Slide the browser cookie's max-age along with `delete_after`."""
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        set_session_cookie(response, token, settings)


@router.post("", status_code=201, response_model=SessionCreated)
async def create(
    response: Response,
    db: AsyncSession = Depends(get_session),
) -> SessionCreated:
    settings = get_settings()
    row, token = await create_session(db, ttl_seconds=settings.session_ttl_seconds)
    set_session_cookie(response, token, settings)
    return SessionCreated(
        id=row.id,
        created_at=row.created_at,
        delete_after=row.delete_after,
    )


@router.get("", response_model=SessionState)
async def read(
    request: Request,
    response: Response,
    row: SessionRow = Depends(current_session),
    db: AsyncSession = Depends(get_session),
) -> SessionState:
    settings = get_settings()
    row = await touch_session(db, row, ttl_seconds=settings.session_ttl_seconds)
    _refresh_cookie(request, response)
    return _state(row, await count_documents(db, row.id))


@router.post("/extend", response_model=SessionState)
async def extend(
    request: Request,
    response: Response,
    row: SessionRow = Depends(current_session),
    db: AsyncSession = Depends(get_session),
) -> SessionState:
    settings = get_settings()
    row = await touch_session(db, row, ttl_seconds=settings.session_ttl_seconds)
    _refresh_cookie(request, response)
    return _state(row, await count_documents(db, row.id))


@router.delete("", response_model=SessionDeleted)
async def remove(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
) -> SessionDeleted:
    """Hard delete now. Safe to call twice and safe on a missing/expired cookie."""
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)

    documents_deleted = await delete_session(db, token) if token else 0
    clear_session_cookie(response, settings)
    return SessionDeleted(deleted=True, documents_deleted=documents_deleted)
