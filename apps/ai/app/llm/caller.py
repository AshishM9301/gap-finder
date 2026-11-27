"""The calling layer: redact input → spend budget → invoke → record one `llm_calls` row.

Every call goes through here. The input is redacted before it reaches a provider, a failing primary
model can fall back to the cheap role, and the ledger gets exactly one row per logical call —
success or failure. Neither the key nor user content ever enters a row or a log line.
"""

from collections.abc import Callable, Sequence
from decimal import Decimal
from time import perf_counter
from typing import Any, Literal, Protocol
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.cost import estimate_cost
from app.llm.budget import CallBudget, ModelBudgetExceeded
from app.llm.pii import redact_messages
from app.llm.registry import Role, is_local_endpoint, model_for
from app.observability.usage import record_llm_call

MessageInput = str | Sequence[BaseMessage] | Sequence[dict[str, Any]]


class ChatModel(Protocol):
    model_name: str

    async def ainvoke(self, input: Any, **kwargs: Any) -> AIMessage: ...


def chat_model_for(role: Role) -> ChatModel:
    """The production factory. Tests pass their own through `client_factory`."""
    return model_for(role)


RowRole = Literal["manager", "worker", "judge"]


def provider_for(role: Role) -> str:
    if role in ("manager", "manager_fast"):
        return "minimax"
    if role == "judge" and get_settings().judge_is_configured:
        return "custom"
    return "deepseek"


def provider_of(model: ChatModel | None, role: Role) -> str:
    """The provider actually called, not a role-based guess (T-082).

    A fake or injected model has no `base_url`, so the ledger keeps its documented role-based
    provider. A real local endpoint is recorded as `local` — never as MiniMax or DeepSeek.
    """
    base_url = str(getattr(model, "base_url", "") or "") if model is not None else ""
    if base_url and is_local_endpoint(base_url):
        return "local"
    return provider_for(role)


def row_role(role: Role) -> RowRole:
    """`llm_calls.role` is the database vocabulary: manager | worker | judge.

    `manager_fast` is a **manager** call: it is the cheap MiniMax, not a worker, and the price
    table keys on the ledger's role (`AD-008`).
    """
    if role in ("manager", "manager_fast"):
        return "manager"
    if role == "judge":
        return "judge"
    return "worker"


def _prepare(messages: MessageInput, names: Sequence[str]) -> list[Any]:
    if isinstance(messages, str):
        return redact_messages([HumanMessage(content=messages)], names)
    return redact_messages(list(messages), names)


def _tokens(message: AIMessage) -> tuple[int, int]:
    usage = getattr(message, "usage_metadata", None) or {}
    input_tokens = int(usage.get("input_tokens") or 0)
    output_tokens = int(usage.get("output_tokens") or 0)

    if input_tokens == 0 and output_tokens == 0:
        metadata = getattr(message, "response_metadata", None) or {}
        token_usage = metadata.get("token_usage") or {}
        input_tokens = int(token_usage.get("prompt_tokens") or 0)
        output_tokens = int(token_usage.get("completion_tokens") or 0)

    return input_tokens, output_tokens


def _model_name(model: ChatModel | None, factory: Callable[[Role], ChatModel], role: Role) -> str:
    if model is not None:
        return str(getattr(model, "model_name", "unknown"))
    try:
        return str(factory(role).model_name)
    except Exception:
        return "unknown"


async def _record_failure(
    db: AsyncSession,
    *,
    job_id: UUID,
    task_id: UUID | None,
    step: str,
    role: Role,
    model: ChatModel | None,
    error: Exception,
    started: float,
    factory: Callable[[Role], ChatModel],
) -> None:
    await record_llm_call(
        db,
        job_id=job_id,
        task_id=task_id,
        step=step,
        role=row_role(role),
        provider=provider_of(model, role),
        model=_model_name(model, factory, role),
        input_tokens=0,
        output_tokens=0,
        cost_usd=Decimal("0"),
        latency_ms=int((perf_counter() - started) * 1000),
        ok=False,
        # The class only. A provider message can embed the key or the request URL.
        error=type(error).__name__,
    )


async def call_model(
    db: AsyncSession,
    *,
    job_id: UUID,
    role: Role,
    messages: MessageInput,
    step: str,
    task_id: UUID | None = None,
    budget: CallBudget | None = None,
    fallback_role: Role | None = None,
    redact_names: Sequence[str] = (),
    client_factory: Callable[[Role], ChatModel] | None = None,
) -> AIMessage:
    """Redact, budget-check, invoke, record. Returns the primary/fallback AI message."""
    factory = client_factory or chat_model_for
    prepared = _prepare(messages, redact_names)
    started = perf_counter()

    if budget is not None:
        try:
            budget.spend_model_call()
        except ModelBudgetExceeded as error:
            await _record_failure(
                db,
                job_id=job_id,
                task_id=task_id,
                step=step,
                role=role,
                model=None,
                error=error,
                started=started,
                factory=factory,
            )
            raise

    model: ChatModel | None = None
    active_role: Role = role
    try:
        model = factory(role)
        result = await model.ainvoke(prepared)
    except Exception as primary_error:
        if fallback_role is None:
            await _record_failure(
                db,
                job_id=job_id,
                task_id=task_id,
                step=step,
                role=role,
                model=model,
                error=primary_error,
                started=started,
                factory=factory,
            )
            raise

        active_role = fallback_role
        try:
            model = factory(fallback_role)
            result = await model.ainvoke(prepared)
        except Exception as fallback_error:
            await _record_failure(
                db,
                job_id=job_id,
                task_id=task_id,
                step=step,
                role=fallback_role,
                model=model,
                error=fallback_error,
                started=started,
                factory=factory,
            )
            raise

    input_tokens, output_tokens = _tokens(result)
    await record_llm_call(
        db,
        job_id=job_id,
        task_id=task_id,
        step=step,
        role=row_role(active_role),
        provider=provider_of(model, active_role),
        model=_model_name(model, factory, active_role),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=estimate_cost(row_role(active_role), input_tokens, output_tokens),
        latency_ms=int((perf_counter() - started) * 1000),
        ok=True,
        error=None,
    )
    return result
