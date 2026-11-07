"""Document upload rules: stream with a cap, sniff the type, hash, store atomically, dedupe."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import detect_document, sanitise_filename
from app.db.models import Document
from app.storage.base import Storage, UploadTooLargeError

_CHUNK_SIZE = 64 * 1024
_ALLOWED_KINDS = frozenset({"resume", "jd", "doc"})
_UNSUPPORTED_MESSAGE = "Only PDF, DOCX, TXT and MD files are accepted."


async def _iter_chunks(upload: UploadFile) -> AsyncIterator[bytes]:
    while chunk := await upload.read(_CHUNK_SIZE):
        yield chunk


async def store_document(
    db: AsyncSession,
    *,
    session_id: uuid.UUID,
    upload: UploadFile,
    kind: str,
    storage: Storage,
    max_bytes: int,
) -> tuple[Document, bool]:
    """Return `(row, created)`. False means the same bytes already exist in the session."""
    if kind not in _ALLOWED_KINDS:
        raise AppError("validation_error", "kind must be resume, jd or doc.", 422)

    filename = sanitise_filename(upload.filename)
    lead = b""
    has_nul = False

    async def chunks() -> AsyncIterator[bytes]:
        nonlocal lead, has_nul
        async for chunk in _iter_chunks(upload):
            if len(lead) < 8192:
                lead += chunk[: 8192 - len(lead)]
            if b"\x00" in chunk:
                has_nul = True
            yield chunk

    try:
        staged = await storage.stage(
            session_id=session_id,
            chunks=chunks(),
            max_bytes=max_bytes,
        )
    except UploadTooLargeError as exc:
        megabytes = max_bytes // (1024 * 1024)
        raise AppError("payload_too_large", f"Files must be at most {megabytes} MB.", 413) from exc

    committed = False
    try:

        def zip_is_docx() -> bool:
            from app.core.security import is_docx

            with storage.open_staged(staged) as stream:
                return is_docx(stream)

        detected = detect_document(
            lead=lead,
            has_nul=has_nul,
            size=staged.size_bytes,
            filename=filename,
            zip_is_docx=zip_is_docx,
        )
        if detected is None:
            raise AppError("unsupported_media_type", _UNSUPPORTED_MESSAGE, 415)

        existing = await db.scalar(
            select(Document).where(
                Document.session_id == session_id,
                Document.sha256 == staged.sha256,
            )
        )
        if existing is not None:
            return existing, False

        document_id = uuid.uuid4()
        stored_path = await storage.commit(
            staged,
            session_id=session_id,
            document_id=document_id,
            extension=detected.extension,
        )
        committed = True

        row = Document(
            id=document_id,
            session_id=session_id,
            kind=kind,
            filename=filename,
            mime=detected.mime,
            size_bytes=staged.size_bytes,
            sha256=staged.sha256,
            stored_path=stored_path,
            created_at=datetime.now(UTC),
        )
        db.add(row)
        try:
            await db.commit()
        except Exception:
            await storage.delete(stored_path)
            raise
        await db.refresh(row)
        return row, True
    finally:
        if not committed:
            await storage.discard(staged)


async def find_document(
    db: AsyncSession, *, session_id: uuid.UUID, document_id: uuid.UUID
) -> Document | None:
    return await db.scalar(
        select(Document).where(Document.id == document_id, Document.session_id == session_id)
    )


async def delete_document(
    db: AsyncSession,
    *,
    session_id: uuid.UUID,
    document_id: uuid.UUID,
    storage: Storage,
) -> bool:
    row = await find_document(db, session_id=session_id, document_id=document_id)
    if row is None:
        return False

    stored_path = row.stored_path
    await db.delete(row)
    await db.commit()
    await storage.delete(stored_path)
    return True
