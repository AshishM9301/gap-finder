"""Redis pub/sub: the fast path for a live event. The durable copy is the `job_events` row."""

import json
import logging
import uuid

from redis.asyncio import Redis

from app.queue.models import JobEvent

logger = logging.getLogger(__name__)


def job_channel(job_id: uuid.UUID) -> str:
    return f"gapfinder:jobs:{job_id}"


def event_payload(event: JobEvent) -> dict[str, object]:
    """Only safe labels cross the wire — never document text."""
    return {
        "job_id": str(event.job_id),
        "seq": event.seq,
        "step": event.step,
        "status": event.status,
        "message": event.message,
        "payload": event.payload or {},
    }


async def publish_event(redis: Redis, event: JobEvent) -> None:
    try:
        await redis.publish(job_channel(event.job_id), json.dumps(event_payload(event)))
    except Exception:
        # Pub/sub is not durable by design; the row is already committed, so a resuming
        # client catches up with ?after=<seq>. Never log the payload.
        logger.warning("event_publish_failed")
