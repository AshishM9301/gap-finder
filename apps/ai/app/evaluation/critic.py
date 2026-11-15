"""The critic: an advisory second opinion on a cheap model, structured, never a loop.

It only ever sees the report's *numbers and names* — never the document's text — and it may only
turn an `accept` into a `reject`. Without a configured judge it does not run at all.
"""

import json
import re
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.caller import ChatModel, call_model

CRITIC_SYSTEM_PROMPT = """You are a strict reviewer of a candidate-vs-job report.

You receive only the computed numbers and skill names — never the resume and never the job text.

Decide whether the report is internally believable:
- Does the prose (fit_summary, tips) agree with the band and the factors?
- Do the tips talk about the named gaps rather than unrelated things?
- Is the band justified by the coverage and the certificate gate?

Return JSON only: {"verdict": "accept" or "reject", "rationale": "one sentence"}.
Rejecting is for a real contradiction or a misleading claim, not for style.
"""


class CriticVerdict(BaseModel):
    verdict: Literal["accept", "reject"]
    rationale: str = Field(min_length=1)


def facts_for_critic(report: dict[str, Any]) -> str:
    """The prose and the numbers — no evidence text, no document."""
    facts = {
        "score": report.get("score"),
        "band": report.get("band"),
        "factors": report.get("factors"),
        "matched": [row.get("skill") for row in report.get("matched", [])],
        "missing": [
            {
                "skill": row.get("skill"),
                "required": row.get("required"),
                "importance": row.get("importance"),
            }
            for row in report.get("missing", [])
        ],
        "certs": [
            {
                "name": row.get("name"),
                "required": row.get("required"),
                "held": row.get("held"),
            }
            for row in report.get("certs_required", [])
        ],
        "tips": report.get("tips"),
        "fit_summary": report.get("fit_summary"),
    }
    return json.dumps(facts, sort_keys=True)


def _parse(content: Any) -> CriticVerdict:
    text = content if isinstance(content, str) else str(content)
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in the critic verdict")
    return CriticVerdict.model_validate(json.loads(text[start : end + 1]))


async def critique(
    db: AsyncSession,
    *,
    job_id: Any,
    report: dict[str, Any],
    model: ChatModel | None = None,
) -> CriticVerdict | None:
    """One advisory verdict. A failed or unparseable call returns `None`."""
    try:
        message = await call_model(
            db,
            job_id=job_id,
            role="judge",
            step="critic",
            messages=[
                SystemMessage(content=CRITIC_SYSTEM_PROMPT),
                HumanMessage(content=facts_for_critic(report)),
            ],
            client_factory=(lambda _role: model) if model is not None else None,
        )
        return _parse(message.content)
    except Exception:
        return None
