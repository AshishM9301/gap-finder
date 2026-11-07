from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import current_session
from app.core.errors import AppError
from app.core.security import set_session_cookie
from app.db.models import Session as SessionRow
from app.db.session import get_session
from app.schemas.document import DocumentDeleted, DocumentMetadata
from app.services.documents import delete_document, find_document, store_document
from app.services.session import create_session, find_session_by_token
from app.storage import get_storage
from app.storage.base import Storage

router = APIRouter(prefix="/documents", tags=["documents"])


def _metadata(row: object) -> DocumentMetadata:
    return DocumentMetadata.model_validate(row, from_attributes=True)


@router.post("", response_model=DocumentMetadata)
async def upload(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    kind: str = Form("doc"),
    db: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> DocumentMetadata:
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)

    session_row: SessionRow | None = await find_session_by_token(db, token) if token else None
    if session_row is None:
        # The upload is the only implicit session creator (AGENTS.md §2 rule 7).
        session_row, new_token = await create_session(
            db,
            ttl_seconds=settings.session_ttl_seconds,
            max_seconds=settings.session_max_seconds,
        )
        set_session_cookie(response, new_token, settings)

    row, created = await store_document(
        db,
        session_id=session_row.id,
        upload=file,
        kind=kind,
        storage=storage,
        max_bytes=settings.max_upload_bytes,
    )
    response.status_code = 201 if created else 200
    return _metadata(row)


@router.get("/{document_id}", response_model=DocumentMetadata)
async def read(
    document_id: UUID,
    session_row: SessionRow = Depends(current_session),
    db: AsyncSession = Depends(get_session),
) -> DocumentMetadata:
    row = await find_document(db, session_id=session_row.id, document_id=document_id)
    if row is None:
        raise AppError("not_found", "Document not found.", 404)
    return _metadata(row)


@router.delete("/{document_id}", response_model=DocumentDeleted)
async def remove(
    document_id: UUID,
    session_row: SessionRow = Depends(current_session),
    db: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> DocumentDeleted:
    deleted = await delete_document(
        db,
        session_id=session_row.id,
        document_id=document_id,
        storage=storage,
    )
    if not deleted:
        raise AppError("not_found", "Document not found.", 404)
    return DocumentDeleted(deleted=True)
