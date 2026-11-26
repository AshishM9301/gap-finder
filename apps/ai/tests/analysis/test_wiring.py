"""T-033: the pipeline runs matcher → scorer → report and writes the `analyses` row."""

import json
import uuid
from collections.abc import AsyncIterator
from functools import partial
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select

from app.analysis.report import REPORT_KEYS
from app.catalog.models import SkillCatalog
from app.catalog.seed import seed_catalog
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
from app.services.pipeline import TOO_MANY_REQUIREMENTS, run_analysis_pipeline

CV = "Python engineer with five years. Docker."
JD = "We need Python and Kubernetes."


def _evidence(text: str, needle: str, artifact: str) -> Evidence:
    start = text.index(needle)
    return Evidence(
        artifact=artifact,
        span=f"chars {start}-{start + len(needle)}",
        char_start=start,
        char_end=start + len(needle),
        page=1,
    )


async def _fake_profile(db, *, job_id, documents, **kwargs) -> CandidateProfile:
    return CandidateProfile(
        skills=[
            Skill(name="Python", evidence=_evidence(CV, "Python", "cv.txt")),
            Skill(name="Docker", evidence=_evidence(CV, "Docker", "cv.txt")),
        ],
        roles=[],
        years=YearsOfExperience(value=5, evidence=_evidence(CV, "five years", "cv.txt")),
        prompt_versions={"profile": "p1"},
    )


async def _fake_requirements(db, *, job_id, documents, **kwargs) -> Requirements:
    return Requirements(
        skills=[
            SkillRequirement(
                name="Python", required=True, evidence=_evidence(JD, "Python", "jd.txt")
            ),
            SkillRequirement(
                name="Kubernetes", required=True, evidence=_evidence(JD, "Kubernetes", "jd.txt")
            ),
        ],
        min_years=None,
        certifications=[],
        prompt_versions={"requirements": "p1"},
    )


class _NarrativeModel:
    model_name = "fake-manager"

    async def ainvoke(self, _messages):
        return AIMessage(
            content='{"fit_summary": "A moderate read.", "tips": ["Learn Kubernetes."]}',
            usage_metadata={"input_tokens": 5, "output_tokens": 5, "total_tokens": 10},
        )


@pytest.fixture
async def pipeline_job(tmp_path: Path) -> AsyncIterator[Job]:
    async with async_session_factory() as session:
        job = await create_job(
            session,
            session_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            jd_text=JD,
        )

    folder = tmp_path / "uploads" / str(job.session_id)
    folder.mkdir(parents=True)
    (folder / f"{job.document_id}.txt").write_text(CV, encoding="utf-8")

    yield job

    async with async_session_factory() as session:
        await session.execute(delete(Analysis).where(Analysis.job_id == job.id))
        await session.execute(delete(LLMCall).where(LLMCall.job_id == job.id))
        await session.execute(delete(ScanDiagnostics).where(ScanDiagnostics.job_id == job.id))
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
        await session.execute(delete(JobEvent).where(JobEvent.job_id == job.id))
        await session.execute(delete(Job).where(Job.id == job.id))
        await session.commit()


async def test_the_pipeline_writes_the_match_table_and_the_report(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with async_session_factory() as session:
        await seed_catalog(session)

    monkeypatch.setattr("app.services.pipeline.extract_profile", _fake_profile)
    monkeypatch.setattr("app.services.pipeline.extract_requirements", _fake_requirements)

    await process_job(
        pipeline_job.id,
        handler=partial(
            run_analysis_pipeline,
            data_dir=tmp_path,
            narrative_model=_NarrativeModel(),
        ),
    )

    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
        analysis = await session.scalar(select(Analysis).where(Analysis.job_id == pipeline_job.id))
        events = list(
            await session.scalars(
                select(JobEvent).where(JobEvent.job_id == pipeline_job.id).order_by(JobEvent.seq)
            )
        )

    assert job is not None and job.status == "done"
    assert analysis is not None

    payload = analysis.payload
    assert set(payload) == REPORT_KEYS
    assert payload["score"] == analysis.score
    assert payload["band"] == analysis.band
    assert payload["factors"] == analysis.factors
    assert payload["fit_summary"] == "A moderate read."
    assert payload["tips"] == ["Learn Kubernetes."]

    assert analysis.score == 72.5  # Python matched, Kubernetes missing, gate 1, fit 1
    assert analysis.band == "moderate"
    assert payload["factors"]["required_coverage"] == 0.5
    assert payload["factors"]["seniority_delta"] == 0

    assert [entry["skill"] for entry in payload["missing"]] == ["kubernetes"]
    assert payload["missing"][0]["jd_evidence"] == "Kubernetes"
    assert payload["missing"][0]["doc_evidence"] is None

    assert [step["skill"] for step in payload["learning_plan"]] == ["kubernetes"]
    courses = payload["missing"][0]["courses"]
    assert courses
    assert payload["learning_plan"][0]["est_hours"] == sum(course["hours"] for course in courses)
    assert payload["learning_plan"][0]["free"] is all(course["free"] for course in courses)

    artifacts = tmp_path / "artifacts" / str(pipeline_job.id)
    assert (artifacts / "match-table.attempt1.json").exists()

    steps = [event.step for event in events]
    assert steps.index("extract_requirements") < steps.index("match")
    assert steps.index("match") < steps.index("score")
    assert steps.index("score") < steps.index("report")

    # The diagnostic columns hold skill names and numbers, never the resume text.
    columns = json.dumps(
        {
            "matched": analysis.matched,
            "missing": analysis.missing,
            "excess": analysis.excess,
            "certs_required": analysis.certs_required,
        }
    )
    assert "Python engineer with five years" not in columns


async def test_the_pipeline_refuses_an_empty_catalogue(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A deployment fault (an unseeded catalogue) must never become a report."""
    monkeypatch.setattr("app.services.pipeline.extract_profile", _fake_profile)
    monkeypatch.setattr("app.services.pipeline.extract_requirements", _fake_requirements)

    async with async_session_factory() as session:
        await session.execute(delete(SkillCatalog))
        await session.commit()

    try:
        await process_job(
            pipeline_job.id,
            handler=partial(
                run_analysis_pipeline,
                data_dir=tmp_path,
                narrative_model=_NarrativeModel(),
            ),
        )

        async with async_session_factory() as session:
            job = await session.get(Job, pipeline_job.id)
            analysis = await session.scalar(
                select(Analysis).where(Analysis.job_id == pipeline_job.id)
            )

        assert job is not None
        assert job.status == "failed"
        assert job.error == "The skill catalogue is empty; the analysis cannot run."
        assert analysis is None
        match = tmp_path / "artifacts" / str(pipeline_job.id) / "match-table.attempt1.json"
        assert not match.exists()
    finally:
        async with async_session_factory() as session:
            await seed_catalog(session)


async def test_a_jd_whose_requirements_all_fail_to_resolve_is_not_a_report(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with async_session_factory() as session:
        await seed_catalog(session)

    async def _unmappable_requirements(db, *, job_id, documents, **kwargs) -> Requirements:
        return Requirements(
            skills=[
                SkillRequirement(
                    name="Quantum Basket Weaving",
                    required=True,
                    evidence=_evidence(JD, "Python", "jd.txt"),
                )
            ],
            min_years=None,
            certifications=[],
            prompt_versions={"requirements": "p1"},
        )

    monkeypatch.setattr("app.services.pipeline.extract_profile", _fake_profile)
    monkeypatch.setattr("app.services.pipeline.extract_requirements", _unmappable_requirements)

    await process_job(
        pipeline_job.id,
        handler=partial(
            run_analysis_pipeline,
            data_dir=tmp_path,
            narrative_model=_NarrativeModel(),
        ),
    )

    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
        analysis = await session.scalar(select(Analysis).where(Analysis.job_id == pipeline_job.id))

    assert job is not None
    assert job.status == "failed"
    assert job.error == (
        "This job's requirements could not be matched against the skill catalogue."
    )
    assert analysis is None


async def test_a_second_run_leaves_one_report_row(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with async_session_factory() as session:
        await seed_catalog(session)

    monkeypatch.setattr("app.services.pipeline.extract_profile", _fake_profile)
    monkeypatch.setattr("app.services.pipeline.extract_requirements", _fake_requirements)

    handler = partial(run_analysis_pipeline, data_dir=tmp_path, narrative_model=_NarrativeModel())
    await process_job(pipeline_job.id, handler=handler)

    # A re-run of the same job (the worker only accepts a non-terminal job).
    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
        assert job is not None
        job.status = "queued"
        job.step = "queued"
        job.finished_at = None
        await session.commit()

    await process_job(pipeline_job.id, handler=handler)

    async with async_session_factory() as session:
        rows = list(
            await session.scalars(select(Analysis).where(Analysis.job_id == pipeline_job.id))
        )

    assert len(rows) == 1


class _ForbiddenNarrativeModel:
    """A model that fails the test loudly if the critical path asks it for prose (T-071)."""

    model_name = "forbidden"

    def __init__(self) -> None:
        self.calls = 0

    async def ainvoke(self, _messages):
        self.calls += 1
        raise AssertionError("the narrative must not run before the report ships")


async def test_the_report_ships_without_a_narrative_call(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with async_session_factory() as session:
        await seed_catalog(session)

    monkeypatch.setattr("app.services.pipeline.extract_profile", _fake_profile)
    monkeypatch.setattr("app.services.pipeline.extract_requirements", _fake_requirements)
    forbidden = _ForbiddenNarrativeModel()
    await process_job(
        pipeline_job.id,
        handler=partial(run_analysis_pipeline, data_dir=tmp_path, narrative_model=forbidden),
        late_checks=False,
    )

    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
        analysis = await session.scalar(select(Analysis).where(Analysis.job_id == pipeline_job.id))
        narrative_calls = list(
            await session.scalars(
                select(LLMCall).where(
                    LLMCall.job_id == pipeline_job.id, LLMCall.step == "narrative"
                )
            )
        )

    assert job is not None and job.status == "done"
    assert analysis is not None
    assert forbidden.calls == 0
    assert narrative_calls == []
    # The fallback is not merely present: it reads the band the scorer computed.
    assert "Moderate fit" in analysis.payload["fit_summary"]
    assert analysis.fit_summary == analysis.payload["fit_summary"]
    assert analysis.payload["tips"]


async def test_a_pathological_jd_is_refused_before_the_match(
    pipeline_job: Job,
    tmp_path: Path,
    migrated_schema: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with async_session_factory() as session:
        await seed_catalog(session)

    limit = get_settings().ai_max_work_items_per_job

    async def _too_many(db, *, job_id, documents, **kwargs) -> Requirements:
        return Requirements(
            skills=[
                SkillRequirement(
                    name="Python", required=True, evidence=_evidence(JD, "Python", "jd.txt")
                )
                for _ in range(limit + 1)
            ],
            min_years=None,
            certifications=[],
            prompt_versions={"requirements": "p1"},
        )

    monkeypatch.setattr("app.services.pipeline.extract_profile", _fake_profile)
    monkeypatch.setattr("app.services.pipeline.extract_requirements", _too_many)

    await process_job(
        pipeline_job.id,
        handler=partial(
            run_analysis_pipeline, data_dir=tmp_path, narrative_model=_NarrativeModel()
        ),
        late_checks=False,
    )

    async with async_session_factory() as session:
        job = await session.get(Job, pipeline_job.id)
        analysis = await session.scalar(select(Analysis).where(Analysis.job_id == pipeline_job.id))

    assert job is not None
    assert job.status == "failed"
    assert job.error == TOO_MANY_REQUIREMENTS
    assert analysis is None
