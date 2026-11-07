import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.cost import estimate_cost
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.llm.budget import CallBudget, ModelBudgetExceeded
from app.llm.caller import call_model
from app.llm.registry import Role


class FakeModel:
    def __init__(
        self,
        model_name: str,
        *,
        error: Exception | None = None,
        usage: tuple[int, int] = (10, 5),
    ) -> None:
        self.model_name = model_name
        self.error = error
        self.calls: list[list[object]] = []
        self._usage = usage

    async def ainvoke(self, input: object, **_: object) -> AIMessage:
        self.calls.append(list(input))  # type: ignore[arg-type]
        if self.error is not None:
            raise self.error
        return AIMessage(
            content="ok",
            usage_metadata={
                "input_tokens": self._usage[0],
                "output_tokens": self._usage[1],
                "total_tokens": sum(self._usage),
            },
        )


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
        result = await db.scalars(
            select(LLMCall).where(LLMCall.job_id == job_id).order_by(LLMCall.id)
        )
        return list(result)


def _factory(model: FakeModel):
    def factory(_: Role) -> FakeModel:
        return model

    return factory


async def test_one_call_writes_exactly_one_row(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = FakeModel("fake-primary")

    result = await call_model(
        db,
        job_id=job_id,
        role="worker",
        messages="Summarise this.",
        step="extract_profile",
        client_factory=_factory(model),
    )

    assert result.content == "ok"
    rows = await _rows(job_id)
    assert len(rows) == 1
    row = rows[0]
    assert row.role == "worker"
    assert row.provider == "deepseek"
    assert row.model == "fake-primary"
    assert row.input_tokens == 10
    assert row.output_tokens == 5
    assert row.cost_usd == Decimal("0")
    assert row.ok is True
    assert row.error is None
    assert row.step == "extract_profile"


async def test_a_failed_call_records_the_error_class_never_the_message(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = FakeModel("fake-primary", error=RuntimeError("sk-secret-key leaked here"))

    with pytest.raises(RuntimeError):
        await call_model(
            db,
            job_id=job_id,
            role="worker",
            messages="hello",
            step="extract_profile",
            client_factory=_factory(model),
        )

    rows = await _rows(job_id)
    assert len(rows) == 1
    row = rows[0]
    assert row.ok is False
    assert row.error == "RuntimeError"
    assert "sk-secret" not in (row.error or "")
    assert "leaked" not in (row.error or "")


def test_the_price_table_handles_unknown_prices() -> None:
    priced = Settings(
        ai_manager_input_cost_per_mtok=3,
        ai_manager_output_cost_per_mtok=7,
    )
    assert estimate_cost("manager", 1_000_000, 2_000_000, priced) == Decimal("17.000000")

    unknown = Settings(ai_manager_input_cost_per_mtok=0, ai_manager_output_cost_per_mtok=0)
    assert estimate_cost("manager", 1_000_000, 1_000_000, unknown) == Decimal("0")


async def test_pii_is_redacted_before_the_provider_sees_it(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = FakeModel("fake-primary")

    await call_model(
        db,
        job_id=job_id,
        role="worker",
        messages="Hi Jane Doe <jane@example.com>, please review my resume.",
        step="extract_profile",
        redact_names=["Jane Doe"],
        client_factory=_factory(model),
    )

    sent = str(model.calls[0])
    assert "jane@example.com" not in sent
    assert "Jane Doe" not in sent
    assert "[REDACTED_EMAIL]" in sent
    assert "[REDACTED_NAME]" in sent


async def test_the_model_call_budget_stops_the_run(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = FakeModel("fake-primary")
    budget = CallBudget(max_model_calls=1)

    await call_model(
        db,
        job_id=job_id,
        role="worker",
        messages="first",
        step="extract_profile",
        budget=budget,
        client_factory=_factory(model),
    )
    with pytest.raises(ModelBudgetExceeded):
        await call_model(
            db,
            job_id=job_id,
            role="worker",
            messages="second",
            step="extract_profile",
            budget=budget,
            client_factory=_factory(model),
        )

    assert len(model.calls) == 1
    rows = await _rows(job_id)
    assert len(rows) == 2
    assert rows[-1].ok is False
    assert rows[-1].error == "ModelBudgetExceeded"


async def test_a_failing_primary_falls_back_and_records_the_fallback_model(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    primary = FakeModel("fake-primary", error=TimeoutError("primary down"))
    fallback = FakeModel("fake-fast")

    def factory(role: Role) -> FakeModel:
        return fallback if role == "worker_fast" else primary

    result = await call_model(
        db,
        job_id=job_id,
        role="worker",
        messages="hello",
        step="extract_profile",
        fallback_role="worker_fast",
        client_factory=factory,
    )

    assert result.content == "ok"
    assert len(primary.calls) == 1
    assert len(fallback.calls) == 1

    rows = await _rows(job_id)
    assert len(rows) == 1
    assert rows[0].model == "fake-fast"
    assert rows[0].role == "worker"
    assert rows[0].ok is True


async def test_a_failing_fallback_records_the_failure(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    primary = FakeModel("fake-primary", error=TimeoutError("primary down"))
    fallback = FakeModel("fake-fast", error=RuntimeError("fallback down"))

    def factory(role: Role) -> FakeModel:
        return fallback if role == "worker_fast" else primary

    with pytest.raises(RuntimeError):
        await call_model(
            db,
            job_id=job_id,
            role="worker",
            messages="hello",
            step="extract_profile",
            fallback_role="worker_fast",
            client_factory=factory,
        )

    rows = await _rows(job_id)
    assert len(rows) == 1
    assert rows[0].model == "fake-fast"
    assert rows[0].ok is False
    assert rows[0].error == "RuntimeError"


@pytest.mark.skipif(
    not get_settings().ai_manager_api_key,
    reason="no MiniMax key in the environment",
)
async def test_live_minimax_call_is_recorded(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    result = await call_model(
        db,
        job_id=job_id,
        role="manager",
        messages="Reply with the single word: ok",
        step="live_check",
    )
    assert result.content
    rows = await _rows(job_id)
    assert rows[-1].ok is True
    assert rows[-1].provider == "minimax"


@pytest.mark.skipif(
    not get_settings().ai_worker_api_key,
    reason="no DeepSeek key in the environment",
)
async def test_live_deepseek_call_is_recorded(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    result = await call_model(
        db,
        job_id=job_id,
        role="worker_fast",
        messages="Reply with the single word: ok",
        step="live_check",
    )
    assert result.content
    rows = await _rows(job_id)
    assert rows[-1].ok is True
    assert rows[-1].provider == "deepseek"
