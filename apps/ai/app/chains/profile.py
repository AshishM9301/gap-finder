"""extract_profile: parsed documents → a validated `CandidateProfile` with cited spans.

The chain is a fixed sequence: assemble the text, read the largest section-aligned window that fits
the budget (T-063, recorded when something was left out), label its sections for the model (T-062),
redact, one structured model call, then resolve every quote to a real character span in the
document. A quote that is not in the document — even modulo whitespace and dash characters — is a
hard error. An **item** whose claim its own quote does not support is dropped and named in
`warnings` instead: one unsupported label out of fifteen must not kill the analysis (T-047). The
document's text never enters an exception or a log line.

The years claim is not an item (the schema needs a value), so it is resolved **in code** when the
model's own quote cannot be located: the chain looks for the document's own line that states the
number (T-050). Only a document that states no such number at all still fails — that is a document
problem, not an item problem.
"""

import uuid
from time import perf_counter
from typing import Any, Protocol

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.support import (
    Ambiguous,
    ChainBudgetExceeded,
    EvidenceError,
    Page,
    RetryableFailure,
    ambiguous_span,
    chain_attempts,
    ensure_model_budget,
    exclusion_warning,
    judgement_warning,
    labelled_text,
    pages_from_documents,
    read_window,
    record_model_call,
    repair_messages,
    require_in_quote,
    resolve_evidence,
    resolve_years,
    tokens_from_message,
)
from app.core.config import get_settings
from app.llm.pii import redact_messages, redact_text
from app.llm.registry import Role, model_for
from app.prompts.profile import (
    JUDGEMENT_PROMPT_VERSION,
    PROFILE_PROMPT_VERSION,
    judgement_messages,
    profile_messages,
)
from app.schemas.profile import (
    CandidateProfile,
    Certification,
    Education,
    Evidence,
    Judgement,
    JudgementStrength,
    LLMJudgements,
    LLMProfile,
    Skill,
    YearsOfExperience,
)
from app.schemas.profile import (
    Role as ProfileRole,
)


class ProfileExtractionError(RuntimeError):
    """A user-safe failure. The message says what failed, never what the document said."""


class StructuredModel(Protocol):
    model_name: str

    def with_structured_output(
        self, schema: type[BaseModel], *, include_raw: bool = False
    ) -> Any: ...


def _resolve_claim(claim: str, quote: str, pages: list[Page], full_text: str) -> Evidence:
    require_in_quote(claim, quote)
    return resolve_evidence(quote, pages, full_text)


def _resolve_years(quote: str, value: float, pages: list[Page], full_text: str) -> Evidence:
    """The years claim: resolved in code when the model's own quote cannot be located (T-050)."""
    return resolve_years(quote, pages, full_text, value=value)


def _excluded(warnings: list[str], kind: str, label: str) -> None:
    warnings.append(exclusion_warning(kind, label))


async def _ask_judge(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    chat_model: StructuredModel,
    skills: list[Skill],
    items: list[tuple[int, Ambiguous]],
) -> dict[int, JudgementStrength]:
    """One small call over the ambiguous spans only. Returns skill index → strength.

    The prompt is the claims, their triggers and their sentences — redacted, and nothing else. A
    failed or unparseable call returns `{}`, which the caller treats as unanswered (excluded and
    named), not as a pass.
    """
    messages = redact_messages(
        judgement_messages(
            [
                (number, skills[index].name, ambiguous.trigger, ambiguous.sentence)
                for number, (index, ambiguous) in enumerate(items, start=1)
            ]
        )
    )
    model_name = str(getattr(chat_model, "model_name", "unknown"))
    started = perf_counter()

    async def record(
        *, ok: bool, error: str | None, in_tokens: int = 0, out_tokens: int = 0
    ) -> None:
        await record_model_call(
            db,
            job_id=job_id,
            task_id=task_id,
            step="judge_ambiguity",
            role="judge",
            model_name=model_name,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            started=started,
            ok=ok,
            error=error,
        )

    try:
        await ensure_model_budget(db, job_id)
    except ChainBudgetExceeded:
        return {}

    structured = chat_model.with_structured_output(LLMJudgements, include_raw=True)
    try:
        result = await structured.ainvoke(messages)
    except Exception as error:
        await record(ok=False, error=type(error).__name__)
        return {}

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
        return {}
    try:
        judgements = LLMJudgements.model_validate(parsed)
    except ValidationError:
        await record(
            ok=False,
            error="ValidationError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        return {}

    await record(ok=True, error=None, in_tokens=input_tokens, out_tokens=output_tokens)

    by_number: dict[int, JudgementStrength] = {}
    for entry in judgements.judgements:
        if 1 <= entry.index <= len(items):
            by_number.setdefault(entry.index, entry.strength)
    return {
        index: by_number[number]
        for number, (index, _ambiguous) in enumerate(items, start=1)
        if number in by_number
    }


async def _judge_ambiguities(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    injected_model: StructuredModel | None,
    skills: list[Skill],
    full_text: str,
    warnings: list[str],
) -> tuple[list[Skill], bool]:
    """Resolve the spans the deterministic triage could not read (T-066).

    No ambiguous span means **no call at all** — the tests count the `llm_calls` rows. Past the cap,
    the extra spans are dropped and named rather than growing the prompt. A `negated` verdict, a
    missing verdict and a failed call all follow the exclusion policy: the claim goes and is named.

    Returns the surviving skills and whether the judgement prompt was used (for `prompt_versions`).
    """
    found: list[tuple[int, Ambiguous]] = []
    for index, skill in enumerate(skills):
        ambiguous = ambiguous_span(full_text, skill.evidence.char_start, skill.evidence.char_end)
        if ambiguous is not None:
            found.append((index, ambiguous))

    if not found:
        return skills, False

    cap = max(0, get_settings().ambiguity_max_spans)
    judged = found[:cap]
    judged_indexes = {index for index, _ambiguous in judged}
    triggers = {index: ambiguous.trigger for index, ambiguous in found}
    dropped: set[int] = set()
    verdicts: dict[int, JudgementStrength] = {}

    if judged:
        chat_model = injected_model or model_for("judge")
        verdicts = await _ask_judge(
            db,
            job_id=job_id,
            task_id=task_id,
            chat_model=chat_model,
            skills=skills,
            items=judged,
        )

    for index, ambiguous in found:
        strength = verdicts.get(index) if index in judged_indexes else None
        if strength is None or strength == "negated":
            dropped.add(index)
            warnings.append(
                judgement_warning(
                    "skills",
                    skills[index].name,
                    ambiguous.trigger,
                    reason="negated" if strength == "negated" else "unanswered",
                )
            )

    kept: list[Skill] = []
    for index, skill in enumerate(skills):
        if index in dropped:
            continue
        strength = verdicts.get(index)
        if strength is not None:
            skill = Skill(
                name=skill.name,
                evidence=skill.evidence.model_copy(
                    update={"judgement": Judgement(strength=strength, trigger=triggers[index])}
                ),
            )
        kept.append(skill)
    return kept, bool(judged)


async def extract_profile(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    documents: list[Document],
    task_id: uuid.UUID | None = None,
    role: Role = "worker",
    model: StructuredModel | None = None,
    max_chars: int | None = None,
) -> CandidateProfile:
    pages, full_text = pages_from_documents(documents)
    if not pages or not full_text.strip():
        raise ProfileExtractionError("The document has no text to profile.")

    limit = max_chars or get_settings().profile_max_chars
    warnings: list[str] = []
    window = read_window(full_text, limit)
    warnings.extend(window.warnings(document="your resume"))

    prompt_text = redact_text(labelled_text(window.text))
    chat_model = model or model_for(role)
    messages = profile_messages(prompt_text)
    attempts = chain_attempts()
    failure: RetryableFailure | None = None

    for attempt in range(1, attempts + 1):
        try:
            await ensure_model_budget(db, job_id)
        except ChainBudgetExceeded as error:
            raise ProfileExtractionError(str(error)) from None

        try:
            return await _attempt(
                db,
                job_id=job_id,
                task_id=task_id,
                role=role,
                chat_model=chat_model,
                judge_model=model,
                pages=pages,
                full_text=full_text,
                warnings=warnings,
                messages=messages,
                failure=failure,
            )
        except RetryableFailure as caught:
            failure = caught
            if attempt == attempts:
                raise ProfileExtractionError(caught.message) from None

    raise ProfileExtractionError("The profile could not be validated.")


async def _attempt(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    role: Role,
    chat_model: StructuredModel,
    judge_model: StructuredModel | None,
    pages: list[Page],
    full_text: str,
    warnings: list[str],
    messages: list[BaseMessage],
    failure: RetryableFailure | None,
) -> CandidateProfile:
    """One model turn, validated by the same rules every time. A bad turn is `RetryableFailure`."""
    model_name = str(getattr(chat_model, "model_name", "unknown"))
    structured = chat_model.with_structured_output(LLMProfile, include_raw=True)
    sent = messages if failure is None else repair_messages(messages, failure)
    started = perf_counter()

    async def record(
        *, ok: bool, error: str | None, in_tokens: int = 0, out_tokens: int = 0
    ) -> None:
        await record_model_call(
            db,
            job_id=job_id,
            task_id=task_id,
            step="extract_profile",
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
        raise RetryableFailure("The profile extraction call failed.", claim="profile") from None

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
        raise RetryableFailure("The model did not return a valid profile.", claim="profile")

    try:
        llm_profile = LLMProfile.model_validate(parsed)
    except ValidationError:
        await record(
            ok=False,
            error="ValidationError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure(
            "The model did not return a valid profile.", claim="profile"
        ) from None

    try:
        skills: list[Skill] = []
        for item in llm_profile.skills:
            try:
                skills.append(
                    Skill(
                        name=item.name,
                        evidence=_resolve_claim(item.name, item.evidence.quote, pages, full_text),
                    )
                )
            except EvidenceError:
                _excluded(warnings, "skills", item.name)

        # T-066: a deterministic triage marks what a rule cannot read; one small call judges those.
        skills, judged = await _judge_ambiguities(
            db,
            job_id=job_id,
            task_id=task_id,
            injected_model=judge_model,
            skills=skills,
            full_text=full_text,
            warnings=warnings,
        )
        prompt_versions = {"profile": PROFILE_PROMPT_VERSION}
        if judged:
            prompt_versions["judgement"] = JUDGEMENT_PROMPT_VERSION

        roles: list[ProfileRole] = []
        for item in llm_profile.roles:
            try:
                roles.append(
                    ProfileRole(
                        title=item.title,
                        employer=item.employer,
                        evidence=_resolve_claim(item.title, item.evidence.quote, pages, full_text),
                    )
                )
            except EvidenceError:
                _excluded(warnings, "roles", item.title)

        education: list[Education] = []
        for item in llm_profile.education:
            try:
                education.append(
                    Education(
                        institution=item.institution,
                        degree=item.degree,
                        evidence=_resolve_claim(
                            item.institution, item.evidence.quote, pages, full_text
                        ),
                    )
                )
            except EvidenceError:
                _excluded(warnings, "education", item.institution)

        certifications: list[Certification] = []
        for item in llm_profile.certifications:
            try:
                certifications.append(
                    Certification(
                        name=item.name,
                        issuer=item.issuer,
                        evidence=_resolve_claim(item.name, item.evidence.quote, pages, full_text),
                    )
                )
            except EvidenceError:
                _excluded(warnings, "certifications", item.name)

        profile = CandidateProfile(
            skills=skills,
            roles=roles,
            years=YearsOfExperience(
                value=llm_profile.years.value,
                evidence=_resolve_years(
                    llm_profile.years.evidence.quote,
                    llm_profile.years.value,
                    pages,
                    full_text,
                ),
            ),
            education=education,
            certifications=certifications,
            prompt_versions=prompt_versions,
            warnings=warnings,
        )
    except EvidenceError as error:
        # Only the years claim can reach this: the optional items were handled above.
        await record(
            ok=False,
            error="EvidenceError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure(str(error), claim="years of experience") from None
    except Exception:
        await record(
            ok=False,
            error="ValidationError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure("The profile could not be validated.", claim="profile") from None

    await record(ok=True, error=None, in_tokens=input_tokens, out_tokens=output_tokens)
    return profile
