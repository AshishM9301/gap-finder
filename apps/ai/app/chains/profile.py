"""extract_profile: parsed documents → a validated `CandidateProfile` with cited spans.

The chain is a fixed sequence: assemble the text, truncate to a bounded window (recorded), redact,
one structured model call, then resolve every quote to a real character span in the document. Any
quote that is not in the document, or does not contain its claim, is a hard error. The document's
text never enters an exception or a log line.
"""

import uuid
from time import perf_counter
from typing import Any, Protocol

from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.support import (
    EvidenceError,
    Page,
    pages_from_documents,
    record_model_call,
    require_in_quote,
    require_number,
    resolve_evidence,
    tokens_from_message,
    truncate_to,
)
from app.core.config import get_settings
from app.llm.pii import redact_text
from app.llm.registry import Role, model_for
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


def _resolve_claim(claim: str, quote: str, pages: list[Page], full_text: str) -> Evidence:
    require_in_quote(claim, quote)
    return resolve_evidence(quote, pages, full_text)


def _resolve_years(quote: str, pages: list[Page], full_text: str) -> Evidence:
    require_number(quote)
    return resolve_evidence(quote, pages, full_text)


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
    model_text = full_text
    if len(model_text) > limit:
        cut = truncate_to(model_text, limit)
        warnings.append(f"document_truncated:{len(model_text) - cut}")
        model_text = model_text[:cut]

    prompt_text = redact_text(model_text)
    chat_model = model or model_for(role)
    structured = chat_model.with_structured_output(LLMProfile, include_raw=True)
    started = perf_counter()

    try:
        result = await structured.ainvoke(profile_messages(prompt_text))
    except Exception as error:
        await record_model_call(
            db,
            job_id=job_id,
            task_id=task_id,
            step="extract_profile",
            role=role,
            model_name=str(getattr(chat_model, "model_name", "unknown")),
            input_tokens=0,
            output_tokens=0,
            started=started,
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

    input_tokens, output_tokens = tokens_from_message(raw if isinstance(raw, AIMessage) else None)
    call_ok = parsing_error is None and parsed is not None
    await record_model_call(
        db,
        job_id=job_id,
        task_id=task_id,
        step="extract_profile",
        role=role,
        model_name=str(getattr(chat_model, "model_name", "unknown")),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        started=started,
        ok=call_ok,
        error=None if call_ok else "StructuredOutputError",
    )

    if not call_ok:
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
    except EvidenceError as error:
        raise ProfileExtractionError(str(error)) from None
    except ProfileExtractionError:
        raise
    except Exception:
        raise ProfileExtractionError("The profile could not be validated.") from None

    return profile
