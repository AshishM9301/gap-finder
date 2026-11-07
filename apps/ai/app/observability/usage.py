"""The `llm_calls` ledger: one row per provider call. Never user content, never a key."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LLMCall


async def record_llm_call(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    task_id: uuid.UUID | None,
    step: str,
    role: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cost_usd: Decimal,
    latency_ms: int,
    ok: bool,
    error: str | None,
) -> LLMCall:
    """Insert one row and commit immediately, so a later failure cannot erase the record.

    `role` must be the database vocabulary (`manager` | `worker` | `judge`); `error` is the
    exception **class name**, never its message (a message can embed the key or the request URL).
    """
    row = LLMCall(
        job_id=job_id,
        task_id=task_id,
        step=step,
        role=role,
        provider=provider,
        model=model,
        input_tokens=int(input_tokens),
        output_tokens=int(output_tokens),
        cost_usd=cost_usd,
        latency_ms=max(0, int(latency_ms)),
        ok=ok,
        error=error,
        created_at=datetime.now(UTC),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row
