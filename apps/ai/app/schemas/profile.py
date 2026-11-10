"""The candidate profile contract.

Two layers: `LLMProfile` is what the model is asked to produce (evidence is a verbatim quote),
and `CandidateProfile` is what the chain returns after resolving every quote to a character span
in the document. A claim without evidence is impossible in both.
"""

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    """A resolved pointer at the document: artifact, span label and real character offsets."""

    artifact: str
    span: str = Field(description="e.g. 'chars 120-180'")
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    page: int | None = None


class Skill(BaseModel):
    name: str = Field(min_length=1)
    evidence: Evidence


class Role(BaseModel):
    title: str = Field(min_length=1)
    employer: str | None = None
    evidence: Evidence


class YearsOfExperience(BaseModel):
    value: float = Field(ge=0)
    evidence: Evidence


class Education(BaseModel):
    institution: str = Field(min_length=1)
    degree: str | None = None
    evidence: Evidence


class Certification(BaseModel):
    name: str = Field(min_length=1)
    issuer: str | None = None
    evidence: Evidence


class CandidateProfile(BaseModel):
    skills: list[Skill] = Field(default_factory=list)
    roles: list[Role] = Field(default_factory=list)
    years: YearsOfExperience
    education: list[Education] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


# --- what the model produces (a quote, not offsets) --------------------------------------------


class LLMEvidence(BaseModel):
    quote: str = Field(
        min_length=1,
        description="A short verbatim quote from the document that contains the claim.",
    )


class LLMSkill(BaseModel):
    name: str = Field(min_length=1)
    evidence: LLMEvidence


class LLMRole(BaseModel):
    title: str = Field(min_length=1)
    employer: str | None = None
    evidence: LLMEvidence


class LLMYears(BaseModel):
    value: float = Field(ge=0, description="Whole years of professional experience.")
    evidence: LLMEvidence


class LLMEducation(BaseModel):
    institution: str = Field(min_length=1)
    degree: str | None = None
    evidence: LLMEvidence


class LLMCertification(BaseModel):
    name: str = Field(min_length=1)
    issuer: str | None = None
    evidence: LLMEvidence


class LLMProfile(BaseModel):
    skills: list[LLMSkill] = Field(default_factory=list)
    roles: list[LLMRole] = Field(default_factory=list)
    years: LLMYears
    education: list[LLMEducation] = Field(default_factory=list)
    certifications: list[LLMCertification] = Field(default_factory=list)
