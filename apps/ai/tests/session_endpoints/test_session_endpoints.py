import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from app.api.v1.sessions_internal import artifacts_root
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
from app.main import app
from app.queue.jobs import create_job
from app.queue.models import Job, JobEvent
from app.retrieval.models import Chunk
from app.services.session_endpoints import purge_session_data

MARKER = "USER-CONTENT-MARKER"


@pytest.fixture
async def client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    app.dependency_overrides[artifacts_root] = lambda: tmp_path
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(artifacts_root, None)


@pytest.fixture
async def sessions(tmp_path: Path) -> AsyncIterator[tuple[uuid.UUID, uuid.UUID]]:
    first = uuid.uuid4()
    second = uuid.uuid4()
    yield first, second

    async with async_session_factory() as db:
        for session_id in (first, second):
            await purge_session_data(db, session_id, artifacts_root=tmp_path)


async def _seed(
    session_id: uuid.UUID,
    artifact_root: Path,
    *,
    status: str = "done",
    tokens: tuple[int, int] = (10, 5),
    cost: str = "0.25",
    created_ago: timedelta = timedelta(),
    document_id: uuid.UUID | None = None,
    error: str | None = None,
) -> uuid.UUID:
    async with async_session_factory() as db:
        job = await create_job(
            db,
            session_id=session_id,
            document_id=document_id or uuid.uuid4(),
            jd_text="We need Python.",
        )
        job.status = status
        job.error = error
        job.created_at = datetime.now(UTC) - created_ago
        task_id = uuid.uuid4()
        db.add_all(
            [
                Task(
                    id=task_id,
                    job_id=job.id,
                    seq=1,
                    title="Extract",
                    status="done",
                    role="worker",
                    objective=MARKER,
                    brief={"objective": MARKER},
                    acceptance=["Every claim cites evidence."],
                    allowed_tools=[],
                    max_tool_calls=0,
                    max_model_calls=0,
                    attempt=1,
                ),
                TaskReport(
                    id=uuid.uuid4(),
                    task_id=task_id,
                    status="done",
                    summary=MARKER,
                    findings=[],
                    claims=[],
                    artifacts=[],
                    self_check=[],
                ),
                TaskVerification(
                    id=uuid.uuid4(),
                    task_id=task_id,
                    decision="accept",
                    checks={},
                    rationale="ok",
                    confidence=1.0,
                ),
                Decision(
                    id=uuid.uuid4(),
                    job_id=job.id,
                    task_id=task_id,
                    decision="accept",
                    rationale="ok",
                ),
                JobEvent(
                    job_id=job.id,
                    seq=1,
                    step="starting",
                    status="started",
                    message="Job started.",
                    payload={},
                ),
                Chunk(
                    id=uuid.uuid4(),
                    job_id=job.id,
                    document_id=uuid.uuid4(),
                    ordinal=0,
                    content=MARKER,
                    meta={},
                ),
                LLMCall(
                    job_id=job.id,
                    task_id=task_id,
                    step="extract_profile",
                    role="worker",
                    provider="deepseek",
                    model="m",
                    input_tokens=tokens[0],
                    output_tokens=tokens[1],
                    cost_usd=Decimal(cost),
                    latency_ms=1,
                    ok=True,
                ),
                # T-070: one row per analysis, session-derived like the ledger.
                ScanDiagnostics(
                    job_id=job.id,
                    requirements=5,
                    catalogue_hits=3,
                    matched=3,
                    ambiguous=1,
                    tokens=5,
                    unmatched_tokens=1,
                ),
            ]
        )
        await db.commit()

        folder = artifact_root / str(job.id)
        (folder / "nested").mkdir(parents=True)
        (folder / "out.json").write_text("{}", encoding="utf-8")
        (folder / "nested" / "x.md").write_text("x", encoding="utf-8")
        return job.id


async def _counts(job_ids: list[uuid.UUID]) -> dict[str, int]:
    async with async_session_factory() as db:
        return {
            "jobs": int(
                await db.scalar(select(func.count()).select_from(Job).where(Job.id.in_(job_ids)))
                or 0
            ),
            "job_events": int(
                await db.scalar(
                    select(func.count()).select_from(JobEvent).where(JobEvent.job_id.in_(job_ids))
                )
                or 0
            ),
            "tasks": int(
                await db.scalar(
                    select(func.count()).select_from(Task).where(Task.job_id.in_(job_ids))
                )
                or 0
            ),
            "reports": int(
                await db.scalar(
                    select(func.count())
                    .select_from(TaskReport)
                    .where(TaskReport.task_id.in_(select(Task.id).where(Task.job_id.in_(job_ids))))
                )
                or 0
            ),
            "verifications": int(
                await db.scalar(
                    select(func.count())
                    .select_from(TaskVerification)
                    .where(
                        TaskVerification.task_id.in_(
                            select(Task.id).where(Task.job_id.in_(job_ids))
                        )
                    )
                )
                or 0
            ),
            "decisions": int(
                await db.scalar(
                    select(func.count()).select_from(Decision).where(Decision.job_id.in_(job_ids))
                )
                or 0
            ),
            "chunks": int(
                await db.scalar(
                    select(func.count()).select_from(Chunk).where(Chunk.job_id.in_(job_ids))
                )
                or 0
            ),
            "llm_calls": int(
                await db.scalar(
                    select(func.count()).select_from(LLMCall).where(LLMCall.job_id.in_(job_ids))
                )
                or 0
            ),
            "scan_diagnostics": int(
                await db.scalar(
                    select(func.count())
                    .select_from(ScanDiagnostics)
                    .where(ScanDiagnostics.job_id.in_(job_ids))
                )
                or 0
            ),
        }


async def test_purge_removes_every_row_and_the_artifacts(
    client: httpx.AsyncClient,
    sessions: tuple[uuid.UUID, uuid.UUID],
    tmp_path: Path,
) -> None:
    first, second = sessions
    first_job = await _seed(first, tmp_path)
    second_job = await _seed(second, tmp_path)

    response = await client.post(f"/internal/sessions/{first}/purge")

    assert response.status_code == 200
    body = response.json()
    assert body["rows_deleted"] == 9
    assert body["files_deleted"] == 2

    assert await _counts([first_job]) == {
        "jobs": 0,
        "job_events": 0,
        "tasks": 0,
        "reports": 0,
        "verifications": 0,
        "decisions": 0,
        "chunks": 0,
        "llm_calls": 0,
        "scan_diagnostics": 0,
    }
    assert all(value > 0 for value in (await _counts([second_job])).values())

    assert not (tmp_path / str(first_job)).exists()
    assert (tmp_path / str(second_job) / "out.json").exists()


async def test_purge_removes_the_scans_diagnostics(
    client: httpx.AsyncClient, sessions: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    """T-070: the counters are session-derived, so a hard delete takes them with the ledger."""
    first, second = sessions
    first_job = await _seed(first, tmp_path)
    second_job = await _seed(second, tmp_path)

    async with async_session_factory() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(ScanDiagnostics)
                .where(ScanDiagnostics.job_id == first_job)
            )
            == 1
        )

    assert (await client.post(f"/internal/sessions/{first}/purge")).status_code == 200

    async with async_session_factory() as db:
        first_rows = list(
            await db.scalars(select(ScanDiagnostics).where(ScanDiagnostics.job_id == first_job))
        )
        second_rows = list(
            await db.scalars(select(ScanDiagnostics).where(ScanDiagnostics.job_id == second_job))
        )
    assert first_rows == []
    assert len(second_rows) == 1


async def test_purge_is_idempotent_and_unknown_sessions_are_zero(
    client: httpx.AsyncClient, sessions: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    first, _ = sessions
    await _seed(first, tmp_path)

    assert (await client.post(f"/internal/sessions/{first}/purge")).json() == {
        "rows_deleted": 9,
        "files_deleted": 2,
    }
    assert (await client.post(f"/internal/sessions/{first}/purge")).json() == {
        "rows_deleted": 0,
        "files_deleted": 0,
    }
    assert (await client.post(f"/internal/sessions/{uuid.uuid4()}/purge")).json() == {
        "rows_deleted": 0,
        "files_deleted": 0,
    }


async def test_usage_sums_the_llm_calls_of_the_session(
    client: httpx.AsyncClient, sessions: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    first, second = sessions
    await _seed(first, tmp_path, tokens=(10, 5), cost="0.25")
    await _seed(second, tmp_path, tokens=(1, 1), cost="0.5")

    response = await client.get(f"/internal/sessions/{first}/usage")

    assert response.status_code == 200
    body = response.json()
    assert body["job_count"] == 1
    assert body["tokens_used"] == 15
    assert Decimal(str(body["cost_usd"])) == Decimal("0.25")

    empty = await client.get(f"/internal/sessions/{uuid.uuid4()}/usage")
    empty_body = empty.json()
    assert empty_body["job_count"] == 0
    assert empty_body["tokens_used"] == 0
    assert Decimal(str(empty_body["cost_usd"])) == Decimal("0")


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("queued", True),
        ("running", True),
        ("done", False),
        ("failed", False),
        ("cancelled", False),
    ],
)
async def test_running_reflects_the_job_state(
    client: httpx.AsyncClient,
    sessions: tuple[uuid.UUID, uuid.UUID],
    tmp_path: Path,
    status: str,
    expected: bool,
) -> None:
    first, _ = sessions
    await _seed(first, tmp_path, status=status)

    response = await client.post(f"/internal/sessions/{first}/running")

    assert response.status_code == 200
    assert response.json() == {"running": expected}


async def test_running_is_false_without_a_job(client: httpx.AsyncClient) -> None:
    response = await client.post(f"/internal/sessions/{uuid.uuid4()}/running")

    assert response.json() == {"running": False}


async def test_the_session_job_list_is_newest_first(
    client: httpx.AsyncClient, sessions: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    first, _ = sessions
    older = await _seed(first, tmp_path, created_ago=timedelta(hours=1))
    newer = await _seed(first, tmp_path, created_ago=timedelta())

    response = await client.get(f"/internal/sessions/{first}/jobs")

    assert response.status_code == 200
    rows = response.json()
    assert [row["id"] for row in rows] == [str(newer), str(older)]
    assert set(rows[0]) == {
        "id",
        "document_id",
        "status",
        "step",
        "progress_pct",
        "score",
        "band",
        "error",
        "created_at",
    }


async def test_the_session_job_list_carries_the_resume_and_the_error(
    client: httpx.AsyncClient, sessions: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    """T-046: the list is what the report page reads to reuse a resume and to explain a failure."""
    first, _ = sessions
    document_id = uuid.uuid4()
    job_id = await _seed(
        first,
        tmp_path,
        status="failed",
        document_id=document_id,
        error="The analysis was interrupted twice.",
    )

    rows = (await client.get(f"/internal/sessions/{first}/jobs")).json()

    entry = next(row for row in rows if row["id"] == str(job_id))
    assert entry["document_id"] == str(document_id)
    assert entry["error"] == "The analysis was interrupted twice."


async def test_the_session_job_list_carries_the_score_and_band(
    client: httpx.AsyncClient, sessions: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    first, _ = sessions
    job_id = await _seed(first, tmp_path, status="done")
    async with async_session_factory() as db:
        db.add(
            Analysis(
                id=uuid.uuid4(),
                job_id=job_id,
                score=72.5,
                band="moderate",
                factors={"required_coverage": 0.5},
                matched=[],
                missing=[],
                excess=[],
                certs_required=[],
                certs_missing=[],
                learning_plan=[],
                tips=[],
                fit_summary="A read.",
                low_confidence=False,
                failed_checks=[],
                payload={"score": 72.5, "band": "moderate"},
            )
        )
        await db.commit()

    response = await client.get(f"/internal/sessions/{first}/jobs")

    entry = next(row for row in response.json() if row["id"] == str(job_id))
    assert entry["score"] == 72.5
    assert entry["band"] == "moderate"


async def test_no_endpoint_returns_user_content(
    client: httpx.AsyncClient, sessions: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    first, _ = sessions
    await _seed(first, tmp_path)

    responses = [
        await client.get(f"/internal/sessions/{first}/usage"),
        await client.post(f"/internal/sessions/{first}/running"),
        await client.get(f"/internal/sessions/{first}/jobs"),
        await client.post(f"/internal/sessions/{first}/purge"),
    ]

    for response in responses:
        assert MARKER not in response.text
