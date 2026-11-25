"""The `llm_calls` ledger — one row per provider call — and the scan's PII-free counters.

Neither record holds user content: the ledger has tokens, cost and a step name, and the scan's
diagnostics are **counts and ratios only** (T-070). The match table is read here, never stored.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LLMCall, ScanDiagnostics

if TYPE_CHECKING:
    # Import-time only: `llm.caller` imports this module, and the matching package reaches back to
    # it through `analysis` — a runtime import here is a circular import at worker boot.
    from app.matching.models import MatchTable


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


@dataclass(frozen=True)
class ScanCounts:
    """The numerators and denominators of the three rates, from **one** match table.

    - `requirements` is the table's own count (`matched + missing + requirement-side unmapped`) —
      the same denominator the report states.
    - `catalogue_hits` counts the requirement rows the catalogue itself could name. A `wording`
      row is deliberately **not** one: it was placed by the JD's own words (T-065), which is the
      workaround for a catalogue miss, not a hit.
    - `matched` counts the rows the profile satisfied; `ambiguous` counts the matched rows whose
      profile span the triage had to judge (T-066).
    - `tokens` / `unmatched_tokens` are the **profile** side: a token here is a skill term the
      document yielded (a skill listed twice is one term — T-031's rule), and a token is unmatched
      when the catalogue could not name it. It is a document term, **not** a model token.
    """

    requirements: int
    catalogue_hits: int
    matched: int
    ambiguous: int
    tokens: int
    unmatched_tokens: int


def scan_counts(table: "MatchTable") -> ScanCounts:
    """Count the table's outcomes. No text leaves this function — only integers do."""
    catalogue_hits = sum(
        1 for row in (*table.matched, *table.missing) if row.matched_by != "wording"
    )
    ambiguous = sum(
        1
        for row in table.matched
        if row.profile_evidence is not None and row.profile_evidence.judgement is not None
    )

    profile_terms = {
        row.profile_skill.casefold() for row in table.matched if row.profile_skill is not None
    }
    profile_terms |= {row.skill.casefold() for row in table.excess}
    unmatched_terms = {row.text.casefold() for row in table.unmapped if row.side == "profile"}
    profile_terms |= unmatched_terms

    return ScanCounts(
        requirements=table.requirement_count,
        catalogue_hits=catalogue_hits,
        matched=len(table.matched),
        ambiguous=ambiguous,
        tokens=len(profile_terms),
        unmatched_tokens=len(unmatched_terms),
    )


async def record_scan_diagnostics(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    table: "MatchTable",
    created_at: datetime | None = None,
) -> ScanDiagnostics:
    """Write one PII-free diagnostics row and commit immediately.

    The table is the input because it is where a resolution **failure** is visible: a requirement
    the catalogue missed and a profile term it could not name both leave the table with a count.
    The row keeps the counts, never the terms — no requirement text, no skill name, no span, no
    document. `created_at` is injectable so a backfill and a test can place a row in a window.
    """
    counts = scan_counts(table)
    row = ScanDiagnostics(
        job_id=job_id,
        created_at=created_at or datetime.now(UTC),
        requirements=counts.requirements,
        catalogue_hits=counts.catalogue_hits,
        matched=counts.matched,
        ambiguous=counts.ambiguous,
        tokens=counts.tokens,
        unmatched_tokens=counts.unmatched_tokens,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row
