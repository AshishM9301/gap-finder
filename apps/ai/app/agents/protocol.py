"""End-to-end orchestration of the manager/worker protocol for one job."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.manager import MAX_ATTEMPTS, apply_decision, plan_tasks, verify_task
from app.agents.schemas import TaskReport
from app.agents.tools import ToolCallable
from app.agents.worker import execute_task, report_from_row
from app.db.models import Task


async def run_protocol(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    objective: str,
    manager_model=None,
    worker_model=None,
    critic_model=None,
    registry: dict[str, ToolCallable] | None = None,
) -> list[Task]:
    """Plan → execute each task → verify → apply the decision, with one revise attempt."""
    tasks = await plan_tasks(db, job_id=job_id, objective=objective, model=manager_model)

    for task in tasks:
        current = task
        for _ in range(MAX_ATTEMPTS + 1):
            if current.status != "ready":
                break
            _, raw_report = await execute_task(db, current, model=worker_model, registry=registry)
            report = TaskReport.model_validate(raw_report)
            verification = await verify_task(
                db, task=current, report=report, critic_model=critic_model
            )
            next_task = await apply_decision(db, task=current, verification=verification)
            if next_task is None:
                break
            current = next_task

    return tasks


__all__ = ["run_protocol", "report_from_row"]
