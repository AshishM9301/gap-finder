"""extract_requirements: a parsed job description → validated requirements with cited spans.

Sibling of `extract_profile`: same section-aligned window (T-063), same section labels for the model
(T-062), same schema discipline, same ledger. T-068 removed the model's copy step: the call returns
the **complete requirement list with a flag and a line reference, no quotes**, and the code finds
every span from the document's own text. The reference is a number the prompt **prints** beside each
document line (T-068 R1), so the model reads it instead of counting it. The prompt still says
`required` comes from the JD's own wording, and T-067 reconciles that verdict with a deterministic
keyword scan of the same line.

A missed requirement is a missed gap, so the deterministic catalogue scan reads the same window the
model read: any catalogue skill in the JD that the model did not list is **added** from the
document's own span and named in `warnings`. A single requirement that cannot be evidenced is still
dropped and named (T-050): a dropped requirement is a question, never a gap.
"""

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Protocol

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.support import (
    ChainBudgetExceeded,
    EvidenceError,
    Page,
    RetryableFailure,
    chain_attempts,
    coverage_warning,
    ensure_model_budget,
    exclusion_warning,
    numbered_text,
    pages_from_documents,
    read_window,
    record_model_call,
    repair_messages,
    resolve_line_evidence,
    resolve_line_number,
    tokens_from_message,
)
from app.core.config import get_settings
from app.llm.pii import redact_text
from app.llm.registry import Role, model_for
from app.matching.canonicalise import Canonicaliser, load_canonicaliser, scan_document
from app.matching.matcher import deduplicate_requirements
from app.matching.models import ScanResult, flag_override_warning
from app.parsers.base import Section, detect_sections
from app.prompts.requirements import REQUIREMENTS_PROMPT_VERSION, requirements_messages
from app.schemas.requirements import (
    CertificationRequirement,
    LLMRequirements,
    MinimumYears,
    Requirements,
    SkillRequirement,
)


class RequirementsExtractionError(RuntimeError):
    """A user-safe failure. The message says what failed, never what the JD said."""


class StructuredModel(Protocol):
    model_name: str

    def with_structured_output(
        self, schema: type[BaseModel], *, include_raw: bool = False
    ) -> Any: ...


# --- the flag reconciliation (T-067) ------------------------------------------------------------
#
# `required` decides the coverage denominator, so it gets two signals: the model's verdict and the
# JD's own wording on the requirement's line (then the heading above it). The list is deliberately
# narrow — "strong" and "good" are not flags — and when it finds nothing the model's verdict stands.
# When the two disagree the keyword wins, and the disagreement is named in `warnings`.
#
# The safety net must never be worse than the model it overrides (T-067 R1): a keyword only wins
# on a basis that is confidently the requirement's context. A heading the section detector skipped
# — a JD writing "Nice to have:", which the detector's title-case rule does not accept — is still a
# heading here, and a heading with no flag wording **ends** the search: a requirement must not
# inherit a flag from a section two headings above it. When the basis is doubtful the model's
# verdict stands and no note is emitted.

REQUIRED_FLAG_TERMS = (
    "must have",
    "must-have",
    "requirements",
    "required",
    "essential",
    "minimum",
    "must",
)
PREFERRED_FLAG_TERMS = (
    "nice to have",
    "nice-to-have",
    "good to have",
    "preferred",
    "desirable",
    "bonus",
    "a plus",
    "plus",
)

#: Longest-first, so "must have" is never read as "must" and "a plus" is never read as "plus".
_FLAG_TERMS: tuple[tuple[str, bool], ...] = tuple(
    sorted(
        [(term, True) for term in REQUIRED_FLAG_TERMS]
        + [(term, False) for term in PREFERRED_FLAG_TERMS],
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
)
_FLAG_REQUIRED = {term: required for term, required in _FLAG_TERMS}
_FLAG_PATTERN = re.compile(
    "|".join(rf"(?<![\w-]){re.escape(term)}(?![\w-])" for term, _ in _FLAG_TERMS),
    re.IGNORECASE,
)


def _is_required_term(term: str) -> bool:
    """Which way a matched term points. Only a term in the list can reach here."""
    return _FLAG_REQUIRED[term.casefold()]


@dataclass(frozen=True)
class FlagSignal:
    """The JD's own verdict for a requirement, and the words that carried it (T-067)."""

    required: bool
    keyword: str
    heading: str | None
    line: str


@dataclass(frozen=True)
class _FlagHit:
    keyword: str
    required: bool
    distance: int


def _closest_flag_term(text: str, span_start: int, span_end: int) -> _FlagHit | None:
    """The keyword nearest the requirement's span; ties go to the earlier one."""
    best: _FlagHit | None = None
    for match in _FLAG_PATTERN.finditer(text):
        if match.end() <= span_start:
            distance = span_start - match.end()
        elif match.start() >= span_end:
            distance = match.start() - span_end
        else:
            distance = 0
        hit = _FlagHit(
            keyword=match.group(0),
            required=_is_required_term(match.group(0)),
            distance=distance,
        )
        if best is None or hit.distance < best.distance:
            best = hit
    return best


#: The shape a context line must have to carry a flag: the detector's own budget (T-062), applied
#: case-insensitively so a JD's "Nice to have:" is not lost (T-067 R1).
_CONTEXT_MAX_CHARS = 60
_CONTEXT_MAX_WORDS = 6
_CONTEXT_LIST_MARKS = frozenset("-*•–—")


def _label_like(line: str) -> str | None:
    """The label a colon-ended, heading-shaped line carries — whatever its case (T-067 R1).

    T-062's detector accepts all caps or title case, so *"Nice to have:"* is not a section there.
    The flag scan is local and its failure mode is much worse than a missing label (it can flip a
    correct verdict), so it accepts the same **shape** the detector wants without the case rule:
    short, one line, ending with a colon, not a list item. Returns the label, colon removed.
    """
    candidate = line.strip()
    if not candidate.endswith(":") or len(candidate) > _CONTEXT_MAX_CHARS:
        return None
    if candidate[0] in _CONTEXT_LIST_MARKS or candidate[0].isdigit():
        return None
    label = candidate.rstrip(":").strip()
    if not label or ":" in label or len(label.split()) > _CONTEXT_MAX_WORDS:
        return None
    return label


def _nearest_heading(full_text: str, line_start: int, sections: Sequence[Section]) -> str:
    """The nearest preceding heading, from the detector or a label-like line it skipped (T-067 R1).

    The **nearest** line wins, so a heading the detector missed still shadows the one above it: a
    requirement under "Nice to have:" must not inherit "Requirements". A nearest heading with no
    flag wording returns its label too — the caller then finds no keyword and leaves the model's
    verdict alone, which is the point: doubtful context never overrides.
    """
    best_start = -1
    best_label = ""
    for section in sections:
        if section.start < line_start and section.start > best_start:
            best_start = section.start
            best_label = section.label

    cursor = 0
    for line in full_text.split("\n"):
        if cursor >= line_start:
            break
        if cursor > best_start:
            label = _label_like(line)
            if label is not None:
                best_start = cursor
                best_label = label
        cursor += len(line) + 1
    return best_label


def flag_signal(full_text: str, evidence: Any, sections: Sequence[Section]) -> FlagSignal | None:
    """The keyword signal for one requirement: its own line first, then the heading above it.

    The closest context wins: a requirement's line is about the requirement, so a keyword there
    decides before the heading it sits in. A line with no keyword inherits the **nearest** heading
    ("NICE TO HAVE", or a mixed-case "Nice to have:" the detector skipped), which is how a bare
    list under a heading is read. A heading with no keyword stops the inheritance, and no keyword
    anywhere means the model's verdict stands — `None`, never a guess (T-067 R1).
    """
    start = max(0, min(len(full_text), int(evidence.char_start)))
    end = max(start, min(len(full_text), int(evidence.char_end)))
    line_start = full_text.rfind("\n", 0, start) + 1
    line_end = full_text.find("\n", end)
    if line_end == -1:
        line_end = len(full_text)
    line = full_text[line_start:line_end]

    hit = _closest_flag_term(line, start - line_start, end - line_start)
    if hit is not None:
        return FlagSignal(required=hit.required, keyword=hit.keyword, heading=None, line=line)

    heading = _nearest_heading(full_text, line_start, sections)
    if heading:
        heading_hit = _closest_flag_term(heading, 0, 0)
        if heading_hit is not None:
            return FlagSignal(
                required=heading_hit.required,
                keyword=heading_hit.keyword,
                heading=heading,
                line=line,
            )
    return None


async def extract_requirements(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    documents: list[Document],
    task_id: uuid.UUID | None = None,
    role: Role = "worker",
    model: StructuredModel | None = None,
    max_chars: int | None = None,
    canonicaliser: Canonicaliser | None = None,
) -> Requirements:
    pages, full_text = pages_from_documents(documents)
    if not pages or not full_text.strip():
        raise RequirementsExtractionError("The job description has no text.")

    limit = max_chars or get_settings().requirements_max_chars
    warnings: list[str] = []
    window = read_window(full_text, limit)
    warnings.extend(window.warnings(document="the job description"))

    # The completeness safety net (T-068) reads the **same prefix** the model read, so a requirement
    # can never be added from text the report says was never read (T-064's warning).
    catalogue = canonicaliser or await load_canonicaliser(db)
    # This side reads a **requirement list**: a vendor written inside a certification's name is the
    # credential's name, not a skill the JD asks for (T-076) — the profile side keeps it.
    scan = scan_document(window.text, catalogue, pages=pages, suppress_issuer_skills=True)

    prompt_body, line_map = numbered_text(window.text)
    prompt_text = redact_text(prompt_body)
    chat_model = model or model_for(role)
    messages = requirements_messages(prompt_text)
    attempts = chain_attempts()
    failure: RetryableFailure | None = None

    for attempt in range(1, attempts + 1):
        try:
            await ensure_model_budget(db, job_id)
        except ChainBudgetExceeded as error:
            raise RequirementsExtractionError(str(error)) from None

        try:
            return await _attempt(
                db,
                job_id=job_id,
                task_id=task_id,
                role=role,
                chat_model=chat_model,
                pages=pages,
                full_text=full_text,
                warnings=warnings,
                messages=messages,
                failure=failure,
                line_map=line_map,
                scan=scan,
                canonicaliser=catalogue,
            )
        except RetryableFailure as caught:
            failure = caught
            if attempt == attempts:
                raise RequirementsExtractionError(caught.message) from None

    raise RequirementsExtractionError("The requirements could not be validated.")


async def _attempt(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    role: Role,
    chat_model: StructuredModel,
    pages: list[Page],
    full_text: str,
    warnings: list[str],
    messages: list[BaseMessage],
    failure: RetryableFailure | None,
    line_map: list[int | None],
    scan: ScanResult,
    canonicaliser: Canonicaliser,
) -> Requirements:
    """One model turn, validated by the same rules every time. A bad turn is `RetryableFailure`."""
    model_name = str(getattr(chat_model, "model_name", "unknown"))
    structured = chat_model.with_structured_output(LLMRequirements, include_raw=True)
    sent = messages if failure is None else repair_messages(messages, failure, quote_based=False)
    started = perf_counter()

    async def record(
        *, ok: bool, error: str | None, in_tokens: int = 0, out_tokens: int = 0
    ) -> None:
        await record_model_call(
            db,
            job_id=job_id,
            task_id=task_id,
            step="extract_requirements",
            role=role,
            model_name=model_name,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            started=started,
            ok=ok,
            error=error,
        )

    try:
        result = await structured.ainvoke(sent)
    except Exception as error:
        await record(ok=False, error=type(error).__name__)
        raise RetryableFailure(
            "The requirements extraction call failed.", claim="job description"
        ) from None

    if isinstance(result, dict):
        raw = result.get("raw")
        parsed = result.get("parsed")
        parsing_error = result.get("parsing_error")
    else:
        raw = None
        parsed = result
        parsing_error = None

    input_tokens, output_tokens = tokens_from_message(raw if isinstance(raw, AIMessage) else None)

    if parsing_error is not None or parsed is None:
        await record(
            ok=False,
            error="StructuredOutputError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure(
            "The model did not return valid requirements.", claim="job description"
        )

    try:
        llm_requirements = LLMRequirements.model_validate(parsed)
    except ValidationError:
        await record(
            ok=False,
            error="ValidationError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure(
            "The model did not return valid requirements.", claim="job description"
        ) from None

    sections = detect_sections(full_text)

    try:
        skills: list[SkillRequirement] = []
        for item in llm_requirements.skills:
            try:
                evidence = resolve_line_evidence(
                    item.name,
                    item.line,
                    line_map,
                    full_text,
                    pages,
                    number=item.min_years,
                )
            except EvidenceError:
                # T-050: the same per-item exclusion the CV chain has. A dropped requirement is a
                # question, not a gap - it never reaches the matcher. The kind says "job", so the
                # report can tell the two sides apart (T-048).
                warnings.append(exclusion_warning("job requirements", item.name))
                continue

            # T-067: the model's flag and the JD's own wording are two signals; the keyword wins
            # when they disagree, and the note says which words decided it. No keyword means the
            # model's verdict stands.
            required = item.required
            signal = flag_signal(full_text, evidence, sections)
            if signal is not None and signal.required != item.required:
                required = signal.required
                warnings.append(
                    flag_override_warning(
                        item.name,
                        model_required=item.required,
                        required=required,
                        keyword=signal.keyword,
                        heading=signal.heading,
                        line=signal.line,
                    )
                )

            skills.append(
                SkillRequirement(
                    name=item.name,
                    required=required,
                    min_years=item.min_years,
                    evidence=evidence,
                )
            )

        # The completeness cross-check (T-068): a catalogue skill the JD names and the model did not
        # list is added, so a dropped requirement cannot become a silent missed gap.
        skills = _add_unlisted_skills(
            skills,
            scan,
            canonicaliser=canonicaliser,
            full_text=full_text,
            sections=sections,
            warnings=warnings,
        )

        # T-074: a model that lists a requirement twice still yields one requirement. The chain
        # owns the warning — `warnings` is the route to the report — and the guard keeps it once
        # even if a later attempt replays the same list.
        skills, repeated = deduplicate_requirements(skills, canonicaliser)
        for note in repeated:
            if note not in warnings:
                warnings.append(note)

        certifications: list[CertificationRequirement] = []
        for item in llm_requirements.certifications:
            try:
                certifications.append(
                    CertificationRequirement(
                        name=item.name,
                        required=item.required,
                        evidence=resolve_line_evidence(
                            item.name, item.line, line_map, full_text, pages
                        ),
                    )
                )
            except EvidenceError:
                warnings.append(exclusion_warning("job certifications", item.name))

        min_years: MinimumYears | None = None
        if llm_requirements.min_years is not None:
            try:
                min_years = MinimumYears(
                    value=llm_requirements.min_years.value,
                    evidence=resolve_line_number(
                        llm_requirements.min_years.value,
                        llm_requirements.min_years.line,
                        line_map,
                        full_text,
                        pages,
                    ),
                )
            except EvidenceError:
                # The overall minimum is optional in the schema, so it is droppable: the score then
                # treats the experience as unknown (the documented deterministic degradation).
                warnings.append(
                    exclusion_warning("job requirements", "the overall experience minimum")
                )

        requirements = Requirements(
            skills=skills,
            min_years=min_years,
            certifications=certifications,
            prompt_versions={"requirements": REQUIREMENTS_PROMPT_VERSION},
            warnings=warnings,
        )
    except Exception:
        await record(
            ok=False,
            error="ValidationError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure(
            "The requirements could not be validated.", claim="job description"
        ) from None

    await record(ok=True, error=None, in_tokens=input_tokens, out_tokens=output_tokens)
    return requirements


def _add_unlisted_skills(
    skills: list[SkillRequirement],
    scan: ScanResult,
    *,
    canonicaliser: Canonicaliser,
    full_text: str,
    sections: list[Section],
    warnings: list[str],
) -> list[SkillRequirement]:
    """Every catalogue skill the JD names is a requirement, even when the model missed it (T-068).

    A dropped requirement is a missed gap: the user is told they are ready for a job they are not.
    The scan is deterministic and every item carries its own span, so an unlisted item is added with
    the document's own words and named in `warnings`. Its flag comes from the same keyword signal as
    any other requirement; a plain mention with no signal counts as required.
    """
    covered: set[str] = set()
    for requirement in skills:
        hit = canonicaliser.canonicalise(requirement.name)
        if hit is not None:
            covered.add(hit.skill)

    added: list[SkillRequirement] = []
    for scanned in scan.skills:
        if scanned.canonical in covered:
            continue
        covered.add(scanned.canonical)
        signal = flag_signal(full_text, scanned.evidence, sections)
        added.append(
            SkillRequirement(
                name=scanned.term,
                required=signal.required if signal is not None else True,
                min_years=None,
                evidence=scanned.evidence,
            )
        )
        warnings.append(coverage_warning("job requirements", scanned.term))
    return [*skills, *added]
