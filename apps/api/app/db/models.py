"""SQLAlchemy models for the api-owned tables (docs/DATA_MODEL.md §1).

Only `sessions`, `documents` and `session_audit` live here. The ai-owned tables belong to
`apps/ai`; never import across.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("status in ('active', 'deleting', 'deleted')", name="ck_sessions_status"),
    )

    # The identifier everything joins on. It is NOT the cookie value (AD-010).
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # sha256 of the cookie token; the plaintext exists only in the cookie (AD-010).
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True, index=True)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delete_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    # The absolute ceiling: set once at creation, moved by nothing. See AD-014.
    hard_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="active", index=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (CheckConstraint("kind in ('resume', 'jd', 'doc')", name="ck_documents_kind"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    mime: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SessionAudit(Base):
    """PII-free row kept after the session is purged; never joined back to a live session."""

    __tablename__ = "session_audit"

    session_id_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    document_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0", default=0
    )
    total_bytes: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0", default=0
    )
    job_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", default=0)
    tokens_used: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0", default=0
    )
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), nullable=False, server_default="0", default=Decimal("0")
    )
    duration_ms: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0", default=0
    )
