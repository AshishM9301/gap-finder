"""T-042: the aggregate the /ops page reads — totals per model and per step, from the ledger.

The test DB may hold other ledger rows (other suites), so every assertion is scoped with the
endpoint's `model` filter and a unique model name.
"""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import delete

from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.main import app


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.fixture
async def calls() -> AsyncIterator[dict]:
    suffix = uuid.uuid4().hex[:8]
    model_a = f"model-a-{suffix}"
    model_b = f"model-b-{suffix}"
    first = uuid.uuid4()
    second = uuid.uuid4()
    now = datetime.now(UTC)

    rows = [
        # model-a: three calls, one failed, latencies 100/200/300
        (first, "extract_profile", model_a, True, 10, 5, 100, now - timedelta(minutes=30)),
        (
            first,
            "extract_requirements",
            model_a,
            True,
            20,
            10,
            200,
            now - timedelta(minutes=20),
        ),
        (first, "narrative", model_a, False, 30, 15, 300, now - timedelta(minutes=10)),
        # model-b: one recent call and one outside the default 24 h window
        (second, "extract_profile", model_b, True, 40, 20, 400, now - timedelta(hours=1)),
        (second, "extract_profile", model_b, True, 99, 99, 999, now - timedelta(hours=48)),
    ]

    async with async_session_factory() as db:
        for job_id, step, model, ok, input_tokens, output_tokens, latency, created in rows:
            db.add(
                LLMCall(
                    job_id=job_id,
                    task_id=None,
                    step=step,
                    role="worker",
                    provider="deepseek",
                    model=model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=Decimal("0"),
                    latency_ms=latency,
                    ok=ok,
                    error=None if ok else "RuntimeError",
                    created_at=created,
                )
            )
        await db.commit()

    yield {"a": first, "b": second, "model_a": model_a, "model_b": model_b}

    async with async_session_factory() as db:
        await db.execute(delete(LLMCall).where(LLMCall.job_id.in_((first, second))))
        await db.commit()


async def test_the_aggregate_matches_the_ledger(
    client: httpx.AsyncClient, calls: dict, migrated_schema: None
) -> None:
    response = await client.get("/admin/usage", params={"model": calls["model_a"]})

    assert response.status_code == 200
    body = response.json()
    [entry] = body["by_model"]

    assert entry["model"] == calls["model_a"]
    assert entry["calls"] == 3
    assert entry["input_tokens"] == 60
    assert entry["output_tokens"] == 30
    assert entry["failures"] == 1
    assert entry["latency"]["mean_ms"] == pytest.approx(200)
    assert entry["latency"]["p50_ms"] == pytest.approx(200)
    assert entry["latency"]["p95_ms"] == pytest.approx(290)
    assert entry["cost_usd"] == 0

    steps = {step["step"]: step for step in body["by_step"]}
    assert set(steps) == {"extract_profile", "extract_requirements", "narrative"}
    assert steps["narrative"]["failures"] == 1
    assert steps["extract_profile"]["calls"] == 1

    assert body["totals"] == {
        "calls": 3,
        "input_tokens": 60,
        "output_tokens": 30,
        "failures": 1,
        "cost_usd": 0.0,
    }
    assert body["cost_known"] is False  # the cost table is 0 ("unknown")
    assert body["model"] == calls["model_a"]
    assert body["since"] and body["until"]


async def test_the_default_window_is_24_hours(
    client: httpx.AsyncClient, calls: dict, migrated_schema: None
) -> None:
    body = (await client.get("/admin/usage", params={"model": calls["model_b"]})).json()

    [entry] = body["by_model"]
    assert entry["calls"] == 1  # the 48 h old row is outside the default window
    assert entry["latency"]["p50_ms"] == pytest.approx(400)


async def test_the_jobs_that_used_a_model(
    client: httpx.AsyncClient, calls: dict, migrated_schema: None
) -> None:
    body = (await client.get("/admin/usage", params={"model": calls["model_a"]})).json()
    [entry] = body["by_model"]

    jobs = entry["jobs"]
    assert [job["job_id"] for job in jobs] == [str(calls["a"])]
    assert jobs[0]["calls"] == 3
    assert jobs[0]["failures"] == 1
    assert jobs[0]["last_at"]


async def test_the_window_is_a_parameter(
    client: httpx.AsyncClient, calls: dict, migrated_schema: None
) -> None:
    since = (datetime.now(UTC) - timedelta(hours=72)).isoformat()
    wide = (
        await client.get("/admin/usage", params={"model": calls["model_b"], "since": since})
    ).json()
    assert wide["by_model"][0]["calls"] == 2

    future = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    empty = (
        await client.get("/admin/usage", params={"model": calls["model_a"], "since": future})
    ).json()
    assert empty["totals"]["calls"] == 0
    assert empty["by_model"] == []
    assert empty["by_step"] == []


async def test_the_aggregate_carries_no_user_content(
    client: httpx.AsyncClient, calls: dict, migrated_schema: None
) -> None:
    body = await client.get("/admin/usage", params={"model": calls["model_a"]})
    text = body.text

    for marker in ("CERTIFICATIONS", "Python engineer", "We are hiring", ".txt", ".pdf"):
        assert marker not in text
