import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import async_session_factory
from app.events.publisher import job_channel
from app.queue.lease import sweep_expired_leases
from app.queue.models import Job, JobEvent
from app.queue.processor import process_job
from app.queue.redis import redis_client


async def _row(job_id):
    async with async_session_factory() as db:
        return await db.get(Job, job_id)


async def _events(job_id):
    async with async_session_factory() as db:
        rows = await db.scalars(
            select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.seq)
        )
        return list(rows)


async def _set(job_id, **values) -> None:
    async with async_session_factory() as db:
        row = await db.get(Job, job_id)
        assert row is not None
        for key, value in values.items():
            setattr(row, key, value)
        await db.commit()


async def _clean_arq(job_id) -> None:
    redis = redis_client()
    try:
        for attempt in (1, 2):
            member = f"{job_id}:{attempt}"
            await redis.zrem("arq:queue", member)
            await redis.delete(f"arq:job:{member}", f"arq:result:{member}")
    finally:
        await redis.aclose()


async def test_the_worker_runs_a_job_to_done(job) -> None:
    await process_job(job.id)

    row = await _row(job.id)
    assert row is not None
    assert row.status == "done"
    assert row.attempt == 1
    assert row.progress_pct == 100
    assert row.finished_at is not None
    assert row.lease_until is None

    events = await _events(job.id)
    assert [event.seq for event in events] == list(range(1, len(events) + 1))
    assert events[-1].step == "done"
    assert events[-1].status == "ok"


async def test_a_failure_records_a_safe_message_and_the_error_class(job) -> None:
    async def handler(context) -> None:
        raise RuntimeError("secret-marker-in-the-exception")

    await process_job(job.id, handler=handler)

    row = await _row(job.id)
    assert row is not None
    assert row.status == "failed"
    assert row.error == "The analysis failed."
    assert row.finished_at is not None

    events = await _events(job.id)
    assert events[-1].status == "failed"
    assert events[-1].payload["error_class"] == "RuntimeError"
    serialized = json.dumps(
        [
            {"message": event.message, "payload": event.payload, "step": event.step}
            for event in events
        ]
    )
    assert "secret-marker" not in serialized


async def test_the_sweeper_requeues_then_fails_after_two_attempts(job) -> None:
    try:
        await _set(
            job.id,
            status="running",
            attempt=1,
            step="starting",
            lease_until=datetime.now(UTC) - timedelta(seconds=60),
        )
        await sweep_expired_leases()

        row = await _row(job.id)
        assert row is not None
        assert row.status == "queued"

        redis = redis_client()
        try:
            members = await redis.zrange("arq:queue", 0, -1)
        finally:
            await redis.aclose()
        assert f"{job.id}:2" in members

        await _set(
            job.id,
            status="running",
            attempt=2,
            step="starting",
            lease_until=datetime.now(UTC) - timedelta(seconds=60),
        )
        await sweep_expired_leases()

        row = await _row(job.id)
        assert row is not None
        assert row.status == "failed"
        assert row.error == "The analysis was interrupted twice."
        assert (await _events(job.id))[-1].payload["error_class"] == "LeaseExpired"
    finally:
        await _clean_arq(job.id)


async def test_no_user_content_reaches_events_or_the_wire(job) -> None:
    marker = "We need a Python backend engineer."
    redis = redis_client()
    pubsub = redis.pubsub()
    try:
        await pubsub.subscribe(job_channel(job.id))
        await pubsub.get_message(timeout=2)  # subscribe confirmation
        await process_job(job.id)

        messages: list[str] = []
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.2)
            if message is None:
                break
            messages.append(str(message["data"]))
    finally:
        await pubsub.aclose()
        await redis.aclose()

    assert messages
    assert marker not in " ".join(messages)

    events = await _events(job.id)
    serialized = json.dumps(
        [{"message": event.message, "payload": event.payload} for event in events]
    )
    assert marker not in serialized


async def test_the_placeholder_handler_does_not_pretend_to_analyse(job) -> None:
    await process_job(job.id)

    events = await _events(job.id)
    placeholder = [event for event in events if event.step == "placeholder"]
    assert len(placeholder) == 1
    assert "not wired yet" in placeholder[0].message
