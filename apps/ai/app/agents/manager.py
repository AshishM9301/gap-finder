"""The manager: plans the work as briefs and verifies the worker's reports.

The plan is persisted as `tasks` rows — that list is the progress the browser shows (the TodoList
plan, in database form). `acceptance` is validated at the schema and again here; a decision always
carries a rationale.
"""

import uuid
from datetime import UTC, datetime
from time import perf_counter

from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.schemas import Brief, Decision, Plan, TaskReport, Verification
from app.chains.support import record_model_call, tokens_from_message
from app.db.models import Decision as DecisionRow
from app.db.models import Task, TaskVerification
from app.llm.pii import redact_text
from app.llm.registry import Role, model_for

MAX_ATTEMPTS = 2

MANAGER_PLAN_PROMPT = """You are the manager. Turn the objective into a short list of tasks.
Every task must be a complete brief: id, title, objective, inputs, output, acceptance,
allowed_tools, budget, role. acceptance must never be empty. Do not include user content in
titles or objectives beyond what is needed to name the work."""


async def plan_tasks(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    objective: str,
    model=None,
    role: Role = "manager",
) -> list[Task]:
    chat = model or model_for(role)
    structured = chat.with_structured_output(Plan, include_raw=True)
    started = perf_counter()

    try:
        result = await structured.ainvoke(
            [
                SystemMessage(content=MANAGER_PLAN_PROMPT),
                HumanMessage(content=redact_text(objective)),
            ]
        )
    except Exception as error:
        await record_model_call(
            db,
            job_id=job_id,
            task_id=None,
            step="manager_plan",
            role=role,
            model_name=str(getattr(chat, "model_name", "unknown")),
            input_tokens=0,
            output_tokens=0,
            started=started,
            ok=False,
            error=type(error).__name__,
        )
        raise

    raw = result.get("raw") if isinstance(result, dict) else None
    parsed = result.get("parsed") if isinstance(result, dict) else result
    input_tokens, output_tokens = tokens_from_message(raw)
    await record_model_call(
        db,
        job_id=job_id,
        task_id=None,
        step="manager_plan",
        role=role,
        model_name=str(getattr(chat, "model_name", "unknown")),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        started=started,
        ok=True,
        error=None,
    )

    plan = Plan.model_validate(parsed)
    tasks: list[Task] = []
    for index, brief in enumerate(plan.tasks, start=1):
        if not brief.acceptance:
            raise ValueError("Every brief needs at least one acceptance criterion.")
        task = Task(
            id=uuid.uuid4(),
            job_id=job_id,
            seq=index,
            title=brief.title,
            status="ready",
            role="worker",
            objective=brief.objective,
            brief=brief.model_dump(by_alias=True),
            acceptance=list(brief.acceptance),
            allowed_tools=list(brief.allowed_tools),
            max_tool_calls=brief.budget.max_tool_calls,
            max_model_calls=brief.budget.max_model_calls,
            attempt=1,
        )
        db.add(task)
        tasks.append(task)

    await db.commit()
    return tasks


def _deterministic_checks(task: Task, report: TaskReport) -> dict[str, bool]:
    return {
        "acceptance": bool(task.acceptance),
        "report_status": report.status == "done",
        "evidence": all(claim.evidence for claim in report.claims),
        "artifacts": all(len(artifact.sha256) >= 16 for artifact in report.artifacts),
    }


async def verify_task(
    db: AsyncSession,
    *,
    task: Task,
    report: TaskReport,
    critic_model=None,
    role: Role = "judge",
) -> TaskVerification:
    checks = _deterministic_checks(task, report)

    if task.status == "blocked":
        decision: Decision = "escalate"
        rationale = (
            f"The task was blocked: {report.diagnosis.root_cause}"
            if report.diagnosis
            else "The task was blocked."
        )
        confidence = 0.1
    elif not all(checks.values()):
        decision = "escalate" if task.attempt >= MAX_ATTEMPTS else "revise"
        failed = [name for name, ok in checks.items() if not ok]
        if report.diagnosis is not None:
            rationale = f"The worker reported a failure: {report.diagnosis.root_cause}"
        else:
            rationale = "The report failed the checks: " + ", ".join(failed) + "."
        confidence = 0.2
    else:
        decision = "accept"
        rationale = "All deterministic checks passed."
        confidence = 0.9
        if critic_model is not None:
            verdict = await _critic(db, critic_model, task, report, role)
            decision = verdict.decision
            rationale = verdict.rationale
            confidence = verdict.confidence
            checks.update(verdict.checks)

    verification = TaskVerification(
        id=uuid.uuid4(),
        task_id=task.id,
        decision=decision,
        checks=checks,
        rationale=rationale,
        confidence=confidence,
    )
    db.add(verification)
    db.add(
        DecisionRow(
            id=uuid.uuid4(),
            job_id=task.job_id,
            task_id=task.id,
            decision=decision,
            rationale=rationale,
        )
    )
    await db.commit()
    await db.refresh(verification)
    return verification


async def _critic(
    db: AsyncSession, model, task: Task, report: TaskReport, role: Role
) -> Verification:
    structured = model.with_structured_output(Verification, include_raw=True)
    started = perf_counter()
    result = await structured.ainvoke(
        [
            SystemMessage(
                content=(
                    "You are the verifier. The self-check is not trusted. Decide accept, revise, "
                    "reassign, retry, split, escalate or skip, with a specific rationale."
                )
            ),
            HumanMessage(
                content=(
                    f"Task: {task.title}. Acceptance: {'; '.join(task.acceptance)}. "
                    f"Report status: {report.status}. Claims: {len(report.claims)}."
                )
            ),
        ]
    )
    raw = result.get("raw") if isinstance(result, dict) else None
    parsed = result.get("parsed") if isinstance(result, dict) else result
    input_tokens, output_tokens = tokens_from_message(raw)
    await record_model_call(
        db,
        job_id=task.job_id,
        task_id=task.id,
        step="manager_verify",
        role=role,
        model_name=str(getattr(model, "model_name", "unknown")),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        started=started,
        ok=True,
        error=None,
    )
    return Verification.model_validate(parsed)


async def apply_decision(
    db: AsyncSession,
    *,
    task: Task,
    verification: TaskVerification,
) -> Task | None:
    """Apply the decision. Returns the next task for revise/retry/reassign."""
    now = datetime.now(UTC)
    next_task: Task | None = None

    if verification.decision in {"revise", "retry", "reassign"}:
        next_seq = (
            int(await db.scalar(select(func.max(Task.seq)).where(Task.job_id == task.job_id)) or 0)
            + 1
        )
        brief = Brief.model_validate(task.brief)
        next_task = Task(
            id=uuid.uuid4(),
            job_id=task.job_id,
            seq=next_seq,
            title=brief.title,
            status="ready",
            role="worker",
            objective=brief.objective,
            brief=task.brief,
            acceptance=list(task.acceptance),
            allowed_tools=list(task.allowed_tools),
            max_tool_calls=task.max_tool_calls,
            max_model_calls=task.max_model_calls,
            attempt=task.attempt + 1,
            parent_task_id=task.id,
        )
        db.add(next_task)
        task.status = "done"
        task.finished_at = now
    elif verification.decision in {"accept", "skip"}:
        task.status = "done"
        task.finished_at = now
    elif verification.decision == "escalate":
        task.status = "escalated"
        task.finished_at = now
    # `split` needs child briefs; the decision is recorded and a later task can write them.

    await db.commit()
    if next_task is not None:
        await db.refresh(next_task)
    return next_task
