"""The runtime protocol's contracts (AGENT_PROTOCOL §4-6)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Decision = Literal["accept", "revise", "reassign", "retry", "split", "escalate", "skip"]


class BriefInput(BaseModel):
    artifact: str
    sha256: str


class BriefOutput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    path: str
    schema_path: str = Field(alias="schema", serialization_alias="schema")


class BriefBudget(BaseModel):
    max_tool_calls: int = Field(default=0, ge=0)
    max_model_calls: int = Field(default=0, ge=0)
    timeout_seconds: int = Field(default=120, gt=0)


class Brief(BaseModel):
    """The whole contract the worker receives — and nothing else."""

    id: str
    title: str
    objective: str
    inputs: list[BriefInput] = Field(default_factory=list)
    output: BriefOutput
    acceptance: list[str] = Field(min_length=1)
    allowed_tools: list[str] = Field(default_factory=list)
    budget: BriefBudget
    role: Literal["worker"] = "worker"


class Plan(BaseModel):
    tasks: list[Brief] = Field(min_length=1)


class EvidenceRef(BaseModel):
    artifact: str
    span: str


class Claim(BaseModel):
    text: str = Field(min_length=1)
    # Deliberately allowed to be empty at the schema level so the manager's gate can catch it.
    evidence: list[EvidenceRef] = Field(default_factory=list)


class Artifact(BaseModel):
    kind: str
    path: str
    sha256: str = Field(min_length=16)


class SelfCheck(BaseModel):
    criterion: str
    passed: bool
    evidence: str = ""


class ErrorInfo(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    error_class: str = Field(alias="class", serialization_alias="class")
    message: str
    at_step: str
    retryable: bool = False


class Diagnosis(BaseModel):
    root_cause: str
    evidence: str
    suggested_fix: str
    suggested_next_action: str


class TaskReport(BaseModel):
    status: Literal["done", "failed"]
    summary: str
    findings: list[str] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    artifacts: list[Artifact] = Field(default_factory=list)
    self_check: list[SelfCheck] = Field(default_factory=list)
    error: ErrorInfo | None = None
    diagnosis: Diagnosis | None = None


class Verification(BaseModel):
    decision: Decision
    checks: dict[str, bool] = Field(default_factory=dict)
    rationale: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
