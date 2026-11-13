"""The match table: requirements → matched / missing / unmapped, plus the profile's excess.

Every row carries the evidence the chains resolved: the JD span on the requirement side and the
document span on the profile side. A "matched" row without both sides is refused by the model, so a
match can never be a claim without a citation.

Requirements partition into `matched` + `missing` + `unmapped` — exactly once each. `unmapped`
is the fourth bucket the brief asks for: a requirement the catalogue cannot resolve is a
*question*, not a gap, so it is not counted as missing. `excess` is profile-side: a skill no
requirement asked for.
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.profile import Evidence

MatchKind = Literal["exact", "alias", "normalised"]
RequirementStatus = Literal["matched", "missing"]
UnmappedSide = Literal["requirement", "profile"]


class RequirementRow(BaseModel):
    """One JD requirement and, when it is matched, the profile skill that satisfied it.

    `matched_by` / `alias` describe how the **requirement** was canonicalised;
    `profile_matched_by` / `profile_alias` describe how the matching **profile skill** was.
    """

    requirement: str = Field(min_length=1)
    status: RequirementStatus
    canonical: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    required: bool
    min_years: float | None = Field(default=None, ge=0)
    matched_by: MatchKind
    alias: str | None = None
    jd_evidence: Evidence
    profile_skill: str | None = None
    profile_evidence: Evidence | None = None
    profile_matched_by: MatchKind | None = None
    profile_alias: str | None = None

    @model_validator(mode="after")
    def _both_sides_or_none(self) -> "RequirementRow":
        if self.status == "matched":
            if (
                self.profile_skill is None
                or self.profile_evidence is None
                or self.profile_matched_by is None
            ):
                raise ValueError("a matched requirement needs evidence on both sides")
        elif (
            self.profile_skill is not None
            or self.profile_evidence is not None
            or self.profile_matched_by is not None
        ):
            raise ValueError("an unmatched requirement must not claim profile evidence")
        return self


class ExcessSkill(BaseModel):
    """A profile skill no requirement asked for. Information, not a penalty."""

    skill: str = Field(min_length=1)
    canonical: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    matched_by: MatchKind
    alias: str | None = None
    evidence: Evidence


class UnmappedText(BaseModel):
    """Free text with no catalogue entry. Never invented into a skill."""

    side: UnmappedSide
    text: str = Field(min_length=1)
    evidence: Evidence


class MatchTable(BaseModel):
    matched: list[RequirementRow] = Field(default_factory=list)
    missing: list[RequirementRow] = Field(default_factory=list)
    unmapped: list[UnmappedText] = Field(default_factory=list)
    excess: list[ExcessSkill] = Field(default_factory=list)
    catalogue_rows: int = Field(ge=0, default=0)
    catalogue_version: str = "T-030"

    @property
    def requirement_count(self) -> int:
        return (
            len(self.matched)
            + len(self.missing)
            + len([row for row in self.unmapped if row.side == "requirement"])
        )

    def canonical_skills(self) -> set[str]:
        return {row.canonical for row in self.matched} | {row.canonical for row in self.missing}
