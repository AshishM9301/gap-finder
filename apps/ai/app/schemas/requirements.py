"""The JD requirements contract (LLM quotes + resolved spans), sibling of the profile schema."""

from pydantic import BaseModel, Field

from app.schemas.profile import Evidence, LLMEvidence


class SkillRequirement(BaseModel):
    name: str = Field(min_length=1)
    required: bool
    min_years: float | None = Field(default=None, ge=0)
    evidence: Evidence


class CertificationRequirement(BaseModel):
    name: str = Field(min_length=1)
    required: bool
    evidence: Evidence


class MinimumYears(BaseModel):
    value: float = Field(ge=0)
    evidence: Evidence


class Requirements(BaseModel):
    skills: list[SkillRequirement] = Field(default_factory=list)
    min_years: MinimumYears | None = None
    certifications: list[CertificationRequirement] = Field(default_factory=list)
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


# --- what the model produces -------------------------------------------------------------------


class LLMSkillRequirement(BaseModel):
    name: str = Field(min_length=1)
    required: bool = Field(
        description="True only when the JD demands it (required, must have, essential, minimum). "
        "False for nice-to-have, preferred, plus or bonus."
    )
    min_years: float | None = Field(default=None, ge=0)
    evidence: LLMEvidence


class LLMCertificationRequirement(BaseModel):
    name: str = Field(min_length=1)
    required: bool
    evidence: LLMEvidence


class LLMMinimumYears(BaseModel):
    value: float = Field(ge=0)
    evidence: LLMEvidence


class LLMRequirements(BaseModel):
    skills: list[LLMSkillRequirement] = Field(default_factory=list)
    min_years: LLMMinimumYears | None = None
    certifications: list[LLMCertificationRequirement] = Field(default_factory=list)
