"""SQLAlchemy models for the ai-owned tables.

The ledger (`llm_calls`), the runtime protocol (`tasks`, `task_reports`, `task_verifications`,
`decisions`), the deterministic scan's PII-free counters (`scan_diagnostics`) and the report row
(`analyses`). Each table arrives with its own task.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class LLMCall(Base):
    """The usage ledger: one row per provider call. Also the future credits ledger."""

    __tablename__ = "llm_calls"
    __table_args__ = (
        CheckConstraint("role in ('manager', 'worker', 'judge')", name="ck_llm_calls_role"),
        Index("ix_llm_calls_role_model", "role", "model"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    step: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False, server_default="0")
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class Task(Base):
    """The runtime's task row: the manager's brief, persisted (AGENT_PROTOCOL §4)."""

    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "status in ('ready', 'in-progress', 'review', 'done', 'blocked', 'escalated')",
            name="ck_tasks_status",
        ),
        CheckConstraint("role in ('manager', 'worker')", name="ck_tasks_role"),
        UniqueConstraint("job_id", "seq", name="uq_tasks_job_seq"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="ready", index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False, server_default="worker")
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    brief: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    acceptance: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    allowed_tools: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default="{}"
    )
    max_tool_calls: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    max_model_calls: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    parent_task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TaskReport(Base):
    __tablename__ = "task_reports"
    __table_args__ = (
        CheckConstraint("status in ('done', 'failed')", name="ck_task_reports_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    findings: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    claims: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    artifacts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    self_check: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    error: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    diagnosis: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TaskVerification(Base):
    __tablename__ = "task_verifications"
    __table_args__ = (
        CheckConstraint(
            "decision in ('accept', 'revise', 'reassign', 'retry', 'split', 'escalate', 'skip')",
            name="ck_task_verifications_decision",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    checks: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (
        CheckConstraint(
            "decision in ('accept', 'revise', 'reassign', 'retry', 'split', 'escalate', 'skip')",
            name="ck_decisions_decision",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    next_task: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ScanDiagnostics(Base):
    """The scan's own quality, as **counts** — never a term, a span or a sentence (T-070).

    One row per analysis, written by the scan's caller
    (`observability.usage.record_scan_diagnostics`). The columns are the numerators and
    denominators of the three rates `/admin/usage` reports; the rates themselves are computed on
    read, so the formula can never drift from the counters. The CHECK constraints are the privacy
    promise in the schema: a count cannot become a text.
    """

    __tablename__ = "scan_diagnostics"
    __table_args__ = (
        CheckConstraint(
            "catalogue_hits >= 0 and catalogue_hits <= requirements",
            name="ck_scan_diagnostics_catalogue_hits",
        ),
        CheckConstraint(
            "matched >= 0 and matched <= requirements", name="ck_scan_diagnostics_matched"
        ),
        CheckConstraint(
            "ambiguous >= 0 and ambiguous <= matched", name="ck_scan_diagnostics_ambiguous"
        ),
        CheckConstraint(
            "unmatched_tokens >= 0 and unmatched_tokens <= tokens",
            name="ck_scan_diagnostics_unmatched_tokens",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    #: Requirement rows the match table carried (matched + missing + requirement-side unmapped).
    requirements: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    #: Of those, the rows the catalogue itself could name — a `wording` row is not one.
    catalogue_hits: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    #: Of those, the rows the profile satisfied.
    matched: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    #: Of the matched rows, the spans the ambiguity triage had to judge (T-066).
    ambiguous: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    #: The profile-side terms the matcher examined (a skill listed twice is one term).
    tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    #: Of those, the terms the catalogue could not name — the 350-skill limit, counted.
    unmatched_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class Analysis(Base):
    """The report row: one per job, the payload the API serves verbatim (T-033)."""

    __tablename__ = "analyses"
    __table_args__ = (
        UniqueConstraint("job_id", name="uq_analyses_job_id"),
        CheckConstraint("band in ('strong', 'moderate', 'weak')", name="ck_analyses_band"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    score: Mapped[float] = mapped_column(nullable=False)
    band: Mapped[str] = mapped_column(String(16), nullable=False)
    factors: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    matched: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    missing: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    excess: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    certs_required: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    certs_missing: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    learning_plan: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    tips: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    fit_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    low_confidence: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    failed_checks: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
