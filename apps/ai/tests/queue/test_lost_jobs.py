"""T-052: a `queued` job whose arq message is gone ends in a terminal state instead of hanging.

The sweeper's two collaborators are injected in every test (`enqueue`, `live_ids`): a test that
enqueued into the **live** queue would race the running worker, which is how a sweeper test failed
3 times in 5 (T-023).
"""

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.main import app
from app.queue import jobs as jobs_module
from app.queue.jobs import live_job_ids
from app.queue.lease import QUEUE_LOST_REASON, sweep_jobs, sweep_lost_jobs
from app.queue.models import Job, JobEvent
from app.queue.processor import process_job

#: The fixture job's JD text. It must never reach an event, a sentence or a log line.
MARKER = "We need a Python backend engineer."


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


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


def _later(minutes: int = 10) -> datetime:
    """A clock the **test** holds: the row is old for this sweep, still young for the live cron.

    The worker's cron runs every 30 s against the same database. Setting `created_at` back would
    make the test's row a candidate for the live sweeper too — it would re-enqueue the job into the
    live queue and the running worker would race the assertions. Shifting the sweep's `now` forward
    leaves the row fresh for the cron and old for the test.
    """
    return datetime.now(UTC) + timedelta(minutes=minutes)


def _recorder():
    calls: list[tuple[uuid.UUID, int]] = []

    async def enqueue(job_id, *, attempt: int = 1) -> bool:
        calls.append((job_id, attempt))
        return True

    return calls, enqueue


def _own_calls(calls: list[tuple[uuid.UUID, int]], job_id: uuid.UUID):
    """Only this job's calls: the sweeper is global, and the dev database holds other rows."""
    return [call for call in calls if call[0] == job_id]


async def _nothing_in_the_queue() -> set[uuid.UUID]:
    return set()


async def _stub_handler(context) -> None:
    await context.emit(step="stub", status="ok", message="Stub step.")


def _serialized(events) -> str:
    return json.dumps(
        [
            {"message": event.message, "payload": event.payload, "step": event.step}
            for event in events
        ]
    )


async def test_a_lost_job_is_requeued_on_a_fresh_arq_id_and_can_run(job) -> None:
    """The row says `queued`, the queue does not hold it: the sweeper gives it a new message."""
    calls, enqueue = _recorder()

    await sweep_lost_jobs(now=_later(), enqueue=enqueue, live_ids=_nothing_in_the_queue)

    # A **fresh** arq id: the lost message's `arq:job:<id>:1` key can outlive it, and arq refuses
    # to enqueue an id that already exists (`job_key_prefix`/`result_key_prefix`).
    assert _own_calls(calls, job.id) == [(job.id, 2)]

    row = await _row(job.id)
    assert row is not None
    assert row.status == "queued"
    assert row.attempt == 1  # one start spent
    assert row.error is None

    events = await _events(job.id)
    assert events[-1].step == "queued"
    assert events[-1].status == "info"
    assert "requeued" in events[-1].message
    assert events[-1].payload["attempt"] == 2

    # The job is runnable again — the row was not left in a state only a lost message explains.
    await process_job(job.id, handler=_stub_handler)
    row = await _row(job.id)
    assert row is not None
    assert row.status == "done"


async def test_a_job_that_is_in_the_queue_is_never_touched(job) -> None:
    """The queue is the authority: a live message means no second delivery (double spend)."""
    calls, enqueue = _recorder()

    async def in_queue() -> set[uuid.UUID]:
        return {job.id}

    await sweep_lost_jobs(now=_later(), enqueue=enqueue, live_ids=in_queue)

    assert _own_calls(calls, job.id) == []
    row = await _row(job.id)
    assert row is not None
    assert row.status == "queued"
    assert row.attempt == 0
    assert await _events(job.id) == []


async def test_a_running_job_is_never_touched(job) -> None:
    await _set(
        job.id,
        status="running",
        step="extract_profile",
        progress_pct=35,
        attempt=1,
        lease_until=datetime.now(UTC) + timedelta(seconds=60),
    )
    calls, enqueue = _recorder()

    await sweep_lost_jobs(now=_later(), enqueue=enqueue, live_ids=_nothing_in_the_queue)

    assert _own_calls(calls, job.id) == []
    row = await _row(job.id)
    assert row is not None
    assert row.status == "running"
    assert row.attempt == 1


async def test_a_young_queued_row_is_left_alone(job) -> None:
    """The creation → enqueue and arq-pop → `running` windows are milliseconds, not losses."""
    calls, enqueue = _recorder()

    await sweep_lost_jobs(enqueue=enqueue, live_ids=_nothing_in_the_queue)

    assert _own_calls(calls, job.id) == []
    row = await _row(job.id)
    assert row is not None
    assert row.status == "queued"
    assert row.attempt == 0
    assert await _events(job.id) == []


async def test_a_lost_job_without_budget_ends_failed_with_the_fixed_sentence(job) -> None:
    await _set(job.id, attempt=get_settings().job_max_attempts - 1)
    calls, enqueue = _recorder()

    await sweep_lost_jobs(now=_later(), enqueue=enqueue, live_ids=_nothing_in_the_queue)

    # No budget: it says so instead of spending another start.
    assert _own_calls(calls, job.id) == []

    row = await _row(job.id)
    assert row is not None
    assert row.status == "failed"
    assert row.step == "failed"
    assert row.progress_pct == 100
    assert row.finished_at is not None
    assert row.error == QUEUE_LOST_REASON
    assert QUEUE_LOST_REASON == "The analysis could not start because the queue lost the job."

    events = await _events(job.id)
    assert events[-1].step == "failed"
    assert events[-1].status == "failed"
    assert events[-1].message == QUEUE_LOST_REASON
    assert events[-1].payload["error_class"] == "QueueLost"
    assert MARKER not in _serialized(events)


async def test_a_lost_job_whose_requeue_fails_ends_failed(job, caplog) -> None:
    """A queue that refuses the message ends the job — a sentence, and a log without secrets."""

    async def broken_enqueue(job_id, *, attempt: int = 1) -> bool:
        raise RuntimeError("redis://user:secret-marker@redis:6379/0")

    with caplog.at_level(logging.WARNING, logger="app.queue.lease"):
        await sweep_lost_jobs(now=_later(), enqueue=broken_enqueue, live_ids=_nothing_in_the_queue)

    row = await _row(job.id)
    assert row is not None
    assert row.status == "failed"
    assert row.error == QUEUE_LOST_REASON
    assert row.attempt == 1  # the start was spent before the enqueue was attempted

    events = await _events(job.id)
    assert events[-1].message == QUEUE_LOST_REASON
    assert "secret-marker" not in _serialized(events)

    # The line the operator reads names the job and the error CLASS, never the message.
    records = [
        record
        for record in caplog.records
        if record.name == "app.queue.lease"
        and record.getMessage().startswith("lost_job_requeue_failed")
    ]
    assert records, "the failed re-enqueue was not logged"
    line = logging.Formatter("%(message)s").format(records[0])
    assert line == f"lost_job_requeue_failed job={job.id} error_class=RuntimeError"
    assert "secret-marker" not in line


async def test_arq_refusing_the_id_ends_the_job(job) -> None:
    """arq returns None when the id already exists: that job cannot be started under that id."""

    async def already_there(job_id, *, attempt: int = 1) -> bool:
        return False

    handled = await sweep_lost_jobs(
        now=_later(), enqueue=already_there, live_ids=_nothing_in_the_queue
    )

    assert handled >= 1
    row = await _row(job.id)
    assert row is not None
    assert row.status == "failed"
    assert row.error == QUEUE_LOST_REASON
    assert (await _events(job.id))[-1].payload["error_class"] == "QueueLost"


async def test_an_unreadable_queue_fails_nothing(job) -> None:
    """If Redis cannot be read, a live message cannot be told from a lost one: wait, do not fail."""
    calls, enqueue = _recorder()

    async def broken_live_ids() -> set[uuid.UUID]:
        raise RuntimeError("redis is down")

    handled = await sweep_lost_jobs(now=_later(), enqueue=enqueue, live_ids=broken_live_ids)

    assert handled == 0
    assert calls == []
    row = await _row(job.id)
    assert row is not None
    assert row.status == "queued"
    assert row.error is None
    assert await _events(job.id) == []


async def test_the_cron_runs_both_passes(job) -> None:
    """One cron tick repairs a crashed worker's job and a lost queue message, and counts both."""
    moment = _later()
    expired = job
    await _set(
        expired.id,
        status="running",
        step="starting",
        attempt=1,
        lease_until=datetime.now(UTC) - timedelta(seconds=60),
    )
    other = Job(
        id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        status="queued",
        step="queued",
        progress_pct=0,
        prompt_versions={},
        attempt=0,
    )
    async with async_session_factory() as db:
        db.add(other)
        await db.commit()

    calls, enqueue = _recorder()

    async def live() -> set[uuid.UUID]:
        # The fake enqueue puts nothing in Redis; the job it just requeued is "delivered".
        return {expired.id}

    try:
        handled = await sweep_jobs(now=moment, enqueue=enqueue, live_ids=live)

        assert handled >= 2  # both passes ran and counted
        assert (expired.id, 2) in calls
        assert (other.id, 2) in calls
        assert (await _row(expired.id)).status == "queued"
        assert (await _row(other.id)).status == "queued"
    finally:
        async with async_session_factory() as db:
            await db.execute(delete(JobEvent).where(JobEvent.job_id == other.id))
            await db.execute(delete(Job).where(Job.id == other.id))
            await db.commit()


async def test_the_queue_membership_reads_the_arq_queue(monkeypatch) -> None:
    """One read of the queue, and only the ids this code wrote are recognised as live."""
    first, second = uuid.uuid4(), uuid.uuid4()
    seen: dict[str, object] = {}

    class FakeRedis:
        async def zrange(self, key, start, end):
            seen["call"] = (key, start, end)
            return [f"{first}:1", str(second), "arq:not-one-of-ours"]

        async def aclose(self) -> None:
            seen["closed"] = True

    monkeypatch.setattr(jobs_module, "redis_client", lambda: FakeRedis())

    ids = await live_job_ids()

    assert seen["call"] == ("arq:queue", 0, -1)
    assert ids == {first, second}
    assert seen["closed"] is True


async def test_the_status_endpoint_says_the_queue_lost_the_job(client, job) -> None:
    """The shape the api relays: `failed` + the fixed sentence, so the page can show it."""
    await _set(job.id, attempt=get_settings().job_max_attempts - 1)
    _, enqueue = _recorder()
    await sweep_lost_jobs(now=_later(), enqueue=enqueue, live_ids=_nothing_in_the_queue)

    response = await client.get(f"/internal/jobs/{job.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["step"] == "failed"
    assert body["progress_pct"] == 100
    assert body["error"] == QUEUE_LOST_REASON
