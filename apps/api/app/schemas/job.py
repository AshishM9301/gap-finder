from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class JobCreateRequest(BaseModel):
    document_id: UUID
    jd_text: str | None = None
    jd_document_id: UUID | None = None


class JobAccepted(BaseModel):
    id: UUID
    status: Literal["queued"]


class JobState(BaseModel):
    id: UUID
    status: str
    step: str
    progress_pct: int
    error: str | None = None
    created_at: datetime
    finished_at: datetime | None = None


class JobSummary(BaseModel):
    id: UUID
    status: str
    step: str
    progress_pct: int
    score: float | None = None
    band: str | None = None
    created_at: datetime
