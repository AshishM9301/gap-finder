import asyncio
import json

import httpx
import pytest
from sqlalchemy import select

from app.db.session import async_session_factory
from app.events.publisher import job_channel
from app.events.sse import event_stream
from app.events.writer import emit_event
from app.main import app
from app.queue.models import JobEvent
from app.queue.redis import redis_client


async def _seqs(job_id) -> list[int]:
    async with async_session_factory() as db:
        rows = await db.scalars(
            select(JobEvent.seq).where(JobEvent.job_id == job_id).order_by(JobEvent.seq)
        )
        return list(rows)


async def test_seq_is_monotonic_and_gap_free(job) -> None:
    redis = redis_client()
    try:
        async with async_session_factory() as db:
            for index in range(5):
                await emit_event(
                    db,
                    redis,
                    job_id=job.id,
                    step=f"step-{index}",
                    status="info",
                    message=f"Step {index}.",
                )
    finally:
        await redis.aclose()

    assert await _seqs(job.id) == [1, 2, 3, 4, 5]


async def test_concurrent_writers_still_get_unique_sequences(job) -> None:
    async def write(label: str) -> None:
        redis = redis_client()
        try:
            async with async_session_factory() as db:
                await emit_event(
                    db,
                    redis,
                    job_id=job.id,
                    step=label,
                    status="info",
                    message=label,
                )
        finally:
            await redis.aclose()

    await asyncio.gather(write("a"), write("b"))

    assert await _seqs(job.id) == [1, 2]


async def test_the_published_message_matches_the_row(job) -> None:
    redis = redis_client()
    pubsub = redis.pubsub()
    try:
        await pubsub.subscribe(job_channel(job.id))
        await pubsub.get_message(timeout=2)  # wait for the subscribe confirmation

        async with async_session_factory() as db:
            event = await emit_event(
                db,
                redis,
                job_id=job.id,
                step="extract_profile",
                status="ok",
                message="Profile extracted.",
                payload={"skills": 12},
            )

        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=2)
        assert message is not None
        published = json.loads(message["data"])
        assert published["seq"] == event.seq
        assert published["step"] == event.step
        assert published["message"] == "Profile extracted."
        assert published["payload"] == {"skills": 12}
    finally:
        await pubsub.aclose()
        await redis.aclose()


async def test_events_after_the_cursor(job) -> None:
    redis = redis_client()
    try:
        async with async_session_factory() as db:
            for index in range(3):
                await emit_event(
                    db,
                    redis,
                    job_id=job.id,
                    step=f"s{index}",
                    status="info",
                    message="ok",
                )
    finally:
        await redis.aclose()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/internal/jobs/{job.id}/events?after=1")

    assert response.status_code == 200
    assert [event["seq"] for event in response.json()] == [2, 3]


async def test_the_sse_stream_frames_keepalives_and_closes(job) -> None:
    redis = redis_client()
    try:
        async with async_session_factory() as db:
            await emit_event(
                db,
                redis,
                job_id=job.id,
                step="starting",
                status="started",
                message="Job started.",
            )
    finally:
        await redis.aclose()

    stream = event_stream(job.id, keepalive_seconds=0.1)
    try:
        first = await asyncio.wait_for(anext(stream), 2)
        assert "id: 1" in first
        assert "event: progress" in first
        assert "Job started." in first

        keepalive = await asyncio.wait_for(anext(stream), 2)
        assert "event: keepalive" in keepalive

        redis = redis_client()
        try:
            async with async_session_factory() as db:
                await emit_event(
                    db,
                    redis,
                    job_id=job.id,
                    step="done",
                    status="ok",
                    message="Analysis complete.",
                )
        finally:
            await redis.aclose()

        done = await asyncio.wait_for(anext(stream), 2)
        assert "event: done" in done
        assert "id: 2" in done

        with pytest.raises(StopAsyncIteration):
            await anext(stream)
    finally:
        await stream.aclose()
