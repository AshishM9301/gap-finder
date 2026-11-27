"""T-082: a local backend needs no key, records what was called, and never weakens redaction."""

import uuid
from collections.abc import AsyncIterator

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.llm.caller import call_model
from app.llm.registry import Role


class _LocalModel:
    model_name = "qwen3-coder-32k:latest"
    base_url = "http://host.docker.internal:11434/v1"

    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.seen: list[list[object]] = []

    async def ainvoke(self, input: object, **_: object) -> AIMessage:
        self.seen.append(list(input))  # type: ignore[arg-type]
        if self.error is not None:
            raise self.error
        return AIMessage(
            content="ok",
            usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        )


def _factory(model: _LocalModel):
    def factory(_: Role) -> _LocalModel:
        return model

    return factory


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


@pytest.fixture
async def job_id() -> AsyncIterator[uuid.UUID]:
    value = uuid.uuid4()
    yield value
    async with async_session_factory() as db:
        await db.execute(delete(LLMCall).where(LLMCall.job_id == value))
        await db.commit()


async def _rows(job_id: uuid.UUID) -> list[LLMCall]:
    async with async_session_factory() as db:
        return list(await db.scalars(select(LLMCall).where(LLMCall.job_id == job_id)))


async def test_a_local_call_records_the_backend_actually_called(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = _LocalModel()

    result = await call_model(
        db,
        job_id=job_id,
        role="manager_fast",
        messages="hello",
        step="narrative",
        client_factory=_factory(model),
    )

    assert result.content == "ok"
    rows = await _rows(job_id)
    assert len(rows) == 1
    assert rows[0].provider == "local"
    assert rows[0].model == "qwen3-coder-32k:latest"
    assert rows[0].role == "manager"  # the database vocabulary has no manager_fast
    assert rows[0].error is None


async def test_a_local_failure_records_only_the_error_class(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = _LocalModel(error=RuntimeError("sk-secret-never-recorded"))

    with pytest.raises(RuntimeError):
        await call_model(
            db,
            job_id=job_id,
            role="worker",
            messages="hello",
            step="narrative",
            client_factory=_factory(model),
        )

    rows = await _rows(job_id)
    assert len(rows) == 1
    assert rows[0].error == "RuntimeError"
    assert "secret" not in (rows[0].error or "")


async def test_redaction_still_runs_before_the_provider(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = _LocalModel()

    await call_model(
        db,
        job_id=job_id,
        role="worker",
        messages="Email alice@example.test about Alice.",
        step="narrative",
        redact_names=["Alice"],
        client_factory=_factory(model),
    )

    sent = str(model.seen[0][0].content)  # type: ignore[union-attr]
    assert "alice@example.test" not in sent
    assert "Alice" not in sent
    assert "[REDACTED_NAME]" in sent
