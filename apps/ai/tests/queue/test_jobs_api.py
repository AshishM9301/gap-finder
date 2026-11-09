import uuid

import httpx
import pytest

from app.main import app
from app.queue.redis import redis_client


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


async def _clean_arq(job_id: uuid.UUID) -> None:
    redis = redis_client()
    try:
        for attempt in (1, 2):
            member = f"{job_id}:{attempt}"
            await redis.zrem("arq:queue", member)
            await redis.delete(f"arq:job:{member}", f"arq:result:{member}")
    finally:
        await redis.aclose()


async def test_post_creates_a_queued_job_and_enqueues_it(
    client: httpx.AsyncClient, created_jobs: list[uuid.UUID]
) -> None:
    payload = {
        "session_id": str(uuid.uuid4()),
        "document_id": str(uuid.uuid4()),
        "jd_text": "We need a Python backend engineer.",
    }

    response = await client.post("/internal/jobs", json=payload)

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    job_id = uuid.UUID(body["id"])
    created_jobs.append(job_id)

    redis = redis_client()
    try:
        members = await redis.zrange("arq:queue", 0, -1)
    finally:
        await redis.aclose()
    assert f"{job_id}:1" in members

    await _clean_arq(job_id)


async def test_exactly_one_jd_source_is_required(client: httpx.AsyncClient) -> None:
    base = {"session_id": str(uuid.uuid4()), "document_id": str(uuid.uuid4())}

    both = await client.post(
        "/internal/jobs",
        json={**base, "jd_text": "x", "jd_document_id": str(uuid.uuid4())},
    )
    neither = await client.post("/internal/jobs", json=base)

    assert both.status_code == 422
    assert neither.status_code == 422


async def test_a_too_long_jd_is_refused(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/internal/jobs",
        json={
            "session_id": str(uuid.uuid4()),
            "document_id": str(uuid.uuid4()),
            "jd_text": "x" * 20_001,
        },
    )

    assert response.status_code == 413


async def test_status_endpoint(client: httpx.AsyncClient, job) -> None:
    response = await client.get(f"/internal/jobs/{job.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(job.id)
    assert body["status"] == "queued"
    assert body["progress_pct"] == 0


async def test_result_is_409_while_running_and_404_when_there_is_none(
    client: httpx.AsyncClient, job, db
) -> None:
    running = await client.get(f"/internal/jobs/{job.id}/result")
    assert running.status_code == 409

    row = await db.get(type(job), job.id)
    assert row is not None
    row.status = "done"
    await db.commit()

    missing = await client.get(f"/internal/jobs/{job.id}/result")
    assert missing.status_code == 404


async def test_an_unknown_job_is_404(client: httpx.AsyncClient) -> None:
    response = await client.get(f"/internal/jobs/{uuid.uuid4()}")

    assert response.status_code == 404
