"""arq entrypoint — a **separate process** from the FastAPI app.

    arq app.worker.WorkerSettings

It needs Redis up; arq exits loudly when it cannot connect. Jobs are never processed inside a
request (`AD-002` keeps the api service out of this module).
"""

import uuid

from arq import cron

from app.queue.lease import sweep_expired_leases
from app.queue.processor import process_job
from app.queue.redis import arq_redis_settings


async def run_job(ctx: dict[str, object], job_id: str) -> None:
    await process_job(uuid.UUID(job_id))


async def sweep_leases(ctx: dict[str, object]) -> int:
    return await sweep_expired_leases()


class WorkerSettings:
    functions = [run_job]
    cron_jobs = [cron(sweep_leases, second={0, 30})]
    redis_settings = arq_redis_settings()
    max_jobs = 4
    job_timeout = 900
