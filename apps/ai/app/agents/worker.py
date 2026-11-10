"""The worker: one brief, nothing else. No project context, no other task's artefacts."""

import uuid
from datetime import UTC, datetime
from time import perf_counter
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.schemas import Brief, Diagnosis, ErrorInfo, TaskReport
from app.agents.tools import ToolCallable, toolbox_for
from app.chains.support import record_model_call, tokens_from_message
from app.db.models import Task
from app.db.models import TaskReport as TaskReportRow
from app.llm.budget import CallBudget, ModelBudgetExceeded
from app.llm.pii import redact_text
from app.llm.registry import Role, model_for

WORKER_SYSTEM_PROMPT = """You are the worker. Execute exactly the brief below and report back.
You receive no project context; the brief is the whole contract.
- Every claim needs evidence (artifact + span).
- Fill self_check honestly; it is not trusted.
- Use only the allowed tools. A tool outside the list is refused by the tool layer.
- Do not add analysis the brief did not ask for.
"""


def worker_messages(brief: Brief) -> list[Any]:
    """The worker's entire input: the brief, redacted. Nothing else is passed."""
    brief_text = brief.model_dump_json(by_alias=True)
    return [
        SystemMessage(content=WORKER_SYSTEM_PROMPT),
        HumanMessage(content=redact_text(brief_text)),
    ]


def _failed_report(root_cause: str, error_class: str) -> TaskReport:
    return TaskReport(
        status="failed",
        summary="The task failed.",
        error=ErrorInfo(error_class=error_class, message="The task failed.", at_step="execute"),
        diagnosis=Diagnosis(
            root_cause=root_cause,
            evidence="The worker could not complete the brief.",
            suggested_fix="Inspect the brief and the worker's inputs.",
            suggested_next_action="revise",
        ),
    )


def report_from_row(row: TaskReportRow) -> TaskReport:
    return TaskReport(
        status=row.status,
        summary=row.summary,
        findings=row.findings or [],
        claims=row.claims or [],
        artifacts=row.artifacts or [],
        self_check=row.self_check or [],
        error=row.error,
        diagnosis=row.diagnosis,
    )


async def execute_task(
    db: AsyncSession,
    task: Task,
    *,
    model=None,
    registry: dict[str, ToolCallable] | None = None,
    role: Role = "worker",
) -> tuple[TaskReportRow, TaskReport]:
    brief = Brief.model_validate(task.brief)
    toolbox_for(brief, registry or {})  # built here; the tool layer enforces allowed_tools

    budget = CallBudget(
        max_model_calls=brief.budget.max_model_calls,
        max_tool_calls=brief.budget.max_tool_calls,
    )
    task.status = "in-progress"
    task.started_at = datetime.now(UTC)
    await db.commit()

    chat = model or model_for(role)
    started = perf_counter()

    try:
        budget.spend_model_call()
        structured = chat.with_structured_output(TaskReport, include_raw=True)
        result = await structured.ainvoke(worker_messages(brief))
        raw = result.get("raw") if isinstance(result, dict) else None
        parsed = result.get("parsed") if isinstance(result, dict) else result
        input_tokens, output_tokens = tokens_from_message(raw)
        await record_model_call(
            db,
            job_id=task.job_id,
            task_id=task.id,
            step=f"worker:{brief.id}",
            role=role,
            model_name=str(getattr(chat, "model_name", "unknown")),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            started=started,
            ok=True,
            error=None,
        )
        report = TaskReport.model_validate(parsed)
    except ModelBudgetExceeded:
        await record_model_call(
            db,
            job_id=task.job_id,
            task_id=task.id,
            step=f"worker:{brief.id}",
            role=role,
            model_name=str(getattr(chat, "model_name", "unknown")),
            input_tokens=0,
            output_tokens=0,
            started=started,
            ok=False,
            error="ModelBudgetExceeded",
        )
        report = _failed_report("The task hit its model-call budget.", "ModelBudgetExceeded")
        task.status = "blocked"
    except Exception as error:
        await record_model_call(
            db,
            job_id=task.job_id,
            task_id=task.id,
            step=f"worker:{brief.id}",
            role=role,
            model_name=str(getattr(chat, "model_name", "unknown")),
            input_tokens=0,
            output_tokens=0,
            started=started,
            ok=False,
            error=type(error).__name__,
        )
        report = _failed_report("The worker call failed.", type(error).__name__)

    row = TaskReportRow(
        id=uuid.uuid4(),
        task_id=task.id,
        status=report.status,
        summary=report.summary,
        findings=list(report.findings),
        claims=[claim.model_dump() for claim in report.claims],
        artifacts=[artifact.model_dump() for artifact in report.artifacts],
        self_check=[check.model_dump() for check in report.self_check],
        error=report.error.model_dump(by_alias=True) if report.error else None,
        diagnosis=report.diagnosis.model_dump() if report.diagnosis else None,
    )
    db.add(row)
    if task.status not in {"blocked"}:
        task.status = "review"
    await db.commit()
    await db.refresh(row)
    return row, report
