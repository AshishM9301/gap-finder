"""extract_profile: parsed documents → a validated `CandidateProfile` with cited spans.

The chain is a fixed sequence: assemble the text, truncate to a bounded window (recorded), redact,
one structured model call, then resolve every quote to a real character span in the document. Any
quote that is not in the document, or does not contain its claim, is a hard error. The document's
text never enters an exception or a log line.
"""

import uuid
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Protocol

from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.cost import estimate_cost
from app.llm.caller import provider_for, row_role
from app.llm.pii import redact_text
from app.llm.registry import Role, model_for
from app.observability.usage import record_llm_call
from app.prompts.profile import PROFILE_PROMPT_VERSION, profile_messages
from app.schemas.profile import (
    CandidateProfile,
    Certification,
    Education,
    Evidence,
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


@dataclass(frozen=True)
class _Page:
    text: str
    start: int
    end: int
    source: str
    number: int | None


def _pages(documents: list[Document]) -> tuple[list[_Page], str]:
    pages: list[_Page] = []
    cursor = 0

    for index, document in enumerate(documents):
        text = document.page_content
        if not text:
            continue
        if pages:
            cursor += 2  # the "\n\n" join
        start = cursor
        cursor += len(text)
        pages.append(
            _Page(
                text=text,
                start=start,
                end=cursor,
                source=str(document.metadata.get("source") or "document"),
                number=int(document.metadata.get("page") or index + 1),
            )
        )

    return pages, "\n\n".join(page.text for page in pages)


def _truncate(text: str, limit: int) -> int:
    window = text[:limit]
    cut = window.rfind("\n\n")
    if cut < limit // 2:
        cut = window.rfind(". ")
    if cut < limit // 2:
        cut = window.rfind(" ")
    return cut if cut > 0 else limit


def _tokens(message: AIMessage | None) -> tuple[int, int]:
    if message is None:
        return 0, 0
    usage = getattr(message, "usage_metadata", None) or {}
    return int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)


def _resolve_evidence(quote: str, pages: list[_Page], full_text: str) -> Evidence:
    index = full_text.find(quote)
    if index == -1:
        index = full_text.lower().find(quote.lower())
    if index == -1:
        # The quote is document content: never echo it.
        raise ProfileExtractionError("The model cited evidence that is not in the document.")

    end = index + len(quote)
    page = next(
        (candidate for candidate in pages if candidate.start <= index < candidate.end), None
    )
    return Evidence(
        artifact=page.source if page else pages[0].source,
        span=f"chars {index}-{end}",
        char_start=index,
        char_end=end,
        page=page.number if page else None,
    )


def _require(claim: str, quote: str) -> None:
    if claim.strip().lower() not in quote.lower():
        raise ProfileExtractionError("The cited evidence does not support the claim.")


async def _record(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    step: str,
    role: Role,
    model_name: str,
    input_tokens: int,
    output_tokens: int,
    latency_ms: int,
    ok: bool,
    error: str | None,
) -> None:
    await record_llm_call(
        db,
        job_id=job_id,
        task_id=task_id,
        step=step,
        role=row_role(role),
        provider=provider_for(role),
        model=model_name,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=estimate_cost(role, input_tokens, output_tokens),
        latency_ms=latency_ms,
        ok=ok,
        error=error,
    )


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
    pages, full_text = _pages(documents)
    if not pages or not full_text.strip():
        raise ProfileExtractionError("The document has no text to profile.")

    limit = max_chars or get_settings().profile_max_chars
    warnings: list[str] = []
    model_text = full_text
    if len(model_text) > limit:
        cut = _truncate(model_text, limit)
        warnings.append(f"document_truncated:{len(model_text) - cut}")
        model_text = model_text[:cut]

    # PII is redacted before the provider sees the text (the same detectors as T-020).
    prompt_text = redact_text(model_text)
    chat_model = model or model_for(role)
    structured = chat_model.with_structured_output(LLMProfile, include_raw=True)
    started = perf_counter()

    try:
        result = await structured.ainvoke(profile_messages(prompt_text))
    except Exception as error:
        await _record(
            db,
            job_id=job_id,
            task_id=task_id,
            step="extract_profile",
            role=role,
            model_name=str(getattr(chat_model, "model_name", "unknown")),
            input_tokens=0,
            output_tokens=0,
            latency_ms=int((perf_counter() - started) * 1000),
            ok=False,
            error=type(error).__name__,
        )
        raise ProfileExtractionError("The profile extraction call failed.") from None

    if isinstance(result, dict):
        raw = result.get("raw")
        parsed = result.get("parsed")
        parsing_error = result.get("parsing_error")
    else:
        raw = None
        parsed = result
        parsing_error = None

    input_tokens, output_tokens = _tokens(raw if isinstance(raw, AIMessage) else None)
    await _record(
        db,
        job_id=job_id,
        task_id=task_id,
        step="extract_profile",
        role=role,
        model_name=str(getattr(chat_model, "model_name", "unknown")),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=int((perf_counter() - started) * 1000),
        ok=parsing_error is None and parsed is not None,
        error=None if parsing_error is None and parsed is not None else "StructuredOutputError",
    )

    if parsing_error is not None or parsed is None:
        raise ProfileExtractionError("The model did not return a valid profile.")

    try:
        llm_profile = LLMProfile.model_validate(parsed)
    except ValidationError:
        raise ProfileExtractionError("The model did not return a valid profile.") from None

    try:
        profile = CandidateProfile(
            skills=[
                Skill(
                    name=item.name,
                    evidence=_resolve_claim(item.name, item.evidence.quote, pages, full_text),
                )
                for item in llm_profile.skills
            ],
            roles=[
                ProfileRole(
                    title=item.title,
                    employer=item.employer,
                    evidence=_resolve_claim(item.title, item.evidence.quote, pages, full_text),
                )
                for item in llm_profile.roles
            ],
            years=YearsOfExperience(
                value=llm_profile.years.value,
                evidence=_resolve_years(llm_profile.years.evidence.quote, pages, full_text),
            ),
            education=[
                Education(
                    institution=item.institution,
                    degree=item.degree,
                    evidence=_resolve_claim(
                        item.institution, item.evidence.quote, pages, full_text
                    ),
                )
                for item in llm_profile.education
            ],
            certifications=[
                Certification(
                    name=item.name,
                    issuer=item.issuer,
                    evidence=_resolve_claim(item.name, item.evidence.quote, pages, full_text),
                )
                for item in llm_profile.certifications
            ],
            prompt_versions={"profile": PROFILE_PROMPT_VERSION},
            warnings=warnings,
        )
    except ProfileExtractionError:
        raise
    except Exception:
        raise ProfileExtractionError("The profile could not be validated.") from None

    return profile


def _resolve_claim(claim: str, quote: str, pages: list[_Page], full_text: str) -> Evidence:
    _require(claim, quote)
    return _resolve_evidence(quote, pages, full_text)


def _resolve_years(quote: str, pages: list[_Page], full_text: str) -> Evidence:
    if not any(char.isdigit() for char in quote):
        raise ProfileExtractionError("The years of experience have no numeric source.")
    return _resolve_evidence(quote, pages, full_text)
