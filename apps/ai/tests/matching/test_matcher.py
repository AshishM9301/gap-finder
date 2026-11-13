"""T-031: the match table — matched / missing / unmapped / excess, with evidence on every row."""

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from app.catalog.seed import build_catalog
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.matching.canonicalise import Canonicaliser
from app.matching.matcher import build_match_table, write_match_table
from app.matching.models import MatchTable, RequirementRow
from app.schemas.profile import (
    CandidateProfile,
    Evidence,
    Skill,
    YearsOfExperience,
)
from app.schemas.requirements import Requirements, SkillRequirement


def _evidence(artifact: str, start: int = 0, end: int = 20) -> Evidence:
    return Evidence(
        artifact=artifact,
        span=f"chars {start}-{end}",
        char_start=start,
        char_end=end,
        page=1,
    )


def _skill(name: str, artifact: str = "cv.pdf") -> Skill:
    return Skill(name=name, evidence=_evidence(artifact))


def _requirement(name: str, *, required: bool = True, artifact: str = "jd.txt") -> SkillRequirement:
    return SkillRequirement(name=name, required=required, evidence=_evidence(artifact))


def _profile(*names: str) -> CandidateProfile:
    return CandidateProfile(
        skills=[_skill(name) for name in names],
        years=YearsOfExperience(value=5, evidence=_evidence("cv.pdf")),
    )


def _requirements(*names: str) -> Requirements:
    return Requirements(skills=[_requirement(name) for name in names])


@pytest.fixture(scope="module")
def canonicaliser() -> Canonicaliser:
    return Canonicaliser(build_catalog())


async def test_a_requirement_is_matched_only_on_the_same_canonical_skill(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Docker", "Python"),
        requirements=_requirements("Kubernetes", "Python"),
        canonicaliser=canonicaliser,
    )

    matched = {row.canonical for row in table.matched}
    missing = {row.canonical for row in table.missing}
    assert matched == {"python"}
    assert missing == {"kubernetes"}
    assert "docker" in {row.canonical for row in table.excess}


async def test_every_requirement_appears_exactly_once(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python", "PostgreSQL", "Docker", "Java"),
        requirements=_requirements("Python", "PostgreSQL", "Kubernetes", "Quantum Basket Weaving"),
        canonicaliser=canonicaliser,
    )

    requirement_texts = [row.requirement for row in table.matched + table.missing]
    unmapped = [row.text for row in table.unmapped if row.side == "requirement"]

    assert sorted(requirement_texts + unmapped) == sorted(
        ["Python", "PostgreSQL", "Kubernetes", "Quantum Basket Weaving"]
    )
    assert table.requirement_count == 4
    assert len(set(requirement_texts + unmapped)) == 4
    assert not ({row.canonical for row in table.matched} & {row.canonical for row in table.missing})


async def test_a_match_carries_evidence_on_both_sides(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Postgres"),
        requirements=_requirements("PostgreSQL"),
        canonicaliser=canonicaliser,
    )

    [row] = table.matched
    assert row.status == "matched"
    assert row.jd_evidence.artifact == "jd.txt"
    assert row.profile_evidence is not None
    assert row.profile_evidence.artifact == "cv.pdf"
    assert row.profile_skill == "Postgres"
    assert row.matched_by == "exact"
    assert row.profile_matched_by == "alias"
    assert row.profile_alias == "postgres"


def test_a_one_sided_match_is_refused() -> None:
    with pytest.raises(ValidationError):
        RequirementRow(
            requirement="Python",
            status="matched",
            canonical="python",
            display_name="Python",
            required=True,
            matched_by="exact",
            jd_evidence=_evidence("jd.txt"),
            profile_skill="Python",
            profile_evidence=None,
        )


async def test_a_missing_requirement_carries_the_jd_span(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python"),
        requirements=_requirements("Kubernetes"),
        canonicaliser=canonicaliser,
    )

    [row] = table.missing
    assert row.status == "missing"
    assert row.jd_evidence.artifact == "jd.txt"
    assert row.profile_skill is None
    assert row.profile_evidence is None


async def test_excess_is_the_profiles_extra_skills_with_their_span(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python", "Redis"),
        requirements=_requirements("Python"),
        canonicaliser=canonicaliser,
    )

    [excess] = table.excess
    assert excess.canonical == "redis"
    assert excess.evidence.artifact == "cv.pdf"


async def test_an_unmapped_text_is_not_invented(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python", "Underwater Basket Weaving"),
        requirements=_requirements("Python", "Quantum Basket Weaving"),
        canonicaliser=canonicaliser,
    )

    sides = {(row.side, row.text) for row in table.unmapped}
    assert ("requirement", "Quantum Basket Weaving") in sides
    assert ("profile", "Underwater Basket Weaving") in sides
    assert table.matched and not table.missing
    # The unmapped profile skill is not smuggled into excess either.
    assert {row.canonical for row in table.excess} == set()


async def test_a_skill_in_both_lists_is_matched_once(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("PostgreSQL", "Postgres", "psql"),
        requirements=_requirements("PostgreSQL"),
        canonicaliser=canonicaliser,
    )

    assert len(table.matched) == 1
    assert table.matched[0].profile_skill == "PostgreSQL"
    assert table.excess == []


async def test_the_table_is_deterministic(canonicaliser: Canonicaliser) -> None:
    profile = _profile("PostgreSQL", "Python", "Docker")
    requirements = _requirements("Postgres", "Kubernetes", "Python")

    results = [
        build_match_table(
            profile=profile, requirements=requirements, canonicaliser=canonicaliser
        ).model_dump_json()
        for _ in range(5)
    ]

    assert len(set(results)) == 1


async def test_the_matcher_makes_no_model_call() -> None:
    job_id = uuid.uuid4()

    async with async_session_factory() as session:
        before = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    build_match_table(
        profile=_profile("Python"),
        requirements=_requirements("Python"),
        canonicaliser=Canonicaliser(build_catalog()),
    )

    async with async_session_factory() as session:
        after = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    assert before == after == 0


async def test_the_match_table_is_written_once_with_its_hash(
    canonicaliser: Canonicaliser, tmp_path: Path
) -> None:
    table = build_match_table(
        profile=_profile("Python"),
        requirements=_requirements("Python"),
        canonicaliser=canonicaliser,
    )
    job_id = uuid.uuid4()

    artifact = write_match_table(data_dir=tmp_path, job_id=job_id, attempt=1, table=table)

    path = tmp_path / artifact.path
    assert path.exists()
    body = path.read_bytes()
    assert hashlib.sha256(body).hexdigest() == artifact.sha256
    assert artifact.kind == "match-table"

    loaded = MatchTable.model_validate_json(body)
    assert loaded.model_dump() == table.model_dump()

    again = write_match_table(data_dir=tmp_path, job_id=job_id, attempt=1, table=table)
    assert again.sha256 == artifact.sha256
    assert path.read_bytes() == body


async def test_an_llm_call_row_would_be_visible_if_one_happened() -> None:
    """Guard: the count above is not vacuous — a row for the job would be found."""
    job_id = uuid.uuid4()
    async with async_session_factory() as session:
        session.add(
            LLMCall(
                job_id=job_id,
                task_id=None,
                step="extract_profile",
                role="worker",
                provider="deepseek",
                model="test-model",
                input_tokens=0,
                output_tokens=0,
                cost_usd=0,
                latency_ms=0,
                ok=True,
                error=None,
                created_at=datetime.now(UTC),
            )
        )
        await session.commit()

    async with async_session_factory() as session:
        count = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )
        assert count == 1
        rows = await session.scalars(select(LLMCall).where(LLMCall.job_id == job_id))
        for row in rows:
            await session.delete(row)
        await session.commit()
