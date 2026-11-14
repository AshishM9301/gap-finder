"""The run view: every task, report, verification, decision, artefact and model call for a job.

No raw document text. The rows hold pointers and counts; the artefacts hold the content.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Analysis,
    Decision,
    LLMCall,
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
