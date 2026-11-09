import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.retrieval.models import Chunk


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


@pytest.fixture
async def job_id() -> AsyncIterator[uuid.UUID]:
    value = uuid.uuid4()
    yield value

    async with async_session_factory() as session:
        await session.execute(delete(Chunk).where(Chunk.job_id == value))
        await session.commit()
