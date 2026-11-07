from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import current_session
from app.core.security import clear_session_cookie, set_session_cookie
from app.db.models import Session as SessionRow
from app.db.session import get_session
from app.schemas.session import (
    SessionCreated,
    SessionDeleted,
    SessionHeartbeat,
    SessionState,
)
from app.services.session import (
    count_documents,
    create_session,
    find_session_by_token,
    touch_session,
)
from app.services.session_purge import purge_session
from app.storage import get_storage
from app.storage.base import Storage

router = APIRouter(prefix="/session", tags=["session"])


def _state(row: SessionRow, document_count: int) -> SessionState:
    return SessionState(
        id=row.id,
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
        delete_after=row.delete_after,
        hard_expires_at=row.hard_expires_at,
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
    row, token = await create_session(
        db,
        ttl_seconds=settings.session_ttl_seconds,
        max_seconds=settings.session_max_seconds,
    )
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


@router.post("/heartbeat", response_model=SessionHeartbeat)
async def heartbeat(
    request: Request,
    response: Response,
    row: SessionRow = Depends(current_session),
    db: AsyncSession = Depends(get_session),
) -> SessionHeartbeat:
    """Slide the idle deadline only. Cheap: no document count, no audit row, no body."""
    settings = get_settings()
    row = await touch_session(db, row, ttl_seconds=settings.session_ttl_seconds)
    _refresh_cookie(request, response)
    return SessionHeartbeat(
        id=row.id,
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
        delete_after=row.delete_after,
        hard_expires_at=row.hard_expires_at,
        status=row.status,  # type: ignore[arg-type]
    )


@router.delete("", response_model=SessionDeleted)
async def remove(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> SessionDeleted:
    """Hard delete now. Safe to call twice and safe on a missing/expired cookie."""
    return await _purge(request, response, db, storage)


@router.post("/end", response_model=SessionDeleted)
async def end(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> SessionDeleted:
    """`navigator.sendBeacon` target: POST, no body, no content type, no CSRF token.

    SameSite=Lax means a cross-site POST arrives without the cookie and deletes nothing.
    """
    return await _purge(request, response, db, storage)


async def _purge(
    request: Request,
    response: Response,
    db: AsyncSession,
    storage: Storage,
) -> SessionDeleted:
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)

    documents_deleted = 0
    row = await find_session_by_token(db, token, active_only=False) if token else None
    if row is not None:
        result = await purge_session(row.id, storage=storage)
        documents_deleted = result.documents_deleted

    clear_session_cookie(response, settings)
    return SessionDeleted(deleted=True, documents_deleted=documents_deleted)
