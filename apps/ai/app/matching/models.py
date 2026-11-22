"""The match table: requirements → matched / missing / unmapped, plus the profile's excess.

Every row carries the evidence the chains resolved: the JD span on the requirement side and the
document span on the profile side. A "matched" row without both sides is refused by the model, so a
match can never be a claim without a citation.

Requirements partition into `matched` + `missing` + `unmapped` — exactly once each. `unmapped`
is the fourth bucket the brief asks for: a requirement the catalogue cannot resolve is a
*question*, not a gap, so it is not counted as missing — unless the JD wrote it as a **single
name**, which is something we can prove absent (T-065). `excess` is profile-side: a skill no
requirement asked for.
"""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.profile import Evidence

#: How a row found its skill. `wording` is the only one that does **not** go through the catalogue:
#: a requirement the catalogue cannot resolve was searched for in the profile with the JD's own
#: words (T-065), so the row says so instead of pretending an alias did it.
MatchKind = Literal["exact", "alias", "normalised", "wording"]
RequirementStatus = Literal["matched", "missing"]
UnmappedSide = Literal["requirement", "profile"]


class RequirementRow(BaseModel):
    """One JD requirement and, when it is matched, the profile skill that satisfied it.

    `matched_by` / `alias` describe how the **requirement** was canonicalised;
    `profile_matched_by` / `profile_alias` describe how the matching **profile skill** was.

    A `wording` row never went through the catalogue: the requirement could not be resolved, so the
    profile was searched with the JD's own phrase and `alias` is the term that found it (T-065).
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


# --- the flag override, chain → report (T-067) ---------------------------------------------------
#
# `required` is reconciled in the JD chain: the model's verdict and a deterministic keyword scan of
# the requirement's own line (and the heading above it) are two signals, and when they disagree the
# keyword wins. The chain says so in `Requirements.warnings` with a machine-readable prefix, so the
# report can attach the note to the requirement it belongs to. Shape:
# `flag_overridden|<requirement>|<sentence>`; only the requirement is parsed, the sentence is free
# text (and may contain `|`).

FLAG_OVERRIDE_PREFIX = "flag_overridden"

#: The longest a quoted JD line may be inside a note — the note is copy, not a transcript.
_FLAG_NOTE_LINE_CHARS = 160


def flag_override_warning(
    name: str,
    *,
    model_required: bool,
    required: bool,
    keyword: str,
    heading: str | None,
    line: str,
) -> str:
    """The note naming the disagreement and the JD wording that decided it (T-067).

    The keyword and the deciding heading (or line) are the document's own words — they are already
    in the user's payload; nothing here is logged or written to a doc.
    """
    status = "required" if required else "not required"
    model_read = "required" if model_required else "not required"
    if heading is not None:
        basis = f"the section {heading!r} says {keyword!r}"
    else:
        clipped = line if len(line) <= _FLAG_NOTE_LINE_CHARS else line[:_FLAG_NOTE_LINE_CHARS] + "…"
        basis = f"its line says {keyword!r} ({clipped!r})"
    sentence = f"{name!r} is {status}: {basis} (the model read it as {model_read})."
    return f"{FLAG_OVERRIDE_PREFIX}|{name}|{sentence}"


def split_flag_overrides(warnings: Sequence[str]) -> tuple[dict[str, str], list[str]]:
    """Separate the per-requirement flag notes from the rest of the chain warnings (T-067).

    An unparseable entry stays in the warnings list — a note is never lost, it only moves to the
    requirement it names when the shape is intact.
    """
    notes: dict[str, str] = {}
    rest: list[str] = []
    for warning in warnings:
        prefix, separator, remainder = warning.partition("|")
        if separator and prefix == FLAG_OVERRIDE_PREFIX:
            name, separator, note = remainder.partition("|")
            if separator and name and note:
                notes[name] = note
                continue
        rest.append(warning)
    return notes, rest


# --- the deterministic scan (T-064) -------------------------------------------------------------


class ScannedSkill(BaseModel):
    """A skill the document evidences, with **the document's own text** at that span.

    `term` is not the catalogue's name: it is the slice the scan found (`K8s`, not `Kubernetes`), so
    a reader can always check the claim against the document. `matched_by` / `alias` say how the
    resolver got from that slice to `canonical`.
    """

    canonical: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    matched_by: MatchKind
    alias: str | None = None
    term: str = Field(min_length=1)
    evidence: Evidence

    @model_validator(mode="after")
    def _term_is_the_span(self) -> "ScannedSkill":
        if len(self.term) != self.evidence.char_end - self.evidence.char_start:
            raise ValueError("a scanned term must be exactly the text of its span")
        return self


class ScannedCertification(BaseModel):
    """A certification the document states. `name` is the catalogue's, `term` the document's."""

    name: str = Field(min_length=1)
    issuer: str | None = None
    term: str = Field(min_length=1)
    evidence: Evidence

    @model_validator(mode="after")
    def _term_is_the_span(self) -> "ScannedCertification":
        if len(self.term) != self.evidence.char_end - self.evidence.char_start:
            raise ValueError("a scanned term must be exactly the text of its span")
        return self


class ScannedYears(BaseModel):
    """The document's stated total experience — the value and the phrase that states it."""

    value: float = Field(ge=0)
    term: str = Field(min_length=1)
    evidence: Evidence

    @model_validator(mode="after")
    def _term_is_the_span(self) -> "ScannedYears":
        if len(self.term) != self.evidence.char_end - self.evidence.char_start:
            raise ValueError("a scanned term must be exactly the text of its span")
        return self


class ScanResult(BaseModel):
    """What the deterministic scan read out of a document: skills, certifications, years, level.

    Every item carries a span in the **verbatim** document. The scan never invents: an item with no
    span cannot be constructed, and the caller never has to trust a name without a citation.
    """

    skills: list[ScannedSkill] = Field(default_factory=list)
    certifications: list[ScannedCertification] = Field(default_factory=list)
    years: ScannedYears | None = None
    level: int | None = Field(default=None, ge=1)
    level_term: str | None = None
    level_evidence: Evidence | None = None
    catalogue_rows: int = Field(ge=0, default=0)
    certificate_rows: int = Field(ge=0, default=0)

    @model_validator(mode="after")
    def _the_level_is_all_or_nothing(self) -> "ScanResult":
        parts = (self.level, self.level_term, self.level_evidence)
        if any(part is None for part in parts) and any(part is not None for part in parts):
            raise ValueError("a scanned level needs its term and its evidence")
        return self
