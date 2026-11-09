"""Job creation and enqueueing.

The `POST /internal/jobs` endpoint creates the row (`queued`) and enqueues the **job id**; the
worker is the only writer of the running/finished columns. One writer per column.
"""

import uuid

from arq.connections import create_pool
from sqlalchemy.ext.asyncio import AsyncSession

from app.queue.models import Job
from app.queue.redis import arq_redis_settings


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
