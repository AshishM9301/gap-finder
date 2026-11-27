"""The candidate profile contract.

Two layers: `LLMProfile` is what the model is asked to produce (evidence is a verbatim quote),
and `CandidateProfile` is what the chain returns after resolving every quote to a character span
in the document. A claim without evidence is impossible in both.
"""

from typing import Literal

from pydantic import BaseModel, Field

#: How well a sentence supports the claim that sits in it (T-066). A strength, not a boolean:
#: "mentioned" and "evidenced" are both kept, but the report can say which one it is.
JudgementStrength = Literal["evidenced", "mentioned", "negated"]


class Judgement(BaseModel):
    """The model's verdict on one **ambiguous** span, and the rule that made it ambiguous.

    It lives on the `Evidence` because the evidence is what travels: the matcher copies the skill's
    evidence onto the requirement row unchanged, so the verdict reaches the report without the
    matching layer knowing it exists.
    """

    strength: JudgementStrength
    trigger: str = Field(min_length=1)


class Evidence(BaseModel):
    """A resolved pointer at the document: artifact, span label and real character offsets."""

    artifact: str
    span: str = Field(description="e.g. 'chars 120-180'")
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    page: int | None = None
    judgement: Judgement | None = None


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
    """A certification claim with its evidence span.

    The chain writes `name` as a quote from the document (`require_in_quote` applies). The scan
    writes it as the catalogue's display label — an acronym-only mention can have `name =
    "Certified Kubernetes Administrator (CKA)"` with a quote as short as `CKA`. For scan fixtures
    the **evidence span**, not the name, is the citation (T-078).
    """

    name: str = Field(min_length=1)
    issuer: str | None = None
    evidence: Evidence


class CandidateProfile(BaseModel):
    skills: list[Skill] = Field(default_factory=list)
    roles: list[Role] = Field(default_factory=list)
    years: YearsOfExperience | None = None      # ← was: years: YearsOfExperience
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


# --- what the judgement call produces (T-066) ----------------------------------------------------


class LLMJudgement(BaseModel):
    """One verdict. `index` is the item's number in the prompt, echoed back by the model."""

    index: int = Field(ge=0)
    strength: JudgementStrength


class LLMJudgements(BaseModel):
    """One entry per item. A missing entry is an unanswered item, never a pass (T-066)."""

    judgements: list[LLMJudgement] = Field(default_factory=list)
