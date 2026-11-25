"""The run view: every task, report, verification, decision, artefact and model call for a job.

No raw document text. The rows hold pointers and counts; the artefacts hold the content.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import (
    Analysis,
    Decision,
    LLMCall,
    ScanDiagnostics,
    Task,
    TaskReport,
    TaskVerification,
)
from app.db.session import get_session
from app.queue.models import Job

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/jobs/{job_id}")
async def job_run(job_id: UUID, db: AsyncSession = Depends(get_session)) -> dict:
    job = await db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="The job does not exist.")

    tasks = list(await db.scalars(select(Task).where(Task.job_id == job_id).order_by(Task.seq)))
    task_ids = [task.id for task in tasks]

    reports = (
        list(await db.scalars(select(TaskReport).where(TaskReport.task_id.in_(task_ids))))
        if task_ids
        else []
    )
    verifications = (
        list(
            await db.scalars(select(TaskVerification).where(TaskVerification.task_id.in_(task_ids)))
        )
        if task_ids
        else []
    )
    decisions = list(await db.scalars(select(Decision).where(Decision.job_id == job_id)))
    calls = list(await db.scalars(select(LLMCall).where(LLMCall.job_id == job_id)))
    analysis = await db.scalar(select(Analysis).where(Analysis.job_id == job_id))

    return {
        "job": {
            "id": str(job.id),
            "status": job.status,
            "step": job.step,
            "progress_pct": job.progress_pct,
            "error": job.error,
            "created_at": job.created_at,
            "finished_at": job.finished_at,
        },
        "analysis": (
            {
                "id": str(analysis.id),
                "score": analysis.score,
                "band": analysis.band,
                "created_at": analysis.created_at,
            }
            if analysis is not None
            else None
        ),
        "tasks": [
            {
                "id": str(task.id),
                "seq": task.seq,
                "title": task.title,
                "status": task.status,
                "role": task.role,
                "attempt": task.attempt,
                "parent_task_id": str(task.parent_task_id) if task.parent_task_id else None,
                "acceptance_count": len(task.acceptance or []),
                "allowed_tools": list(task.allowed_tools or []),
                "max_tool_calls": task.max_tool_calls,
                "max_model_calls": task.max_model_calls,
            }
            for task in tasks
        ],
        "reports": [
            {
                "task_id": str(report.task_id),
                "status": report.status,
                "claim_count": len(report.claims or []),
                "artifact_count": len(report.artifacts or []),
                "self_check_count": len(report.self_check or []),
                "error_class": (report.error or {}).get("class"),
                "diagnosis_root_cause": (report.diagnosis or {}).get("root_cause"),
            }
            for report in reports
        ],
        "verifications": [
            {
                "task_id": str(verification.task_id),
                "decision": verification.decision,
                "checks": verification.checks,
                "rationale": verification.rationale,
                "confidence": verification.confidence,
            }
            for verification in verifications
        ],
        "decisions": [
            {
                "task_id": str(decision.task_id) if decision.task_id else None,
                "decision": decision.decision,
                "rationale": decision.rationale,
                "next_task": decision.next_task,
            }
            for decision in decisions
        ],
        "artifacts": [artifact for report in reports for artifact in (report.artifacts or [])],
        "llm_calls": [
            {
                "step": call.step,
                "role": call.role,
                "provider": call.provider,
                "model": call.model,
                "input_tokens": call.input_tokens,
                "output_tokens": call.output_tokens,
                "cost_usd": float(call.cost_usd),
                "latency_ms": call.latency_ms,
                "ok": call.ok,
            }
            for call in calls
        ],
    }


def _cost_known(total_cost: float) -> bool:
    """The cost table is `0` ("unknown") until the user prices the models."""
    settings = get_settings()
    configured = any(
        value > 0
        for value in (
            settings.ai_manager_input_cost_per_mtok,
            settings.ai_manager_output_cost_per_mtok,
            settings.ai_worker_input_cost_per_mtok,
            settings.ai_worker_output_cost_per_mtok,
        )
    )
    return configured or total_cost > 0


def _latency(mean: float | None, p50: float | None, p95: float | None) -> dict:
    return {
        "mean_ms": round(float(mean or 0), 1),
        "p50_ms": round(float(p50 or 0), 1),
        "p95_ms": round(float(p95 or 0), 1),
    }


def _percentile(fraction: float):
    return func.coalesce(func.percentile_cont(fraction).within_group(LLMCall.latency_ms), 0)


def _failures():
    return func.count().filter(~LLMCall.ok)


def _ratio(numerator: int, denominator: int) -> float | None:
    """A share, or `None` when nothing happened — never a fake 0 % or 100 %."""
    if denominator == 0:
        return None
    return round(numerator / denominator, 4)


@router.get("/usage")
async def usage(
    since: datetime | None = None,
    model: str | None = None,
    db: AsyncSession = Depends(get_session),
) -> dict:
    """Spend, tokens, failures and latency over a window — plus the scan's own quality.

    Two blocks, two sources. The ledger gives spend per model and per step. The `scan` block gives
    the deterministic scan's outcome as **counts and ratios only** (T-070): the catalogue hit rate
    on the requirement side, the ambiguity rate on the matched side, the unmatched-token rate on
    the profile side, and the requirement count. It has no text column, and it is not per model —
    the `model` filter applies to the ledger only.

    Numbers only: the ledger has no document text, and this view must not become a user-data view.
    """
    until = datetime.now(UTC)
    window_start = since or (until - timedelta(hours=24))

    base = [LLMCall.created_at >= window_start, LLMCall.created_at <= until]
    if model:
        base.append(LLMCall.model == model)

    def fields():
        return (
            func.count().label("calls"),
            func.coalesce(func.sum(LLMCall.input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(LLMCall.output_tokens), 0).label("output_tokens"),
            _failures().label("failures"),
            func.coalesce(func.avg(LLMCall.latency_ms), 0).label("mean_ms"),
            _percentile(0.5).label("p50_ms"),
            _percentile(0.95).label("p95_ms"),
            func.coalesce(func.sum(LLMCall.cost_usd), 0).label("cost_usd"),
        )

    by_model_rows = await db.execute(
        select(LLMCall.model, LLMCall.provider, LLMCall.role, *fields())
        .where(*base)
        .group_by(LLMCall.model, LLMCall.provider, LLMCall.role)
        .order_by(func.count().desc())
    )
    by_step_rows = await db.execute(
        select(LLMCall.step, *fields())
        .where(*base)
        .group_by(LLMCall.step)
        .order_by(func.count().desc())
    )
    job_rows = await db.execute(
        select(
            LLMCall.model,
            LLMCall.job_id,
            func.count().label("calls"),
            _failures().label("failures"),
            func.max(LLMCall.created_at).label("last_at"),
        )
        .where(*base)
        .group_by(LLMCall.model, LLMCall.job_id)
        .order_by(func.max(LLMCall.created_at).desc())
    )

    jobs_by_model: dict[str, list[dict]] = {}
    for model_name, job_id, calls, failures, last_at in job_rows:
        bucket = jobs_by_model.setdefault(model_name, [])
        if len(bucket) < 25:
            bucket.append(
                {
                    "job_id": str(job_id),
                    "calls": int(calls),
                    "failures": int(failures),
                    "last_at": last_at.isoformat() if last_at else None,
                }
            )

    by_model = [
        {
            "model": row.model,
            "provider": row.provider,
            "role": row.role,
            "calls": int(row.calls),
            "input_tokens": int(row.input_tokens),
            "output_tokens": int(row.output_tokens),
            "failures": int(row.failures),
            "latency": _latency(row.mean_ms, row.p50_ms, row.p95_ms),
            "cost_usd": float(row.cost_usd),
            "jobs": jobs_by_model.get(row.model, []),
        }
        for row in by_model_rows
    ]
    by_step = [
        {
            "step": row.step,
            "calls": int(row.calls),
            "input_tokens": int(row.input_tokens),
            "output_tokens": int(row.output_tokens),
            "failures": int(row.failures),
            "latency": _latency(row.mean_ms, row.p50_ms, row.p95_ms),
            "cost_usd": float(row.cost_usd),
        }
        for row in by_step_rows
    ]

    scan_row = (
        await db.execute(
            select(
                func.count().label("scans"),
                func.coalesce(func.sum(ScanDiagnostics.requirements), 0).label("requirements"),
                func.coalesce(func.sum(ScanDiagnostics.catalogue_hits), 0).label("catalogue_hits"),
                func.coalesce(func.sum(ScanDiagnostics.matched), 0).label("matched"),
                func.coalesce(func.sum(ScanDiagnostics.ambiguous), 0).label("ambiguous"),
                func.coalesce(func.sum(ScanDiagnostics.tokens), 0).label("tokens"),
                func.coalesce(func.sum(ScanDiagnostics.unmatched_tokens), 0).label(
                    "unmatched_tokens"
                ),
            ).where(
                ScanDiagnostics.created_at >= window_start,
                ScanDiagnostics.created_at <= until,
            )
        )
    ).one()
    scan_counts = {
        "scans": int(scan_row.scans),
        "requirements": int(scan_row.requirements),
        "catalogue_hits": int(scan_row.catalogue_hits),
        "matched": int(scan_row.matched),
        "ambiguous": int(scan_row.ambiguous),
        "tokens": int(scan_row.tokens),
        "unmatched_tokens": int(scan_row.unmatched_tokens),
    }

    total_cost = round(sum(entry["cost_usd"] for entry in by_model), 6)
    return {
        "since": window_start.isoformat(),
        "until": until.isoformat(),
        "model": model,
        "cost_known": _cost_known(total_cost),
        "totals": {
            "calls": sum(entry["calls"] for entry in by_model),
            "input_tokens": sum(entry["input_tokens"] for entry in by_model),
            "output_tokens": sum(entry["output_tokens"] for entry in by_model),
            "failures": sum(entry["failures"] for entry in by_model),
            "cost_usd": total_cost,
        },
        "by_model": by_model,
        "by_step": by_step,
        "scan": {
            **scan_counts,
            "catalogue_hit_rate": _ratio(
                scan_counts["catalogue_hits"], scan_counts["requirements"]
            ),
            "ambiguity_rate": _ratio(scan_counts["ambiguous"], scan_counts["matched"]),
            "unmatched_token_rate": _ratio(scan_counts["unmatched_tokens"], scan_counts["tokens"]),
        },
    }
