"""The `/ops` relay: the ai aggregate (spend + the scan's diagnostics) and the job drill-down,
pass-through only."""

import uuid
from typing import Any

import httpx
import pytest

from app.api.v1.ops import OpsDispatch, OpsNotFound, OpsUnavailable, get_ops_dispatch
from app.main import app

USAGE = {
    "since": "2026-01-01T00:00:00+00:00",
    "until": "2026-01-02T00:00:00+00:00",
    "model": None,
    "cost_known": False,
    "totals": {"calls": 3, "input_tokens": 60, "output_tokens": 30, "failures": 1, "cost_usd": 0},
    "by_model": [
        {
            "model": "deepseek/deepseek-v4-pro",
            "provider": "deepseek",
            "role": "worker",
            "calls": 3,
            "input_tokens": 60,
            "output_tokens": 30,
            "failures": 1,
            "latency": {"mean_ms": 200, "p50_ms": 200, "p95_ms": 290},
            "cost_usd": 0,
            "jobs": [
                {
                    "job_id": "job-1",
                    "calls": 3,
                    "failures": 1,
                    "last_at": "2026-01-01T00:00:00+00:00",
                }
            ],
        }
    ],
    "by_step": [
        {
            "step": "extract_profile",
            "calls": 2,
            "input_tokens": 40,
            "output_tokens": 20,
            "failures": 0,
            "latency": {"mean_ms": 150, "p50_ms": 150, "p95_ms": 190},
            "cost_usd": 0,
        }
    ],
    # T-070: the scan's own counters and rates — no text, and not per model.
    "scan": {
        "scans": 2,
        "requirements": 10,
        "catalogue_hits": 9,
        "matched": 6,
        "ambiguous": 1,
        "tokens": 8,
        "unmatched_tokens": 2,
        "catalogue_hit_rate": 0.9,
        "ambiguity_rate": 0.1667,
        "unmatched_token_rate": 0.25,
    },
}

JOB = {
    "job": {"id": "job-1", "status": "done", "step": "done", "progress_pct": 100},
    "analysis": {"id": "analysis-1", "score": 72.5, "band": "moderate"},
    "tasks": [],
    "reports": [],
    "verifications": [],
    "decisions": [],
    "artifacts": [],
    "llm_calls": [],
}


class FakeOpsDispatch(OpsDispatch):
    def __init__(self) -> None:
        self.calls: list[tuple[str | None, str | None]] = []
        self.jobs: list[uuid.UUID] = []
        self.fail: Exception | None = None

    async def usage(self, *, since: str | None, model: str | None) -> dict[str, Any]:
        if self.fail is not None:
            raise self.fail
        self.calls.append((since, model))
        return USAGE

    async def job(self, job_id: uuid.UUID) -> dict[str, Any]:
        if self.fail is not None:
            raise self.fail
        self.jobs.append(job_id)
        return JOB


@pytest.fixture
def dispatch() -> FakeOpsDispatch:
    return FakeOpsDispatch()


@pytest.fixture
async def client(dispatch: FakeOpsDispatch):
    app.dependency_overrides[get_ops_dispatch] = lambda: dispatch
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_ops_dispatch, None)


async def test_usage_is_relayed_with_its_window(
    client: httpx.AsyncClient, dispatch: FakeOpsDispatch
) -> None:
    response = await client.get(
        "/api/v1/ops/usage", params={"since": "2026-01-01T00:00:00Z", "model": "m"}
    )

    assert response.status_code == 200
    assert response.json() == USAGE
    assert dispatch.calls == [("2026-01-01T00:00:00Z", "m")]


async def test_the_scan_diagnostics_are_relayed_untouched(
    client: httpx.AsyncClient, dispatch: FakeOpsDispatch
) -> None:
    body = (await client.get("/api/v1/ops/usage")).json()

    # The api does not reshape the ai's numbers: same counts, same rates, no text.
    assert body["scan"] == USAGE["scan"]
    assert set(body["scan"]) == {
        "scans",
        "requirements",
        "catalogue_hits",
        "matched",
        "ambiguous",
        "tokens",
        "unmatched_tokens",
        "catalogue_hit_rate",
        "ambiguity_rate",
        "unmatched_token_rate",
    }


async def test_the_job_drilldown_is_relayed(
    client: httpx.AsyncClient, dispatch: FakeOpsDispatch
) -> None:
    job_id = uuid.uuid4()

    response = await client.get(f"/api/v1/ops/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json() == JOB
    assert dispatch.jobs == [job_id]


async def test_a_missing_job_is_404(client: httpx.AsyncClient, dispatch: FakeOpsDispatch) -> None:
    dispatch.fail = OpsNotFound("The job does not exist.")

    response = await client.get(f"/api/v1/ops/jobs/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_an_unavailable_ai_is_503(
    client: httpx.AsyncClient, dispatch: FakeOpsDispatch
) -> None:
    dispatch.fail = OpsUnavailable("The operations endpoint is unavailable.")

    response = await client.get("/api/v1/ops/usage")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
