"""The JD requirements contract (LLM line references + resolved spans).

Sibling of the profile schema. T-068: the model names the **line** a claim sits on and the code
finds the text. No verbatim copy appears in the model's output, so the copy-paste failure class is
gone by construction; the span is still the document's own words, resolved in
`app/chains/support.py`.
"""

from pydantic import BaseModel, Field

from app.schemas.profile import Evidence

LINE_DESCRIPTION = (
    "The number printed beside the line of the job description that states this item, e.g. 12 for "
    "a line shown as '12 | ...'. Read the number off; the [[section: ...]] annotation lines carry "
    "no number."
)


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
    line: int = Field(ge=1, description=LINE_DESCRIPTION)


class LLMCertificationRequirement(BaseModel):
    name: str = Field(min_length=1)
    required: bool = Field(
        description="True only when the JD demands the certification (required, must have)."
    )
    line: int = Field(ge=1, description=LINE_DESCRIPTION)


class LLMMinimumYears(BaseModel):
    value: float = Field(ge=0)
    line: int = Field(ge=1, description=LINE_DESCRIPTION)


class LLMRequirements(BaseModel):
    skills: list[LLMSkillRequirement] = Field(default_factory=list)
    min_years: LLMMinimumYears | None = None
    certifications: list[LLMCertificationRequirement] = Field(default_factory=list)
