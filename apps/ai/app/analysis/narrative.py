"""The report's prose: `fit_summary` and `tips`, written by the manager about the computed facts.

The model never sees the document and never computes a number: it is handed the score, the band, the
factors and the gap names, and it writes about them. A failed or unusable call falls back to a
deterministic, band-aware sentence — the report must not die because the prose did.
"""

import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.caller import ChatModel, call_model

NARRATIVE_SYSTEM_PROMPT = """You write a short, plain-language read of a candidate's fit.

You are given computed facts only: the score, the band, the factors, the missing skills and the
certifications. You did not see the resume and you must not invent anything about it.

Rules:
- Never contradict the numbers. If the band is "weak", do not call it a strong match.
- Be specific about the gaps by name, and keep each tip aimed at one gap.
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
    if certifications:
        held = [cert["name"] for cert in certifications if cert["held"]]
        missing = [cert["name"] for cert in certifications if not cert["held"]]
        lines.append("certifications held: " + (", ".join(held) if held else "none"))
        lines.append("certifications missing: " + (", ".join(missing) if missing else "none"))
    return "\n".join(lines)


def _fallback(*, band: str, gaps: list[str], certifications: list[dict[str, Any]]) -> Narrative:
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
) -> Narrative:
    """Ask the manager for the prose; fall back to a deterministic read if it cannot answer."""
    facts = facts_for_prompt(
        score=score,
        band=band,
        factors=factors,
        gaps=gaps,
        unmapped=unmapped,
        certifications=certifications,
    )

    try:
        message = await call_model(
            db,
            job_id=job_id,
            role="manager",
            step="narrative",
            messages=[SystemMessage(content=NARRATIVE_SYSTEM_PROMPT), HumanMessage(content=facts)],
            client_factory=(lambda _role: model) if model is not None else None,
        )
        return _parse(message.content)
    except Exception:
        return _fallback(band=band, gaps=gaps, certifications=certifications)
