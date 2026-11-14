import asyncio
import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.events.publisher import job_channel
from app.queue.lease import sweep_expired_leases
from app.queue.models import Job, JobEvent
from app.queue.processor import LeaseHeartbeat, process_job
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


async def _record_enqueue(job_id, *, attempt: int = 1) -> bool:
    """A stand-in for `enqueue_job`: it records the call and puts nothing in the live queue."""
    ENQUEUED.append((str(job_id), attempt))
    return True


ENQUEUED: list[tuple[str, int]] = []


async def _clean_arq(job_id) -> None:
    redis = redis_client()
    try:
        for attempt in (1, 2):
            member = f"{job_id}:{attempt}"
            await redis.zrem("arq:queue", member)
            await redis.delete(f"arq:job:{member}", f"arq:result:{member}")
    finally:
        await redis.aclose()


async def _stub_handler(context) -> None:
    await context.emit(step="stub", status="ok", message="Stub step.")


async def test_the_worker_runs_a_job_to_done(job) -> None:
    await process_job(job.id, handler=_stub_handler)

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


async def test_the_heartbeat_extends_a_running_lease(job) -> None:
    start = datetime.now(UTC) - timedelta(seconds=30)
    await _set(job.id, status="running", lease_until=start)

    async with LeaseHeartbeat(job.id, interval=0.05, lease_seconds=30):
        await asyncio.sleep(0.2)

    row = await _row(job.id)
    assert row is not None
    assert row.lease_until is not None
    assert row.lease_until > datetime.now(UTC) + timedelta(seconds=20)


async def test_the_heartbeat_leaves_a_finished_job_alone(job) -> None:
    await _set(job.id, status="done", lease_until=None)

    async with LeaseHeartbeat(job.id, interval=0.05, lease_seconds=30):
        await asyncio.sleep(0.2)

    row = await _row(job.id)
    assert row is not None
    assert row.status == "done"
    assert row.lease_until is None


async def test_a_long_handler_keeps_its_lease(job, monkeypatch) -> None:
    # A three-second lease with a 1 s heartbeat, and a handler that outlives the lease.
    monkeypatch.setattr(get_settings(), "job_lease_seconds", 3, raising=False)
    started = datetime.now(UTC)
    seen: dict[str, datetime | None] = {}

    async def slow_handler(context) -> None:
        await asyncio.sleep(2.2)
        row = await _row(context.job.id)
        assert row is not None
        seen["lease"] = row.lease_until

    await process_job(job.id, handler=slow_handler)

    assert seen["lease"] is not None
    # The heartbeat renewed the lease after the claim, so it reaches past the first one's expiry.
    assert seen["lease"] > started + timedelta(seconds=3.5)

    row = await _row(job.id)
    assert row is not None
    assert row.status == "done"
    assert row.lease_until is None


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
        # The enqueue is injected: a unit test must not push work into the live queue, or the
        # running worker picks the job up and races the assertions below.
        await sweep_expired_leases(enqueue=_record_enqueue)

        row = await _row(job.id)
        assert row is not None
        assert row.status == "queued"

        redis = redis_client()
        try:
            members = await redis.zrange("arq:queue", 0, -1)
        finally:
            await redis.aclose()
        assert f"{job.id}:2" not in members

        await _set(
            job.id,
            status="running",
            attempt=2,
            step="starting",
            lease_until=datetime.now(UTC) - timedelta(seconds=60),
        )
        await sweep_expired_leases(enqueue=_record_enqueue)

        row = await _row(job.id)
        assert row is not None
        assert row.status == "failed"
        assert row.error == "The analysis was interrupted twice."
        assert (await _events(job.id))[-1].payload["error_class"] == "LeaseExpired"
    finally:
        await _clean_arq(job.id)


async def test_a_stale_attempt_does_not_overwrite_a_job_it_no_longer_owns(job) -> None:
    """The sweeper (or a cancel) takes the job while this attempt is still working.

    The attempt must not write its terminal state over the new owner's. The write carries
    `WHERE status = 'running'`, so the database decides - a read-then-write cannot, because the
    session keeps its loaded values.
    """

    async def handler(context) -> None:
        await _set(context.job.id, status="queued", step="queued", lease_until=None)

    await process_job(job.id, handler=handler)

    row = await _row(job.id)
    assert row is not None
    assert row.status == "queued"
    assert row.finished_at is None


async def test_no_user_content_reaches_events_or_the_wire(job) -> None:
    marker = "We need a Python backend engineer."
    redis = redis_client()
    pubsub = redis.pubsub()
    try:
        await pubsub.subscribe(job_channel(job.id))
        await pubsub.get_message(timeout=2)  # subscribe confirmation
        await process_job(job.id, handler=_stub_handler)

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
