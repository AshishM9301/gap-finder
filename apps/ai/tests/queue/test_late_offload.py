"""T-083: the late pass is its own task — a slow model must not hold the queue.

The report is served before the late pass starts. A local reasoning model can take minutes to
polish one paragraph; the next job must not wait behind it. A late failure never fails a `done`
job, and a session purged mid-call leaves nothing behind.
"""

import asyncio
import logging
import uuid
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select

from app.analysis.store import write_analysis
from app.db.models import Analysis, LLMCall, ScanDiagnostics
from app.db.session import async_session_factory
from app.queue.jobs import create_job, live_job_ids
from app.queue.models import Job, JobEvent
from app.queue.processor import drain_late_checks, process_job
from app.services.session_endpoints import purge_session_data

FACTORS = {
    "required_coverage": 0.5,
    "nice_to_have": 1.0,
    "experience_fit": 1.0,
    "cert_gate": 1.0,
    "experience_delta": 0.0,
    "seniority_delta": 0,
}


def _payload(job_id: uuid.UUID) -> dict:
    return {
        "job_id": str(job_id),
        "score": 72.5,
        "band": "moderate",
        "factors": dict(FACTORS),
        "matched": [],
        "missing": [
            {
                "skill": "kubernetes",
                "requirement": "Kubernetes",
                "importance": 0.9,
                "required": True,
                "jd_evidence": "Kubernetes is required.",
                "doc_evidence": None,
                "courses": [],
                "certs": [],
            }
        ],
        "excess": [],
        "unmapped": [],
        "certs_required": [],
        "certs_missing": [],
        "learning_plan": [],
        "tips": ["Learn Kubernetes."],
        "fit_summary": "A moderate read.",
        "warnings": [],
        "judgements": [],
        "catalogue_rows": 350,
        "low_confidence": False,
        "failed_checks": [],
        "models": {"manager": "m", "worker": "w"},
        "created_at": "2026-01-01T00:00:00+00:00",
    }


class _SlowNarrative:
    """Answers only when the test releases it, like a local model on a slow machine."""

    model_name = "slow-fake"

    def __init__(self, started: asyncio.Event, release: asyncio.Event) -> None:
        self.started = started
        self.release = release
        self.calls = 0
        self.finished = False

    async def ainvoke(self, _messages):
        self.calls += 1
        self.started.set()
        await self.release.wait()
        self.finished = True
        return AIMessage(
            content='{"fit_summary": "Polished after the queue moved.", "tips": []}',
            usage_metadata={"input_tokens": 5, "output_tokens": 5, "total_tokens": 10},
        )


async def _new_job() -> Job:
    async with async_session_factory() as session:
        return await create_job(
            session,
            session_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            jd_text="We need Kubernetes.",
        )


async def _row(job_id: uuid.UUID) -> Job | None:
    async with async_session_factory() as session:
        return await session.get(Job, job_id)


async def _analysis(job_id: uuid.UUID) -> Analysis | None:
    async with async_session_factory() as session:
        return await session.scalar(select(Analysis).where(Analysis.job_id == job_id))


async def _events(job_id: uuid.UUID) -> list[JobEvent]:
    async with async_session_factory() as session:
        return list(
            await session.scalars(
                select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.seq)
            )
        )


async def _remove(*job_ids: uuid.UUID) -> None:
    async with async_session_factory() as session:
        for job_id in job_ids:
            await session.execute(delete(LLMCall).where(LLMCall.job_id == job_id))
            await session.execute(delete(Analysis).where(Analysis.job_id == job_id))
            await session.execute(delete(JobEvent).where(JobEvent.job_id == job_id))
            await session.execute(delete(Job).where(Job.id == job_id))
        await session.commit()


def _report_handler(model: _SlowNarrative):
    async def handler(context) -> None:
        await write_analysis(context.db, job_id=context.job.id, payload=_payload(context.job.id))
        context.late_models["narrative"] = model

    return handler


async def _stub_handler(context) -> None:
    await context.emit(step="stub", status="ok", message="Stub step.")


async def test_a_slow_late_pass_does_not_hold_the_next_job() -> None:
    first = await _new_job()
    second = await _new_job()
    started, release = asyncio.Event(), asyncio.Event()
    slow = _SlowNarrative(started, release)
    try:
        await process_job(first.id, handler=_report_handler(slow))

        # The job is done and its done event is on the wire before the late pass starts.
        assert (await _row(first.id)).status == "done"
        assert (await _events(first.id))[-1].step == "done"

        await asyncio.wait_for(started.wait(), timeout=2)
        assert slow.calls == 1

        # The first job's late pass is still blocked in the model; the queue is free.
        await process_job(second.id, handler=_stub_handler)
        assert (await _row(second.id)).status == "done"
        assert not slow.finished

        release.set()
        await drain_late_checks()
        assert slow.finished

        analysis = await _analysis(first.id)
        assert analysis is not None
        assert analysis.fit_summary == "Polished after the queue moved."

        async with async_session_factory() as session:
            rows = list(
                await session.scalars(
                    select(LLMCall).where(LLMCall.job_id == first.id).order_by(LLMCall.id)
                )
            )
        assert [row.step for row in rows] == ["narrative"]
        assert len(rows) == 1
    finally:
        release.set()
        await drain_late_checks()
        await _remove(first.id, second.id)


async def test_a_purge_during_the_late_pass_leaves_nothing_behind(tmp_path: Path) -> None:
    job = await _new_job()
    started, release = asyncio.Event(), asyncio.Event()
    slow = _SlowNarrative(started, release)
    try:
        await process_job(job.id, handler=_report_handler(slow))
        await asyncio.wait_for(started.wait(), timeout=2)

        # The scan's counters exist before the late pass, as they do in production.
        async with async_session_factory() as session:
            session.add(ScanDiagnostics(job_id=job.id, requirements=1, catalogue_hits=1, matched=0))
            await session.commit()

        # The user leaves while the model is still answering: the real purge, not a hand delete.
        async with async_session_factory() as session:
            await purge_session_data(session, job.session_id, artifacts_root=tmp_path)

        release.set()
        await drain_late_checks()

        async with async_session_factory() as session:
            assert await session.scalar(select(LLMCall).where(LLMCall.job_id == job.id)) is None
            assert await session.scalar(select(Analysis).where(Analysis.job_id == job.id)) is None
            assert (
                await session.scalar(
                    select(ScanDiagnostics).where(ScanDiagnostics.job_id == job.id)
                )
                is None
            )
            assert await session.scalar(select(JobEvent).where(JobEvent.job_id == job.id)) is None
            assert await session.get(Job, job.id) is None
        assert job.id not in await live_job_ids()  # nothing was re-enqueued
    finally:
        release.set()
        await drain_late_checks()
        await _remove(job.id)


async def test_a_late_failure_is_logged_by_class_and_never_by_its_text(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    marker = "Alice earns 120k at ACME"  # user text: must never reach a log line
    job = await _new_job()

    async def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError(marker)

    monkeypatch.setattr("app.queue.processor.run_late_checks", _boom)
    caplog.set_level(logging.WARNING, logger="app.queue.processor")
    try:
        await process_job(job.id, handler=_stub_handler)
        await drain_late_checks()

        assert (await _row(job.id)).status == "done"  # a late failure never fails a done job
        assert "late_checks_failed" in caplog.text
        assert "RuntimeError" in caplog.text
        assert str(job.id) in caplog.text
        assert marker not in caplog.text
    finally:
        await _remove(job.id)
