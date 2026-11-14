"""Persist the report: one `analyses` row per job, with the payload the API serves verbatim.

The diagnostic columns hold ids, counts, scores and skill names — never the document's text. The
evidence lines live only in `payload`, next to the report they belong to (T-033).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Analysis


def _summary(payload: dict[str, Any]) -> dict[str, Any]:
    """The columns: the skill lists without their evidence text."""
    return {
        "matched": [{"skill": entry["skill"], "required": True} for entry in payload["matched"]],
        "missing": [
            {
                "skill": entry["skill"],
                "required": entry["required"],
                "importance": entry["importance"],
            }
            for entry in payload["missing"]
        ],
        "excess": [{"skill": entry["skill"]} for entry in payload["excess"]],
        "certs_required": [
            {
                "name": entry["name"],
                "issuer": entry["issuer"],
                "required": entry["required"],
                "held": entry["held"],
            }
            for entry in payload["certs_required"]
        ],
    }


async def write_analysis(
    db: AsyncSession, *, job_id: uuid.UUID, payload: dict[str, Any]
) -> Analysis:
    """Replace the job's report. One row per job: a re-run rewrites it deliberately."""
    await db.execute(delete(Analysis).where(Analysis.job_id == job_id))

    summary = _summary(payload)
    row = Analysis(
        id=uuid.uuid4(),
        job_id=job_id,
        score=float(payload["score"]),
        band=str(payload["band"]),
        factors=dict(payload["factors"]),
        matched=summary["matched"],
        missing=summary["missing"],
        excess=summary["excess"],
        certs_required=summary["certs_required"],
        certs_missing=list(payload["certs_missing"]),
        learning_plan=list(payload["learning_plan"]),
        tips=list(payload["tips"]),
        fit_summary=str(payload["fit_summary"]),
        low_confidence=bool(payload["low_confidence"]),
        failed_checks=list(payload["failed_checks"]),
        payload=payload,
        created_at=datetime.now(UTC),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row
