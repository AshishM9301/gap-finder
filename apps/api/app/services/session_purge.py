"""Hard delete of a session: AI rows → api rows → files → audit row → session row.

Order matters (AD-004). The session is marked `deleting` first, so a crash leaves a marker the
janitor can resume from. The audit row is PII-free: sha256 of `sessions.id` plus counts.
"""

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import delete, func, select

from app.db.models import Document, SessionAudit
from app.db.models import Session as SessionRow
from app.db.session import async_session_factory
from app.services.usage import fetch_session_usage, purge_ai_session
from app.storage import get_storage
from app.storage.base import Storage


@dataclass(frozen=True)
class PurgeResult:
    found: bool = False
    documents_deleted: int = 0


def session_id_hash(session_id: uuid.UUID) -> str:
    return hashlib.sha256(str(session_id).encode("utf-8")).hexdigest()


async def purge_session(session_id: uuid.UUID, *, storage: Storage | None = None) -> PurgeResult:
    store = storage or get_storage()

    async with async_session_factory() as db:
        row = await db.get(SessionRow, session_id)
        if row is None:
            return PurgeResult(found=False)

        totals = await db.execute(
            select(
                func.count(Document.id),
                func.coalesce(func.sum(Document.size_bytes), 0),
            ).where(Document.session_id == session_id)
        )
        documents_deleted, total_bytes = totals.one()
        documents_deleted = int(documents_deleted or 0)
        total_bytes = int(total_bytes or 0)
        created_at = row.created_at

        # 1. resumable marker
        if row.status != "deleting":
            row.status = "deleting"
            await db.commit()

        # 2. the AI service's rows (defensive: 404 / down must not block us)
        usage = await fetch_session_usage(session_id)
        await purge_ai_session(session_id)

        # 3. the api's rows
        await db.execute(delete(Document).where(Document.session_id == session_id))
        await db.commit()

        # 4. the session's whole folder, including interrupted `.part` files
        await store.delete_session(session_id)

        # 5. the audit row (PII-free, idempotent)
        digest = session_id_hash(session_id)
        deleted_at = datetime.now(UTC)
        if await db.get(SessionAudit, digest) is None:
            db.add(
                SessionAudit(
                    session_id_hash=digest,
                    created_at=created_at,
                    deleted_at=deleted_at,
                    document_count=documents_deleted,
                    total_bytes=total_bytes,
                    job_count=usage.job_count,
                    tokens_used=usage.tokens_used,
                    cost_usd=usage.cost_usd,
                    duration_ms=max(0, int((deleted_at - created_at).total_seconds() * 1000)),
                )
            )
            await db.commit()

        # 6. the session row itself
        row = await db.get(SessionRow, session_id)
        if row is not None:
            await db.delete(row)
            await db.commit()

        return PurgeResult(found=True, documents_deleted=documents_deleted)
