"""Shared machinery for the evidence-first chains: pages, truncation, quote→span resolution, ledger.

Both `extract_profile` and `extract_requirements` use this so the citation rules cannot drift.
"""

import re
import uuid
from dataclasses import dataclass
from time import perf_counter

from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cost import estimate_cost
from app.llm.caller import provider_for, row_role
from app.llm.registry import Role
from app.observability.usage import record_llm_call
from app.schemas.profile import Evidence


class EvidenceError(RuntimeError):
    """A citation problem. The message is static and never contains the document's text."""


@dataclass(frozen=True)
class Page:
    text: str
    start: int
    end: int
    source: str
    number: int | None


def pages_from_documents(documents: list[Document]) -> tuple[list[Page], str]:
    pages: list[Page] = []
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
            Page(
                text=text,
                start=start,
                end=cursor,
                source=str(document.metadata.get("source") or "document"),
                number=int(document.metadata.get("page") or index + 1),
            )
        )

    return pages, "\n\n".join(page.text for page in pages)


def truncate_to(text: str, limit: int) -> int:
    window = text[:limit]
    cut = window.rfind("\n\n")
    if cut < limit // 2:
        cut = window.rfind(". ")
    if cut < limit // 2:
        cut = window.rfind(" ")
    return cut if cut > 0 else limit


def tokens_from_message(message: AIMessage | None) -> tuple[int, int]:
    if message is None:
        return 0, 0
    usage = getattr(message, "usage_metadata", None) or {}
    return int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)


def resolve_evidence(quote: str, pages: list[Page], full_text: str) -> Evidence:
    index = full_text.find(quote)
    if index == -1:
        index = full_text.lower().find(quote.lower())
    if index == -1:
        # The quote is document content: never echo it.
        raise EvidenceError("The model cited evidence that is not in the document.")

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


def require_in_quote(claim: str, quote: str) -> None:
    if claim.strip().lower() not in quote.lower():
        raise EvidenceError("The cited evidence does not support the claim.")


_ONES = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def number_forms(value: float) -> set[str]:
    """Every way a number can be written in a document: digits and words.

    A CV says "five years of experience" as often as "5 years", and a JD says "three plus
    years". The evidence must be allowed to spell the number out.
    """
    forms = {str(value)}
    if float(value).is_integer():
        whole = int(value)
        forms.add(str(whole))
        if 0 <= whole <= 99:
            if whole < 20:
                forms.add(_ONES[whole])
            else:
                tens, rest = divmod(whole, 10)
                word = _TENS[tens]
                forms.add(f"{word}-{_ONES[rest]}" if rest else word)
        if whole == 100:
            forms.add("hundred")
    return {form.lower() for form in forms if form}


def _has_number(quote: str) -> bool:
    """True when the quote contains a number, written as a digit or as a word."""
    lowered = quote.lower()
    if any(char.isdigit() for char in quote):
        return True
    words = set(re.findall(r"[a-z]+", lowered))
    known = set(_ONES) | {word for word in _TENS if word} | {"hundred", "thousand"}
    return bool(words & known)


def require_number(quote: str, value: float | None = None) -> None:
    """The quote must carry the number.

    Two levels:
    * with no `value`: the quote must contain **a** number — the evidence for a *total* years of
      experience, which is an inference (dates, a stated range) and has no single source line.
    * with a `value`: the quote must contain **that** number. A JD's minimum is a literal the JD
      states, so "3+ years of Python" cannot be the evidence for a claim of 10 years — the number
      has to be in the quote, or the claim is not supported by its own evidence.

    The number may be written as a digit ("5 years") **or as a word** ("five years") — a live
    extraction of a CV that says "five years of experience" must not be rejected for that.
    """
    if not _has_number(quote):
        raise EvidenceError("The numeric requirement has no numeric source.")
    if value is None:
        return
    lowered = quote.lower()
    if not any(form in lowered for form in number_forms(value)):
        raise EvidenceError("The cited evidence does not state the claimed number.")


async def record_model_call(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    step: str,
    role: Role,
    model_name: str,
    input_tokens: int,
    output_tokens: int,
    started: float,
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
        latency_ms=int((perf_counter() - started) * 1000),
        ok=ok,
        error=error,
    )
