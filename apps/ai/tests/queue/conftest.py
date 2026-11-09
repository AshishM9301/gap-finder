import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.queue.jobs import create_job
from app.queue.models import Job, JobEvent


@pytest.fixture(autouse=True)
def _schema(migrated_schema: None) -> None:
    """Every test needs jobs/job_events (migration 0003)."""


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
