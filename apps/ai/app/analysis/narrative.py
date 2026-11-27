"""The report's prose: `fit_summary` and `tips`, written about the computed facts.

The report ships with a **deterministic, band-aware read** (`fallback_narrative`, T-071): the model
never gates it. The nicer prose is a late polish on `manager_fast` (`polish_narrative`), run by the
worker after the report has been served. `write_narrative` keeps the model-or-fallback shape for
callers that want it.

The model never sees the document and never computes a number: it is handed the score, the band, the
factors and the gap names, and it writes about them (`AD-006`).
"""

import json
import logging
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.caller import ChatModel, call_model
from app.llm.registry import Role

logger = logging.getLogger(__name__)

NARRATIVE_SYSTEM_PROMPT = """You write a short, plain-language read of a candidate's fit.

You are given computed facts only: the score, the band, the factors, the missing skills and the
certifications. You did not see the resume and you must not invent anything about it.

Rules:
- Never contradict the numbers. If the band is "weak", do not call it a strong match.
- Be specific about the gaps by name, and keep each tip aimed at one gap.
- When a fact says an input was "not read", name that as a limitation of the analysis. Never turn
  the score's conservative default for a missing input into a claim about the candidate: do not say
  they are under-level, and do not invent a reason (such as light experience) for a factor that was
  degraded because something could not be read.
- Do not promise an outcome, a probability or a salary.
- Return JSON only: {"fit_summary": "2-4 sentences", "tips": ["one actionable tip", "..."]}
"""


class Narrative(BaseModel):
    fit_summary: str = Field(min_length=1)
    tips: list[str] = Field(default_factory=list)


def facts_for_prompt(
    *,
    score: float,
    band: str,
    factors: dict[str, Any],
    gaps: list[str],
    unmapped: list[str],
    certifications: list[dict[str, Any]],
) -> str:
    lines = [
        f"score: {score}",
        f"band: {band}",
        f"required_coverage: {factors['required_coverage']:.3f}",
        f"nice_to_have: {factors['nice_to_have']:.3f}",
        f"experience_fit: {factors['experience_fit']:.3f}",
        f"cert_gate: {factors['cert_gate']:.3f}",
        f"experience_delta: {factors['experience_delta']}",
        f"seniority_delta: {factors['seniority_delta']}",
        "missing required skills: " + (", ".join(gaps) if gaps else "none"),
        "unmapped requirements (a question, not a gap): "
        + (", ".join(unmapped) if unmapped else "none"),
    ]
    if factors.get("seniority_unread"):
        # The +1 in `seniority_delta` is a conservative default, not a reading of the candidate.
        # The model must know that or it will invent a reason for the lower experience fit (T-080).
        lines.append(
            "seniority input: not read — the candidate's level was not in the document; "
            "do not call them under-level or invent a reason for experience_fit"
        )
    if certifications:
        held = [cert["name"] for cert in certifications if cert["held"]]
        missing = [cert["name"] for cert in certifications if not cert["held"]]
        lines.append("certifications held: " + (", ".join(held) if held else "none"))
        lines.append("certifications missing: " + (", ".join(missing) if missing else "none"))
    return "\n".join(lines)


def fallback_narrative(
    *, band: str, gaps: list[str], certifications: list[dict[str, Any]]
) -> Narrative:
    """The prose that ships with the report: deterministic, band-aware, no model call."""
    if band == "strong":
        summary = (
            "Strong fit: the required skills are covered and the experience lines up with what the "
            "job asks. The gaps below are worth closing, but they are not blocking."
        )
    elif band == "moderate":
        summary = (
            "Moderate fit: the core of the role is covered, but one or more required skills are "
            "missing. Closing the most important gaps would move this into strong territory."
        )
    else:
        summary = (
            "Weak fit on the evidence: a large part of what the job requires is not in the "
            "document, so the gaps below are the place to start."
        )

    tips: list[str] = []
    for skill in gaps[:3]:
        tips.append(f"Close the {skill} gap with a short course and a small project you can show.")
    missing_certs = [cert["name"] for cert in certifications if not cert["held"]]
    if missing_certs:
        tips.append(f"Start with the {missing_certs[0]} certification if the role requires it.")
    return Narrative(fit_summary=summary, tips=tips[:4])


def _parse(content: Any) -> Narrative:
    text = content if isinstance(content, str) else str(content)
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in the narrative")
    payload = json.loads(text[start : end + 1])
    return Narrative.model_validate(payload)


async def _ask(
    db: AsyncSession,
    *,
    job_id: Any,
    facts: str,
    model: ChatModel | None,
    role: Role,
) -> Narrative:
    message = await call_model(
        db,
        job_id=job_id,
        role=role,
        step="narrative",
        messages=[SystemMessage(content=NARRATIVE_SYSTEM_PROMPT), HumanMessage(content=facts)],
        client_factory=(lambda _role: model) if model is not None else None,
    )
    return _parse(message.content)


async def polish_narrative(
    db: AsyncSession,
    *,
    job_id: Any,
    score: float,
    band: str,
    factors: dict[str, Any],
    gaps: list[str],
    unmapped: list[str],
    certifications: list[dict[str, Any]],
    model: ChatModel | None = None,
    role: Role = "manager_fast",
) -> Narrative | None:
    """The late pass: the model's prose, or `None` when it could not answer.

    No fallback is returned here. The report already shipped the deterministic read, so a failed
    polish must leave it alone rather than write a second deterministic one.
    """
    facts = facts_for_prompt(
        score=score,
        band=band,
        factors=factors,
        gaps=gaps,
        unmapped=unmapped,
        certifications=certifications,
    )
    try:
        return await _ask(db, job_id=job_id, facts=facts, model=model, role=role)
    except Exception as error:
        # The class only - never the message (it can carry the document's text) and never the
        # facts the model was shown. The ledger row holds the class too; this line is the
        # operator-visible trace when the endpoint is absent (T-082 R1). A local model that is
        # down is a smaller report, not a failed one.
        logger.warning(
            "late_polish_failed job=%s error_class=%s",
            job_id,
            type(error).__name__,
            extra={"job_id": str(job_id), "error_class": type(error).__name__},
        )
        return None


async def write_narrative(
    db: AsyncSession,
    *,
    job_id: Any,
    score: float,
    band: str,
    factors: dict[str, Any],
    gaps: list[str],
    unmapped: list[str],
    certifications: list[dict[str, Any]],
    model: ChatModel | None = None,
    role: Role = "manager_fast",
) -> Narrative:
    """The model's prose, falling back to the deterministic read if it cannot answer."""
    narrative = await polish_narrative(
        db,
        job_id=job_id,
        score=score,
        band=band,
        factors=factors,
        gaps=gaps,
        unmapped=unmapped,
        certifications=certifications,
        model=model,
        role=role,
    )
    if narrative is not None:
        return narrative
    return fallback_narrative(band=band, gaps=gaps, certifications=certifications)
