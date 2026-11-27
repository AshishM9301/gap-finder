import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Decision, Task, TaskReport, TaskVerification
from app.db.session import async_session_factory
from app.queue.jobs import create_job
from app.queue.models import Job, JobEvent
from app.queue.processor import drain_late_checks


@pytest.fixture(autouse=True)
def _schema(migrated_schema: None) -> None:
    """Every test needs jobs/job_events (migration 0003)."""


@pytest.fixture(autouse=True)
async def _drain_late_checks() -> AsyncIterator[None]:
    """T-083: the late pass is a task; no test may leave one running into the next test."""
    yield
    await drain_late_checks()


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


@pytest.fixture
async def job() -> AsyncIterator[Job]:
    async with async_session_factory() as session:
        row = await create_job(
            session,
            session_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            jd_text="We need a Python backend engineer.",
        )

    yield row

    async with async_session_factory() as session:
        await session.execute(delete(Decision).where(Decision.job_id == row.id))
        await session.execute(
            delete(TaskVerification).where(
                TaskVerification.task_id.in_(select(Task.id).where(Task.job_id == row.id))
            )
        )
        await session.execute(
            delete(TaskReport).where(
                TaskReport.task_id.in_(select(Task.id).where(Task.job_id == row.id))
            )
        )
        await session.execute(delete(Task).where(Task.job_id == row.id))
        await session.execute(delete(JobEvent).where(JobEvent.job_id == row.id))
        await session.execute(delete(Job).where(Job.id == row.id))
        await session.commit()


@pytest.fixture
async def created_jobs() -> AsyncIterator[list[uuid.UUID]]:
    ids: list[uuid.UUID] = []
    yield ids

    async with async_session_factory() as session:
        for job_id in ids:
            await session.execute(delete(JobEvent).where(JobEvent.job_id == job_id))
            await session.execute(delete(Job).where(Job.id == job_id))
        await session.commit()
