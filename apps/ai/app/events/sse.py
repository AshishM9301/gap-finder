"""SSE frames over the durable events + the live Redis channel.

The browser-facing stream (T-029) proxies this. Frames use `id: <seq>` as the resume cursor; a
reconnecting client passes `?after=<seq>`. The stream closes when the job reaches a terminal state.
"""

import json
import uuid
from collections.abc import AsyncIterator

from redis.asyncio import Redis
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.events.publisher import job_channel
from app.queue.models import Job, JobEvent


def sse_frame(event: dict[str, object]) -> str:
    seq = event.get("seq")
    status = str(event.get("status", ""))
    step = str(event.get("step", ""))
    name = "error" if status == "failed" else "done" if step == "done" else "progress"
    return f"id: {seq}\nevent: {name}\ndata: {json.dumps(event)}\n\n"


def keepalive_frame() -> str:
    return "event: keepalive\ndata: {}\n\n"


def _is_terminal_event(event: dict[str, object]) -> bool:
    return event.get("status") == "failed" or event.get("step") == "done"


async def _job_is_terminal(job_id: uuid.UUID) -> bool:
    async with async_session_factory() as db:
        status = await db.scalar(select(Job.status).where(Job.id == job_id))
    return status in {"done", "failed", "cancelled"}


async def event_stream(
    job_id: uuid.UUID,
    *,
    after: int = 0,
    keepalive_seconds: float | None = None,
) -> AsyncIterator[str]:
    keepalive = keepalive_seconds or get_settings().sse_keepalive_seconds
    redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    pubsub = redis.pubsub()
    last_seq = after
    closed_by_catchup = False

    try:
        # Subscribe first, then catch up: nothing published between the two is lost.
        await pubsub.subscribe(job_channel(job_id))

        async with async_session_factory() as db:
            rows = await db.scalars(
                select(JobEvent)
                .where(JobEvent.job_id == job_id, JobEvent.seq > after)
                .order_by(JobEvent.seq)
            )
            for event in rows:
                payload = {
                    "job_id": str(event.job_id),
                    "seq": event.seq,
                    "step": event.step,
                    "status": event.status,
                    "message": event.message,
                    "payload": event.payload or {},
                }
                last_seq = event.seq
                yield sse_frame(payload)
                if _is_terminal_event(payload):
                    closed_by_catchup = True
                    break

        if closed_by_catchup or await _job_is_terminal(job_id):
            return

        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=keepalive)
            if message is None:
                if await _job_is_terminal(job_id):
                    return
                yield keepalive_frame()
                continue

            try:
                event = json.loads(message["data"])
            except (TypeError, ValueError):
                continue

            seq = int(event.get("seq", 0))
            if seq <= last_seq:
                continue
            last_seq = seq
            yield sse_frame(event)
            if _is_terminal_event(event):
                return
    finally:
        try:
            await pubsub.unsubscribe(job_channel(job_id))
            await pubsub.aclose()
        finally:
            await redis.aclose()
