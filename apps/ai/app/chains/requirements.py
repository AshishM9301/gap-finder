"""extract_requirements: a parsed job description → validated requirements with cited spans.

Sibling of `extract_profile`: same schema discipline, same quote→span resolution, same ledger.
`required` comes from the JD's own wording; the chain preserves the flag and never guesses.
"""

import uuid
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
    ensure_model_budget,
    pages_from_documents,
    record_model_call,
    repair_messages,
    require_in_quote,
    require_number,
    resolve_evidence,
    tokens_from_message,
    truncate_to,
)
from app.core.config import get_settings
from app.llm.pii import redact_text
from app.llm.registry import Role, model_for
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


def _resolve_claim(claim: str, quote: str, pages: list[Page], full_text: str):
    require_in_quote(claim, quote)
    return resolve_evidence(quote, pages, full_text)


async def extract_requirements(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    documents: list[Document],
    task_id: uuid.UUID | None = None,
    role: Role = "worker",
    model: StructuredModel | None = None,
    max_chars: int | None = None,
) -> Requirements:
    pages, full_text = pages_from_documents(documents)
    if not pages or not full_text.strip():
        raise RequirementsExtractionError("The job description has no text.")

    limit = max_chars or get_settings().requirements_max_chars
    warnings: list[str] = []
    model_text = full_text
    if len(model_text) > limit:
        cut = truncate_to(model_text, limit)
        warnings.append(f"document_truncated:{len(model_text) - cut}")
        model_text = model_text[:cut]

    prompt_text = redact_text(model_text)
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
) -> Requirements:
    """One model turn, validated by the same rules every time. A bad turn is `RetryableFailure`."""
    model_name = str(getattr(chat_model, "model_name", "unknown"))
    structured = chat_model.with_structured_output(LLMRequirements, include_raw=True)
    sent = messages if failure is None else repair_messages(messages, failure)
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
        raise RetryableFailure("The requirements extraction call failed.") from None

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
        raise RetryableFailure("The model did not return valid requirements.")

    try:
        llm_requirements = LLMRequirements.model_validate(parsed)
    except ValidationError:
        await record(
            ok=False,
            error="ValidationError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure("The model did not return valid requirements.") from None

    try:
        requirements = Requirements(
            skills=[
                SkillRequirement(
                    name=item.name,
                    required=item.required,
                    min_years=item.min_years,
                    evidence=_resolved_skill(item, pages, full_text),
                )
                for item in llm_requirements.skills
            ],
            min_years=(
                MinimumYears(
                    value=llm_requirements.min_years.value,
                    evidence=_resolved_years(
                        llm_requirements.min_years.evidence.quote,
                        llm_requirements.min_years.value,
                        pages,
                        full_text,
                    ),
                )
                if llm_requirements.min_years is not None
                else None
            ),
            certifications=[
                CertificationRequirement(
                    name=item.name,
                    required=item.required,
                    evidence=_resolve_claim(item.name, item.evidence.quote, pages, full_text),
                )
                for item in llm_requirements.certifications
            ],
            prompt_versions={"requirements": REQUIREMENTS_PROMPT_VERSION},
            warnings=warnings,
        )
    except EvidenceError as error:
        await record(
            ok=False,
            error="EvidenceError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure(str(error)) from None
    except Exception:
        await record(
            ok=False,
            error="ValidationError",
            in_tokens=input_tokens,
            out_tokens=output_tokens,
        )
        raise RetryableFailure("The requirements could not be validated.") from None

    await record(ok=True, error=None, in_tokens=input_tokens, out_tokens=output_tokens)
    return requirements


def _resolved_skill(item, pages: list[Page], full_text: str):
    if item.min_years is not None:
        require_number(item.evidence.quote, item.min_years)
    return _resolve_claim(item.name, item.evidence.quote, pages, full_text)


def _resolved_years(quote: str, value: float, pages: list[Page], full_text: str):
    require_number(quote, value)
    return resolve_evidence(quote, pages, full_text)
