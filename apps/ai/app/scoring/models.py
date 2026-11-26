"""The score's shape: the four components, the two raw deltas, and the band.

`factors` is exactly the six keys `docs/API.md` §4 documents — the report explains the score with
them. The score is rounded once; the factors keep full precision so the arithmetic check can
recompute the same number.
"""

from typing import Literal

from pydantic import BaseModel, Field

Band = Literal["strong", "moderate", "weak"]


class ScoreFactors(BaseModel):
    required_coverage: float = Field(ge=0.0, le=1.0)
    nice_to_have: float = Field(ge=0.0, le=1.0)
    experience_fit: float = Field(ge=0.0, le=1.0)
    cert_gate: float = Field(ge=0.0, le=1.0)
    experience_delta: float = Field(ge=-1.0, le=1.0)
    seniority_delta: int = Field(ge=-1, le=1)


class CertificationCheck(BaseModel):
    name: str = Field(min_length=1)
    required: bool
    held: bool


class ScoreResult(BaseModel):
    """The number, the band, the factors, and the counts the report cites."""

    score: float = Field(ge=0.0, le=100.0)
    band: Band
    factors: ScoreFactors
    weights_version: str
    required_total: int = Field(ge=0)
    required_matched: int = Field(ge=0)
    nice_total: int = Field(ge=0)
    nice_matched: int = Field(ge=0)
    unmapped_requirements: int = Field(ge=0)
    required_gap: bool
    certifications: list[CertificationCheck] = Field(default_factory=list)
    #: The level was an input we did not have (T-079), so `factors.seniority_delta` is the resolved
    #: worst case, +1 — not a reading of the candidate. It rides on the result, not on the factors,
    #: so the pinned factor fingerprint (T-069) and the score's arithmetic are untouched (T-080).
    seniority_unread: bool = False
