"""arq entrypoint — a **separate process** from the FastAPI app.

    arq app.worker.WorkerSettings

It needs Redis up; arq exits loudly when it cannot connect. Jobs are never processed inside a
request (`AD-002` keeps the api service out of this module).
"""

import logging
import uuid

from arq import cron

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.queue.lease import sweep_jobs
from app.queue.processor import process_job
from app.queue.redis import arq_redis_settings


async def install_logging(ctx: dict[str, object]) -> None:
    """Install the project's JSON formatter — the worker is its **own** process (T-051).

    arq's default formatter prints `record.getMessage()` and drops every allow-listed extra, so a
    failed job reached the log as the single word `analysis_failed`: no job id, no step, no error
    class. The message carries the facts too (so no formatter can hide them); this is what makes the
    line structured, greppable and consistent with the api service's logs.
    """
    configure_logging(get_settings().log_level)
    # arq prints its own trace through its own handler; keep it there. Without this every arq line
    # is printed twice (once by arq, once by our JSON handler).
    logging.getLogger("arq").propagate = False


async def run_job(ctx: dict[str, object], job_id: str) -> None:
    await process_job(uuid.UUID(job_id))


async def sweep(ctx: dict[str, object]) -> int:
    """Both passes: a crashed worker's lease, and a job whose queue message is gone (T-052)."""
    return await sweep_jobs()


class WorkerSettings:
    # arq 0.28 takes ONE coroutine here (it calls `await self.on_startup(self.ctx)`), not a list.
    on_startup = install_logging
    functions = [run_job]
    cron_jobs = [cron(sweep, second={0, 30})]
    redis_settings = arq_redis_settings()
    max_jobs = 4
    job_timeout = 900
