import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.manager import apply_decision, plan_tasks, verify_task
from app.agents.schemas import (
    Artifact,
    Brief,
    BriefBudget,
    BriefInput,
    BriefOutput,
    Claim,
    Diagnosis,
    ErrorInfo,
    EvidenceRef,
    Plan,
    SelfCheck,
    TaskReport,
)
from app.agents.tools import ToolNotAllowed, toolbox_for
from app.agents.worker import execute_task, worker_messages
from app.db.models import (
    Decision,
    LLMCall,
    Task,
    TaskVerification,
)
from app.db.models import (
    TaskReport as TaskReportRow,
)
from app.db.session import async_session_factory
from app.main import app
from app.queue.jobs import create_job

MARKER = "USER-CONTENT-MARKER"


def _brief(*, acceptance: list[str] | None = None, max_model_calls: int = 3) -> Brief:
    return Brief(
        id="t1",
        title="Extract the profile",
        objective=f"Extract the profile. Contact: jane@example.com. {MARKER}",
        inputs=[BriefInput(artifact="parsed.json", sha256="a" * 64)],
        output=BriefOutput(path="profile.json", schema_path="profile.schema.json"),
        acceptance=acceptance or ["Every claim cites evidence."],
        allowed_tools=["read_artifact"],
        budget=BriefBudget(max_tool_calls=2, max_model_calls=max_model_calls),
    )


def _report(*, evidence: bool = True, status: str = "done") -> TaskReport:
    return TaskReport(
        status=status,
        summary=f"The worker's summary. {MARKER}",
        findings=["A finding."],
        claims=[
            Claim(
                text=f"Python is present. {MARKER}",
                evidence=[EvidenceRef(artifact="parsed.json", span="chars 0-10")]
                if evidence
                else [],
            )
        ],
        artifacts=[Artifact(kind="profile", path="profile.json", sha256="b" * 64)],
        self_check=[SelfCheck(criterion="evidence", passed=True)],
    )


class StubStructured:
    def __init__(self, model: "StubModel", schema: Any) -> None:
        self._model = model
        self._schema = schema

    async def ainvoke(self, messages):
        self._model.calls.append((self._schema, messages))
        value = self._model.by_schema[self._schema]
        if isinstance(value, Exception):
            raise value
        return {
            "raw": AIMessage(
                content="",
                usage_metadata={"input_tokens": 7, "output_tokens": 4, "total_tokens": 11},
            ),
            "parsed": value,
            "parsing_error": None,
        }


class StubModel:
    model_name = "stub-model"

    def __init__(self, by_schema: dict[Any, Any]) -> None:
        self.by_schema = by_schema
        self.calls: list[tuple[Any, Any]] = []

    def with_structured_output(self, schema, *, include_raw: bool = False):
        assert include_raw is True
        return StubStructured(self, schema)


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


@pytest.fixture
async def job_id() -> AsyncIterator[uuid.UUID]:
    async with async_session_factory() as session:
        job = await create_job(
            session,
            session_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            jd_text="We need Python.",
        )
    yield job.id

    async with async_session_factory() as session:
        await session.execute(delete(Decision).where(Decision.job_id == job.id))
        await session.execute(
            delete(TaskVerification).where(
                TaskVerification.task_id.in_(select(Task.id).where(Task.job_id == job.id))
            )
        )
        await session.execute(
            delete(TaskReportRow).where(
                TaskReportRow.task_id.in_(select(Task.id).where(Task.job_id == job.id))
            )
        )
        await session.execute(delete(Task).where(Task.job_id == job.id))
        await session.execute(delete(LLMCall).where(LLMCall.job_id == job.id))
        await session.commit()


async def _tasks(job_id: uuid.UUID) -> list[Task]:
    async with async_session_factory() as session:
        return list(
            await session.scalars(select(Task).where(Task.job_id == job_id).order_by(Task.seq))
        )


async def test_the_plan_is_persisted_as_the_step_list(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = StubModel({Plan: Plan(tasks=[_brief()])})

    tasks = await plan_tasks(db, job_id=job_id, objective="Do the work.", model=model)

    assert len(tasks) == 1
    rows = await _tasks(job_id)
    assert [row.seq for row in rows] == [1]
    assert rows[0].status == "ready"
    assert rows[0].acceptance == ["Every claim cites evidence."]
    assert rows[0].allowed_tools == ["read_artifact"]


def test_acceptance_cannot_be_empty() -> None:
    with pytest.raises(ValidationError):
        Plan.model_validate(
            {
                "tasks": [
                    {
                        "id": "t1",
                        "title": "x",
                        "objective": "x",
                        "output": {"path": "out.json", "schema": "s.json"},
                        "acceptance": [],
                        "allowed_tools": [],
                        "budget": {
                            "max_tool_calls": 1,
                            "max_model_calls": 1,
                            "timeout_seconds": 10,
                        },
                        "role": "worker",
                    }
                ]
            }
        )


async def test_the_worker_receives_only_the_brief(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    tasks = await plan_tasks(
        db, job_id=job_id, objective="Do the work.", model=StubModel({Plan: Plan(tasks=[_brief()])})
    )
    model = StubModel({TaskReport: _report()})

    await execute_task(db, tasks[0], model=model)

    _, messages = model.calls[0]
    text = json.dumps([str(message) for message in messages])
    assert "Extract the profile" in text
    assert "Every claim cites evidence." in text
    assert "OTHER-TASK-MARKER" not in text
    # PII redacted before the provider sees it.
    assert "jane@example.com" not in text
    assert "[REDACTED_EMAIL]" in text


async def test_the_worker_report_is_persisted(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    tasks = await plan_tasks(
        db, job_id=job_id, objective="Do the work.", model=StubModel({Plan: Plan(tasks=[_brief()])})
    )

    row, report = await execute_task(db, tasks[0], model=StubModel({TaskReport: _report()}))

    assert report.status == "done"
    assert row.status == "done"
    assert len(row.claims) == 1
    assert row.claims[0]["evidence"][0]["span"] == "chars 0-10"
    assert row.artifacts[0]["sha256"] == "b" * 64
    assert row.self_check
    refreshed = await db.get(Task, tasks[0].id)
    assert refreshed is not None
    assert refreshed.status == "review"


async def test_a_claim_without_evidence_fails_verification(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    tasks = await plan_tasks(
        db, job_id=job_id, objective="Do the work.", model=StubModel({Plan: Plan(tasks=[_brief()])})
    )
    _, report = await execute_task(
        db, tasks[0], model=StubModel({TaskReport: _report(evidence=False)})
    )

    verification = await verify_task(db, task=tasks[0], report=report)

    assert verification.decision == "revise"
    assert "evidence" in verification.rationale


async def test_the_decision_vocabulary_is_constrained(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    tasks = await plan_tasks(
        db, job_id=job_id, objective="Do the work.", model=StubModel({Plan: Plan(tasks=[_brief()])})
    )

    db.add(
        TaskVerification(
            id=uuid.uuid4(),
            task_id=tasks[0].id,
            decision="approve",  # not in the vocabulary
            checks={},
            rationale="x",
            confidence=0.5,
        )
    )
    with pytest.raises(IntegrityError):
        await db.commit()
    await db.rollback()


async def test_revise_creates_a_new_attempt(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    tasks = await plan_tasks(
        db, job_id=job_id, objective="Do the work.", model=StubModel({Plan: Plan(tasks=[_brief()])})
    )
    failed = _report(status="failed")
    failed.error = ErrorInfo(error_class="TimeoutError", message="failed", at_step="execute")
    failed.diagnosis = Diagnosis(
        root_cause="The model timed out.",
        evidence="No response.",
        suggested_fix="Retry.",
        suggested_next_action="revise",
    )
    _, report = await execute_task(db, tasks[0], model=StubModel({TaskReport: failed}))

    verification = await verify_task(db, task=tasks[0], report=report)
    next_task = await apply_decision(db, task=tasks[0], verification=verification)

    assert verification.decision == "revise"
    assert "timed out" in verification.rationale
    assert next_task is not None
    assert next_task.attempt == 2
    assert next_task.parent_task_id == tasks[0].id
    assert next_task.status == "ready"


async def test_allowed_tools_are_enforced_by_the_tool_layer() -> None:
    async def read_artifact(**_: object) -> str:
        return "ok"

    toolbox = toolbox_for(_brief(), {"read_artifact": read_artifact})

    assert await toolbox.call("read_artifact") == "ok"
    with pytest.raises(ToolNotAllowed):
        await toolbox.call("delete_everything")


async def test_the_budget_blocks_the_task(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    tasks = await plan_tasks(
        db,
        job_id=job_id,
        objective="Do the work.",
        model=StubModel({Plan: Plan(tasks=[_brief(max_model_calls=0)])}),
    )

    row, report = await execute_task(db, tasks[0], model=StubModel({TaskReport: _report()}))

    refreshed = await db.get(Task, tasks[0].id)
    assert refreshed is not None
    assert refreshed.status == "blocked"
    assert report.status == "failed"
    assert report.diagnosis is not None
    assert "budget" in report.diagnosis.root_cause

    verification = await verify_task(db, task=refreshed, report=report)
    assert verification.decision == "escalate"
    assert "budget" in verification.rationale


async def test_worker_messages_are_built_from_the_brief_only() -> None:
    messages = worker_messages(_brief())

    text = json.dumps([str(message) for message in messages])
    assert "Extract the profile" in text
    assert "profile.json" in text
    assert "jane@example.com" not in text


async def test_the_manager_redacts_the_objective_before_planning(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = StubModel({Plan: Plan(tasks=[_brief()])})

    await plan_tasks(
        db,
        job_id=job_id,
        objective="Plan for jane@example.com and the resume.",
        model=model,
    )

    _, messages = model.calls[0]
    text = json.dumps([str(message) for message in messages])
    assert "jane@example.com" not in text
    assert "[REDACTED_EMAIL]" in text


async def test_run_protocol_end_to_end(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    from app.agents.protocol import run_protocol

    tasks = await run_protocol(
        db,
        job_id=job_id,
        objective="Do the work.",
        manager_model=StubModel({Plan: Plan(tasks=[_brief()])}),
        worker_model=StubModel({TaskReport: _report()}),
    )

    refreshed = await db.get(Task, tasks[0].id)
    assert refreshed is not None
    assert refreshed.status == "done"


async def test_the_admin_run_view_has_no_user_content(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    tasks = await plan_tasks(
        db, job_id=job_id, objective="Do the work.", model=StubModel({Plan: Plan(tasks=[_brief()])})
    )
    _, report = await execute_task(db, tasks[0], model=StubModel({TaskReport: _report()}))
    await verify_task(db, task=tasks[0], report=report)

    import httpx

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/admin/jobs/{job_id}")

    assert response.status_code == 200
    body = response.json()
    assert len(body["tasks"]) == 1
    assert body["tasks"][0]["acceptance_count"] == 1
    assert body["reports"][0]["claim_count"] == 1
    assert body["verifications"][0]["decision"] == "accept"
    assert body["decisions"]
    assert MARKER not in response.text
    assert "jane@example.com" not in response.text
