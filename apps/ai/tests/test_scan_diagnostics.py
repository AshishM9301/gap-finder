"""T-070: the scan's diagnostics — counts only, computed from the match table, summed per window.

The writer is not wired into the pipeline yet (the switchover is a later task), so the table holds
only what these tests put in it. The cleaning fixture relies on that: a clean slate is what makes
the aggregate's exact rates assertable. If a later task starts writing in production, this test
must scope its query by job id before it can run against a DB with real rows.
"""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import delete
from sqlalchemy import inspect as sa_inspect

from app.db.models import ScanDiagnostics
from app.db.session import async_session_factory
from app.main import app
from app.matching.models import ExcessSkill, MatchTable, RequirementRow, UnmappedText
from app.observability.usage import ScanCounts, record_scan_diagnostics, scan_counts
from app.schemas.profile import Evidence, Judgement

#: Fixed ids: a re-run can always find and remove the rows an earlier run left behind.
JOB_IDS = (
    uuid.UUID("00000000-0000-4000-8000-000000000070"),
    uuid.UUID("00000000-0000-4000-8000-000000000071"),
)


def evidence(start: int, end: int, *, judged: bool = False) -> Evidence:
    return Evidence(
        artifact="parsed-text.json",
        span=f"chars {start}-{end}",
        char_start=start,
        char_end=end,
        page=1,
        judgement=Judgement(strength="evidenced", trigger="negation") if judged else None,
    )


def requirement(
    name: str,
    *,
    status: str = "matched",
    matched_by: str = "exact",
    required: bool = True,
    judged: bool = False,
) -> RequirementRow:
    satisfied = status == "matched"
    return RequirementRow(
        requirement=name,
        status=status,
        canonical=name.casefold().replace(" ", "-"),
        display_name=name,
        required=required,
        matched_by=matched_by,
        alias=None,
        jd_evidence=evidence(0, 10),
        profile_skill=name if satisfied else None,
        profile_evidence=evidence(20, 30, judged=judged) if satisfied else None,
        profile_matched_by=matched_by if satisfied else None,
    )


def table() -> MatchTable:
    """Five requirements, five profile terms: every denominator and numerator is distinct."""
    return MatchTable(
        matched=[
            requirement("Python"),
            requirement("Kubernetes", matched_by="alias", judged=True),
            requirement("Distributed systems", matched_by="wording"),
        ],
        missing=[requirement("Go", status="missing")],
        unmapped=[
            UnmappedText(
                side="requirement",
                text="Stakeholder management",
                evidence=evidence(40, 50),
            ),
            UnmappedText(side="profile", text="Elixir", evidence=evidence(60, 70)),
        ],
        excess=[
            ExcessSkill(
                skill="Rust",
                canonical="rust",
                display_name="Rust",
                matched_by="exact",
                evidence=evidence(80, 90),
            )
        ],
        catalogue_rows=350,
    )


def test_the_counts_are_the_tables_own_numbers() -> None:
    counts = scan_counts(table())

    assert counts == ScanCounts(
        requirements=5,  # 3 matched + 1 missing + 1 requirement-side unmapped
        catalogue_hits=3,  # Python, Kubernetes and Go; the wording row is not a hit
        matched=3,
        ambiguous=1,  # only the judged span
        tokens=5,  # Python, Kubernetes, Distributed systems, Rust, Elixir
        unmatched_tokens=1,  # Elixir is outside the catalogue
    )


def test_a_wording_row_hides_in_neither_rate() -> None:
    counts = scan_counts(
        MatchTable(
            matched=[requirement("Quantum weaving", matched_by="wording")],
            catalogue_rows=350,
        )
    )

    # The requirement exists, but the catalogue did not place it — the hit rate says so.
    assert counts.requirements == 1
    assert counts.catalogue_hits == 0


def test_the_row_has_no_column_that_could_hold_text() -> None:
    kinds = {type(column.type).__name__ for column in sa_inspect(ScanDiagnostics).columns}

    assert kinds <= {"BigInteger", "Uuid", "DateTime", "Integer"}


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.fixture
async def clean(migrated_schema: None) -> AsyncIterator[None]:
    async with async_session_factory() as db:
        await db.execute(delete(ScanDiagnostics))
        await db.commit()
    yield


async def test_the_writer_stores_the_counts(clean: None) -> None:
    async with async_session_factory() as db:
        stored = await record_scan_diagnostics(db, job_id=JOB_IDS[0], table=table())

    assert stored.job_id == JOB_IDS[0]
    assert (
        stored.requirements,
        stored.catalogue_hits,
        stored.matched,
        stored.ambiguous,
        stored.tokens,
        stored.unmatched_tokens,
    ) == (5, 3, 3, 1, 5, 1)


async def test_the_endpoint_aggregates_the_window(clean: None, client: httpx.AsyncClient) -> None:
    now = datetime.now(UTC)
    async with async_session_factory() as db:
        await record_scan_diagnostics(db, job_id=JOB_IDS[0], table=table())
        # Outside the default 24 h window, inside the 11-day one.
        await record_scan_diagnostics(
            db, job_id=JOB_IDS[1], table=table(), created_at=now - timedelta(days=10)
        )

    scan = (await client.get("/admin/usage")).json()["scan"]

    assert scan["scans"] == 1
    assert scan["requirements"] == 5
    assert scan["catalogue_hits"] == 3
    assert scan["matched"] == 3
    assert scan["ambiguous"] == 1
    assert scan["tokens"] == 5
    assert scan["unmatched_tokens"] == 1
    assert scan["catalogue_hit_rate"] == pytest.approx(0.6)
    assert scan["ambiguity_rate"] == pytest.approx(0.3333, abs=1e-4)
    assert scan["unmatched_token_rate"] == pytest.approx(0.2)

    wide = (
        await client.get("/admin/usage", params={"since": (now - timedelta(days=11)).isoformat()})
    ).json()["scan"]

    assert wide["scans"] == 2
    assert wide["requirements"] == 10
    assert wide["catalogue_hit_rate"] == pytest.approx(0.6)


async def test_an_empty_window_reports_none_not_zero(
    clean: None, client: httpx.AsyncClient
) -> None:
    future = (datetime.now(UTC) + timedelta(hours=1)).isoformat()

    scan = (await client.get("/admin/usage", params={"since": future})).json()["scan"]

    assert scan == {
        "scans": 0,
        "requirements": 0,
        "catalogue_hits": 0,
        "matched": 0,
        "ambiguous": 0,
        "tokens": 0,
        "unmatched_tokens": 0,
        "catalogue_hit_rate": None,
        "ambiguity_rate": None,
        "unmatched_token_rate": None,
    }


async def test_the_response_carries_no_term_from_the_table(
    clean: None, client: httpx.AsyncClient
) -> None:
    async with async_session_factory() as db:
        await record_scan_diagnostics(db, job_id=JOB_IDS[0], table=table())

    text = (await client.get("/admin/usage")).text

    for marker in (
        "Python",
        "Kubernetes",
        "Distributed",
        "Stakeholder",
        "Elixir",
        "Rust",
        "parsed-text.json",
    ):
        assert marker not in text
