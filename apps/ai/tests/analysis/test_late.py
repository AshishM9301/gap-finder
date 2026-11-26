"""T-071: the late pass — the report is served before either model call happens.

The narrative polish and the advisory critique run in the worker *after* the job is `done`. They may
change the prose and the doubt badge; they may never change a number (`AD-006`).
"""

import json
import uuid

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select

from app.analysis.store import write_analysis
from app.core.config import get_settings
from app.db.models import Analysis, LLMCall
from app.db.session import async_session_factory
from app.queue.jobs import create_job
from app.queue.models import Job
from app.services.pipeline import run_late_checks

FACTORS = {
    "required_coverage": 0.5,
    "nice_to_have": 1.0,
    "experience_fit": 1.0,
    "cert_gate": 1.0,
    "experience_delta": 0.0,
    "seniority_delta": 0,
}


def _payload() -> dict:
    return {
        "job_id": "not-the-row-id",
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


class _Narrative:
    model_name = "fake-manager-fast"

    def __init__(self, content: str) -> None:
        self.content = content
        self.calls = 0

    async def ainvoke(self, _messages):
        self.calls += 1
        return AIMessage(
            content=self.content,
            usage_metadata={"input_tokens": 5, "output_tokens": 5, "total_tokens": 10},
        )


class _Judge:
    model_name = "fake-judge"

    def __init__(self, content: str) -> None:
        self.content = content
        self.calls = 0

    async def ainvoke(self, _messages):
        self.calls += 1
        return AIMessage(
            content=self.content,
            usage_metadata={"input_tokens": 3, "output_tokens": 3, "total_tokens": 6},
        )


async def _job_with_report(*, payload: dict | None = None) -> Job:
    async with async_session_factory() as session:
        job = await create_job(
            session,
            session_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            jd_text="We need Kubernetes.",
        )
        job.status = "done"
        await session.commit()
        body = payload or _payload()
        body["job_id"] = str(job.id)
        await write_analysis(session, job_id=job.id, payload=body)
        return job


async def _remove(job_id: uuid.UUID) -> None:
    async with async_session_factory() as session:
        await session.execute(delete(LLMCall).where(LLMCall.job_id == job_id))
        await session.execute(delete(Analysis).where(Analysis.job_id == job_id))
        await session.execute(delete(Job).where(Job.id == job_id))
        await session.commit()


async def _row(job_id: uuid.UUID) -> Analysis:
    async with async_session_factory() as session:
        row = await session.scalar(select(Analysis).where(Analysis.job_id == job_id))
    assert row is not None
    return row


def _numbers(row: Analysis) -> tuple:
    """The score, the band and the six factors — byte-identical before and after the late pass."""
    return (
        row.score,
        row.band,
        json.dumps(row.factors, sort_keys=True),
        json.dumps(row.payload["score"]),
        json.dumps(row.payload["band"]),
        json.dumps(row.payload["factors"], sort_keys=True),
    )


async def test_the_late_polish_changes_only_the_prose(migrated_schema: None) -> None:
    job = await _job_with_report()
    try:
        before = await _row(job.id)
        numbers = _numbers(before)

        await run_late_checks(
            job.id,
            narrative_model=_Narrative(
                '{"fit_summary": "A sharper read.", "tips": ["Take the CKA."]}'
            ),
        )

        after = await _row(job.id)
        assert _numbers(after) == numbers
        assert after.fit_summary == "A sharper read."
        assert after.payload["fit_summary"] == "A sharper read."
        assert after.tips == ["Take the CKA."]
        assert after.payload["tips"] == ["Take the CKA."]
        assert after.low_confidence is False
        assert after.failed_checks == []

        async with async_session_factory() as session:
            rows = list(
                await session.scalars(
                    select(LLMCall).where(LLMCall.job_id == job.id).order_by(LLMCall.id)
                )
            )
        assert [row.step for row in rows] == ["narrative"]
        assert rows[0].role == "manager"
        assert rows[0].provider == "minimax"
        assert rows[0].model == "fake-manager-fast"
    finally:
        await _remove(job.id)


async def test_a_rejecting_critic_lands_after_the_response(migrated_schema: None) -> None:
    job = await _job_with_report()
    try:
        before = await _row(job.id)
        numbers = _numbers(before)
        # The same prose: the narrative pass must not touch the report, only the verdict does.
        same_prose = _Narrative(
            '{"fit_summary": "A moderate read.", "tips": ["Learn Kubernetes."]}'
        )
        judge = _Judge('{"verdict": "reject", "rationale": "The prose overstates the fit."}')

        await run_late_checks(job.id, narrative_model=same_prose, critic_model=judge)

        after = await _row(job.id)
        assert _numbers(after) == numbers
        assert after.low_confidence is True
        assert after.failed_checks == ["critic"]
        assert after.payload["failed_checks"] == ["critic"]
        assert after.payload["low_confidence"] is True
        assert after.fit_summary == before.fit_summary
        assert after.tips == before.tips

        async with async_session_factory() as session:
            rows = list(
                await session.scalars(
                    select(LLMCall).where(LLMCall.job_id == job.id).order_by(LLMCall.id)
                )
            )
        assert [row.step for row in rows] == ["narrative", "critic"]
        assert [row.role for row in rows] == ["manager", "judge"]
        assert [row.model for row in rows] == ["fake-manager-fast", "fake-judge"]
    finally:
        await _remove(job.id)


async def test_an_accepting_critic_leaves_the_report_alone(migrated_schema: None) -> None:
    job = await _job_with_report()
    try:
        before = await _row(job.id)
        numbers = _numbers(before)
        judge = _Judge('{"verdict": "accept", "rationale": "Consistent."}')

        await run_late_checks(job.id, critic_model=judge)

        after = await _row(job.id)
        assert _numbers(after) == numbers
        assert after.low_confidence is False
        assert after.failed_checks == []
        assert judge.calls == 1
    finally:
        await _remove(job.id)


async def test_a_report_with_a_failed_check_is_not_critiqued(
    migrated_schema: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = _payload()
    payload["failed_checks"] = ["evidence"]
    payload["low_confidence"] = True
    job = await _job_with_report(payload=payload)
    monkeypatch.setattr(get_settings(), "ai_manager_api_key", "")
    try:
        judge = _Judge('{"verdict": "reject", "rationale": "Bad."}')

        await run_late_checks(job.id, critic_model=judge)

        assert judge.calls == 0
        after = await _row(job.id)
        assert after.failed_checks == ["evidence"]
        assert after.low_confidence is True
        async with async_session_factory() as session:
            calls = list(await session.scalars(select(LLMCall).where(LLMCall.job_id == job.id)))
        assert calls == []
    finally:
        await _remove(job.id)


async def test_the_late_narrative_uses_manager_fast(
    migrated_schema: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = await _job_with_report()
    monkeypatch.setattr(get_settings(), "ai_manager_api_key", "configured")
    roles: list[str] = []

    def factory(role):
        roles.append(role)
        return _Narrative('{"fit_summary": "From the fast manager.", "tips": []}')

    monkeypatch.setattr("app.llm.caller.chat_model_for", factory)
    try:
        await run_late_checks(job.id)

        assert roles == ["manager_fast"]
        after = await _row(job.id)
        assert after.fit_summary == "From the fast manager."
        async with async_session_factory() as session:
            rows = list(await session.scalars(select(LLMCall).where(LLMCall.job_id == job.id)))
        assert len(rows) == 1
        assert rows[0].step == "narrative"
        assert rows[0].provider == "minimax"
    finally:
        await _remove(job.id)


async def test_a_job_that_is_not_done_gets_no_late_call(migrated_schema: None) -> None:
    job = await _job_with_report()
    async with async_session_factory() as session:
        current = await session.get(Job, job.id)
        assert current is not None
        current.status = "running"
        await session.commit()
    try:
        narrative = _Narrative('{"fit_summary": "Late.", "tips": []}')
        judge = _Judge('{"verdict": "reject", "rationale": "Bad."}')
        await run_late_checks(job.id, narrative_model=narrative, critic_model=judge)

        assert narrative.calls == 0
        assert judge.calls == 0
        after = await _row(job.id)
        assert after.fit_summary == "A moderate read."
        assert after.failed_checks == []
    finally:
        await _remove(job.id)
