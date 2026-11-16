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
    #: The resume this analysis used — "New JD" re-analyses the same document (T-046). The ai's
    #: job-status payload does not carry it; the api takes it from the session's job list.
    document_id: UUID | None = None
    created_at: datetime
    finished_at: datetime | None = None


class JobSummary(BaseModel):
    id: UUID
    status: str
    step: str
    progress_pct: int
    score: float | None = None
    band: str | None = None
    #: A failed analysis keeps its fixed, user-safe sentence, so the list can show why (T-046).
    error: str | None = None
    created_at: datetime
