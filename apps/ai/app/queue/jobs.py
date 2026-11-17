"""Job creation and enqueueing.

The `POST /internal/jobs` endpoint creates the row (`queued`) and enqueues the **job id**; the
worker is the only writer of the running/finished columns. One writer per column.
"""

import uuid

from arq.connections import create_pool
from arq.constants import default_queue_name
from sqlalchemy.ext.asyncio import AsyncSession

from app.queue.models import Job
from app.queue.redis import arq_redis_settings, redis_client


async def create_job(
    db: AsyncSession,
    *,
    session_id: uuid.UUID,
    document_id: uuid.UUID,
    jd_text: str | None = None,
    jd_document_id: uuid.UUID | None = None,
    model_manager: str = "",
    model_worker: str = "",
) -> Job:
    job = Job(
        id=uuid.uuid4(),
        session_id=session_id,
        document_id=document_id,
        jd_document_id=jd_document_id,
        jd_text=jd_text,
        status="queued",
        step="queued",
        progress_pct=0,
        model_manager=model_manager,
        model_worker=model_worker,
        prompt_versions={},
        attempt=0,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


async def enqueue_job(job_id: uuid.UUID, *, attempt: int = 1) -> bool:
    """Enqueue the job id. The `attempt` in the arq job id allows a requeue after a crash."""
    redis = await create_pool(arq_redis_settings())
    try:
        queued = await redis.enqueue_job("run_job", str(job_id), _job_id=f"{job_id}:{attempt}")
        return queued is not None
    finally:
        await redis.aclose()


async def live_job_ids() -> set[uuid.UUID]:
    """The job ids whose arq message is still in the queue — one read, however many rows there are.

    **The queue is the authority** on whether a job can still run (T-052). A `queued` row is not
    evidence of a message: Redis can be restarted, its volume reset, or the message consumed by a
    worker that then died. Only the queue's own membership says a message is there.

    `enqueue_job` names a message `<job_id>:<attempt>`, so the id is the part before the last colon.
    A member this code cannot parse is **not** guessed at: it cannot be one of our jobs, and a false
    "the message is live" is exactly how a job would keep hanging (the defect this guards).
    """
    redis = redis_client()
    try:
        members = await redis.zrange(default_queue_name, 0, -1)
    finally:
        await redis.aclose()
    return {job_id for job_id in map(_member_job_id, members) if job_id is not None}


def _member_job_id(member: str) -> uuid.UUID | None:
    for candidate in (str(member).rpartition(":")[0], str(member)):
        try:
            return uuid.UUID(candidate)
        except ValueError:
            continue
    return None
