"""Session business rules: create, read, slide, delete.

All datetimes are timezone-aware UTC. Two clocks (AD-014):

  * `delete_after` — the idle deadline, slid by a heartbeat / read / extend.
  * `hard_expires_at` — the absolute ceiling, set at creation and moved by nothing.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_token, new_session_token
from app.db.models import Document
from app.db.models import Session as SessionRow


def utcnow() -> datetime:
    return datetime.now(UTC)


async def create_session(
    db: AsyncSession,
    *,
    ttl_seconds: int,
    max_seconds: int,
) -> tuple[SessionRow, str]:
    """Create the row and return it with the plaintext token (the caller sets the cookie)."""
    token = new_session_token()
    now = utcnow()

    row = SessionRow(
        id=uuid.uuid4(),
        token_hash=hash_token(token),
        created_at=now,
        last_seen_at=now,
        delete_after=now + timedelta(seconds=ttl_seconds),
        hard_expires_at=now + timedelta(seconds=max_seconds),
        status="active",
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row, token


async def find_session_by_token(
    db: AsyncSession, token: str, *, active_only: bool = True
) -> SessionRow | None:
    row = await db.scalar(select(SessionRow).where(SessionRow.token_hash == hash_token(token)))
    if row is None:
        return None
    if not active_only:
        return row
    if row.status != "active" or row.deleted_at is not None:
        return None
    now = utcnow()
    if row.delete_after <= now or row.hard_expires_at <= now:
        return None
    return row


async def touch_session(db: AsyncSession, row: SessionRow, *, ttl_seconds: int) -> SessionRow:
    """Slide the **idle** deadline only. `hard_expires_at` is never touched (AD-014)."""
    now = utcnow()
    row.last_seen_at = now
    row.delete_after = now + timedelta(seconds=ttl_seconds)
    await db.commit()
    await db.refresh(row)
    return row


async def count_documents(db: AsyncSession, session_id: uuid.UUID) -> int:
    count = await db.scalar(
        select(func.count()).select_from(Document).where(Document.session_id == session_id)
    )
    return int(count or 0)


async def delete_session(db: AsyncSession, token: str) -> int:
    """Hard delete (rows + cascade). Returns how many documents were removed. Idempotent."""
    row = await find_session_by_token(db, token, active_only=False)
    if row is None:
        return 0

    documents = await count_documents(db, row.id)
    await db.delete(row)
    await db.commit()
    return documents
