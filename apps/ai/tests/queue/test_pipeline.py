import hashlib
import json
import logging
import uuid
from collections.abc import AsyncIterator
from functools import partial
from pathlib import Path

import pytest
from sqlalchemy import delete, select

from app.chains.profile import ProfileExtractionError
from app.core.config import get_settings
from app.core.logging import JsonFormatter
from app.db.models import Decision, ScanDiagnostics, Task, TaskReport, TaskVerification
from app.db.session import async_session_factory
from app.queue.jobs import create_job
from app.queue.models import Job, JobEvent
from app.queue.processor import process_job
from app.schemas.profile import (
    CandidateProfile,
    Evidence,
    Skill,
    YearsOfExperience,
)
from app.schemas.requirements import Requirements, SkillRequirement
from app.services.pipeline import run_analysis_pipeline

MARKER = "DOCUMENT-CONTENT-MARKER"


def _evidence() -> Evidence:
    return Evidence(
        artifact="cv.txt",
        span="chars 0-6",
        char_start=0,
        char_end=6,
        page=1,
    )


async def _fake_profile(db, *, job_id, documents, **kwargs):
    return CandidateProfile(
        skills=[Skill(name="Python", evidence=_evidence())],
        roles=[],
        years=YearsOfExperience(value=1, evidence=_evidence()),
        education=[],
        certifications=[],
        prompt_versions={"profile": "p1"},
    )


async def _fake_requirements(db, *, job_id, documents, **kwargs):
    return Requirements(
        skills=[SkillRequirement(name="Python", required=True, evidence=_evidence())],
        min_years=None,
        certifications=[],
        prompt_versions={"requirements": "p1"},
    )


@pytest.fixture
async def pipeline_job(tmp_path: Path) -> AsyncIterator[Job]:
    """A job with a real upload file on disk (the worker resolves it by ids)."""
    async with async_session_factory() as session:
        job = await create_job(
            session,
            session_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            jd_text="We need Python. " + MARKER,
        )

    folder = tmp_path / "uploads" / str(job.session_id)
    folder.mkdir(parents=True)
    (folder / f"{job.document_id}.txt").write_text(f"Python engineer. {MARKER}", encoding="utf-8")
    yield job

    async with async_session_factory() as session:
        await session.execute(delete(Decision).where(Decision.job_id == job.id))
        await session.execute(
            delete(TaskVerification).where(
                TaskVerification.task_id.in_(select(Task.id).where(Task.job_id == job.id))
            )
        )
        await session.execute(
            delete(TaskReport).where(
                TaskReport.task_id.in_(select(Task.id).where(Task.job_id == job.id))
            )
        )
        await session.execute(delete(Task).where(Task.job_id == job.id))
        await session.execute(delete(ScanDiagnostics).where(ScanDiagnostics.job_id == job.id))
        await session.execute(delete(JobEvent).where(JobEvent.job_id == job.id))
        await session.execute(delete(Job).where(Job.id == job.id))
        await session.commit()


async def _events(job_id) -> list[JobEvent]:
    async with async_session_factory() as session:
        rows = await session.scalars(
            select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.seq)
        )
        return list(rows)


def _read(path: Path) -> tuple[bytes, str]:
    body = path.read_bytes()
    return body, hashlib.sha256(body).hexdigest()


class _FakeNarrativeModel:
    model_name = "fake-narrative"

    async def ainvoke(self, _messages):
        from langchain_core.messages import AIMessage

        content = '{"fit_summary": "A computed read.", "tips": ["Close the gaps."]}'
        return AIMessage(
            content=content,
            usage_metadata={"input_tokens": 5, "output_tokens": 5, "total_tokens": 10},
        )


async def test_the_pipeline_runs_the_real_steps(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.pipeline.extract_profile", _fake_profile)
    monkeypatch.setattr("app.services.pipeline.extract_requirements", _fake_requirements)

    await process_job(
        pipeline_job.id,
        handler=partial(
            run_analysis_pipeline,
            data_dir=tmp_path,
            narrative_model=_FakeNarrativeModel(),
        ),
    )

    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
    assert job is not None
    assert job.status == "done"
    assert job.progress_pct == 100
    assert job.finished_at is not None
    assert job.prompt_versions == {"profile": "p1", "requirements": "p1"}
    assert job.model_worker
    assert job.model_manager

    events = await _events(pipeline_job.id)
    steps = [event.step for event in events]
    for step in (
        "parsed-text",
        "extract_profile",
        "extract_requirements",
        "match",
        "score",
        "report",
        "done",
    ):
        assert step in steps
    assert steps.index("parsed-text") < steps.index("extract_profile")
    assert steps.index("extract_profile") < steps.index("extract_requirements")
    assert steps.index("extract_requirements") < steps.index("match")
    assert steps.index("match") < steps.index("score")
    assert [event.seq for event in events] == list(range(1, len(events) + 1))
    assert not any(MARKER in json.dumps(event.payload) for event in events if event.payload)

    artifacts = tmp_path / "artifacts" / str(pipeline_job.id)
    parsed = artifacts / "parsed-text.attempt1.json"
    profile = artifacts / "extracted-profile.attempt1.json"
    requirements = artifacts / "extracted-requirements.attempt1.json"
    match = artifacts / "match-table.attempt1.json"
    for path in (parsed, profile, requirements, match):
        assert path.exists()

    async with async_session_factory() as session:
        task = await session.scalar(select(Task).where(Task.job_id == pipeline_job.id))
        report = await session.scalar(select(TaskReport).where(TaskReport.task_id == task.id))
        verification = await session.scalar(
            select(TaskVerification).where(TaskVerification.task_id == task.id)
        )
        decision = await session.scalar(select(Decision).where(Decision.job_id == pipeline_job.id))

    assert task is not None and task.status == "done"
    assert report is not None

    # T-070: the scan's diagnostics are written by the pipeline itself, from the complete table —
    # one row, six counts, no text. This is the production caller the manager's rework asked for.
    async with async_session_factory() as session:
        diagnostics = list(
            await session.scalars(
                select(ScanDiagnostics).where(ScanDiagnostics.job_id == pipeline_job.id)
            )
        )
    assert len(diagnostics) == 1
    stored_counts = diagnostics[0]
    assert (
        stored_counts.requirements,
        stored_counts.catalogue_hits,
        stored_counts.matched,
        stored_counts.ambiguous,
        stored_counts.tokens,
        stored_counts.unmatched_tokens,
    ) == (1, 1, 1, 0, 1, 0)

    assert len(report.artifacts) == 4
    stored = {artifact["kind"]: artifact["sha256"] for artifact in report.artifacts}
    for path in (parsed, profile, requirements, match):
        _, digest = _read(path)
        assert digest in stored.values()
    assert verification is not None and verification.decision == "accept"
    assert decision is not None and decision.decision == "accept"


async def test_a_chain_failure_is_a_safe_failed_job(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _boom(db, *, job_id, documents, **kwargs):
        raise ProfileExtractionError("The model cited evidence that is not in the document.")

    monkeypatch.setattr("app.services.pipeline.extract_profile", _boom)

    await process_job(
        pipeline_job.id,
        handler=partial(run_analysis_pipeline, data_dir=tmp_path),
    )

    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
        diagnostics = list(
            await session.scalars(
                select(ScanDiagnostics).where(ScanDiagnostics.job_id == pipeline_job.id)
            )
        )
    assert job is not None
    assert job.status == "failed"
    assert job.error == "The model cited evidence that is not in the document."
    # The failure is before the match table exists: there is no scan to describe, so no row.
    assert diagnostics == []

    events = await _events(pipeline_job.id)
    assert events[-1].status == "failed"
    assert events[-1].payload["error_class"] == "ProfileExtractionError"
    assert events[-1].payload["reason"] == job.error
    serialized = json.dumps(
        [{"message": event.message, "payload": event.payload} for event in events]
    )
    assert MARKER not in serialized


async def test_a_failed_job_leaves_a_log_line_with_the_class_and_the_step(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failed job leaves exactly one trace, and it is deleted with the session.

    The purge takes the row, the events, the artefacts and the ledger rows - so without this line
    a failure is undiagnosable once the user leaves. It carries the error CLASS and the step it
    died in, never the message: a message can carry the document's text.
    """

    async def _boom(db, *, job_id, documents, **kwargs):
        raise ProfileExtractionError("The model cited evidence that is not in the document.")

    monkeypatch.setattr("app.services.pipeline.extract_profile", _boom)

    with caplog.at_level(logging.WARNING, logger="app.queue.processor"):
        await process_job(
            pipeline_job.id,
            handler=partial(run_analysis_pipeline, data_dir=tmp_path),
        )

    records = [
        record
        for record in caplog.records
        if record.name == "app.queue.processor"
        and record.getMessage().startswith("analysis_failed")
    ]
    assert records, "the failure was not logged"
    record = records[0]

    # THE RENDERED LINE — the project's formatter, the way the worker process prints it. A test that
    # asserts the record's attributes cannot catch a formatter that drops them (T-051's trap).
    payload = json.loads(JsonFormatter().format(record))
    assert payload["message"] == (
        f"analysis_failed job={pipeline_job.id} step=extract_profile "
        "error_class=ProfileExtractionError"
    )
    assert payload["step"] == "extract_profile"
    assert payload["error_class"] == "ProfileExtractionError"
    assert payload["job_id"] == str(pipeline_job.id)
    assert "not in the document" not in payload["message"]
    assert MARKER not in json.dumps(payload)

    # ...and a plain formatter (`%(message)s`) still carries the facts, because they are in the
    # message: arq's default formatter cannot hide them either.
    plain = logging.Formatter("%(message)s").format(record)
    assert "analysis_failed job=" in plain
    assert "step=extract_profile" in plain
    assert "error_class=ProfileExtractionError" in plain
    assert "not in the document" not in plain


async def test_a_missing_upload_fails_safely(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
) -> None:
    (tmp_path / "uploads" / str(pipeline_job.session_id)).rename(tmp_path / "elsewhere")

    await process_job(
        pipeline_job.id,
        handler=partial(run_analysis_pipeline, data_dir=tmp_path),
    )

    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
    assert job is not None
    assert job.status == "failed"
    assert job.error == "The uploaded document could not be found."


def test_the_placeholder_message_is_gone() -> None:
    app_root = Path(__file__).resolve().parents[2] / "app"
    hits = []
    for path in app_root.rglob("*.py"):
        if "not wired yet" in path.read_text(encoding="utf-8"):
            hits.append(str(path))

    assert hits == []


@pytest.mark.skipif(
    not get_settings().ai_worker_api_key,
    reason="no worker key in the environment",
)
async def test_a_live_pipeline_run(pipeline_job: Job, tmp_path: Path) -> None:
    await process_job(
        pipeline_job.id,
        handler=partial(run_analysis_pipeline, data_dir=tmp_path),
    )
