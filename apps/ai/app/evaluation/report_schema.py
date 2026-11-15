"""The report as a schema: the gate's first check, and the shape the gate reads.

`extra="allow"` keeps the per-entry additions (`importance`, `courses`, `required`, the critic's
marker) from failing the check; the top level is the 16 keys of `docs/API.md` §4.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Entry(BaseModel):
    model_config = ConfigDict(extra="allow")


class MatchedEntry(_Entry):
    skill: str = Field(min_length=1)
    requirement: str = Field(min_length=1)
    jd_evidence: str
    doc_evidence: str | None = None


class CourseEntry(_Entry):
    name: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    url: str
    hours: float = Field(gt=0)
    price_usd: float = Field(ge=0)
    free: bool


class GapCert(_Entry):
    name: str = Field(min_length=1)
    issuer: str | None = None
    required: bool
    url: str


class MissingEntry(_Entry):
    skill: str = Field(min_length=1)
    requirement: str = Field(min_length=1)
    importance: float = Field(ge=0.0, le=1.0)
    required: bool
    jd_evidence: str
    doc_evidence: str | None = None
    courses: list[CourseEntry] = Field(default_factory=list)
    certs: list[GapCert] = Field(default_factory=list)


class CertificationEntry(_Entry):
    name: str = Field(min_length=1)
    issuer: str | None = None
    required: bool
    held: bool
    evidence: str
    held_evidence: str | None = None


class LearningStep(_Entry):
    step: int = Field(ge=1)
    skill: str = Field(min_length=1)
    prereqs: list[str] = Field(default_factory=list)
    est_hours: float = Field(ge=0)
    free: bool


class ReportPayload(_Entry):
    job_id: str = Field(min_length=1)
    score: float = Field(ge=0.0, le=100.0)
    band: Literal["strong", "moderate", "weak"]
    factors: dict[str, float]
    matched: list[MatchedEntry]
    missing: list[MissingEntry]
    excess: list[dict[str, Any]]
    certs_required: list[CertificationEntry]
    certs_missing: list[str]
    learning_plan: list[LearningStep]
    tips: list[str]
    fit_summary: str = Field(min_length=1)
    low_confidence: bool
    failed_checks: list[str]
    models: dict[str, str]
    created_at: str = Field(min_length=1)
