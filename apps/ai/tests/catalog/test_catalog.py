"""T-030: the catalogue is seeded, alias-rich, internally consistent and idempotent.

No key, no network, no model call: the subject is a committed file of data.
"""

import hashlib
import json
import statistics
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.data import CATEGORIES, CERTS, COURSES
from app.catalog.models import SkillCatalog
from app.catalog.seed import build_catalog, seed_catalog, validate_catalog
from app.db.session import async_session_factory

ROWS = build_catalog()


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


async def _all(db: AsyncSession) -> list[SkillCatalog]:
    return list(await db.scalars(select(SkillCatalog).order_by(SkillCatalog.skill)))


async def _seed() -> tuple[int, int]:
    async with async_session_factory() as session:
        return await seed_catalog(session)


def _fingerprint(items: list[SkillCatalog]) -> str:
    body = [
        {
            "skill": row.skill,
            "display_name": row.display_name,
            "aliases": row.aliases,
            "category": row.category,
            "importance": row.importance,
            "certs": row.certs,
            "courses": row.courses,
            "prereqs": row.prereqs,
            "source": row.source,
        }
        for row in items
    ]
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


async def test_the_catalogue_has_the_documented_size(
    db: AsyncSession, migrated_schema: None, capsys: pytest.CaptureFixture[str]
) -> None:
    await _seed()
    stored = await _all(db)

    with capsys.disabled():
        split = ", ".join(f"{name}={len(skills)}" for name, skills in CATEGORIES.items())
        print(f"\nskill_catalog rows: {len(stored)} | {split}")

    assert 250 <= len(stored) <= 450
    assert len(stored) == len(ROWS)
    assert {row.category for row in stored} == set(CATEGORIES)


async def test_the_aliases_are_the_point(
    db: AsyncSession, migrated_schema: None, capsys: pytest.CaptureFixture[str]
) -> None:
    await _seed()
    stored = await _all(db)

    counts = [len(row.aliases) for row in stored]
    median = statistics.median(counts)
    share = sum(1 for count in counts if count >= 2) / len(counts)

    with capsys.disabled():
        print(f"aliases: median={median} min={min(counts)} max={max(counts)} share>=2={share:.1%}")

    assert share >= 0.8
    assert min(counts) >= 1


async def test_the_aliases_people_actually_type(db: AsyncSession, migrated_schema: None) -> None:
    await _seed()
    stored = {row.skill: set(row.aliases) for row in await _all(db)}

    assert {"postgres", "psql"} <= stored["postgresql"]
    assert "k8s" in stored["kubernetes"]
    assert {"js", "ecmascript"} <= stored["javascript"]
    assert "aws" in stored["amazon-web-services"]


async def test_importance_is_bounded_and_varies(db: AsyncSession, migrated_schema: None) -> None:
    await _seed()
    values = [row.importance for row in await _all(db)]

    assert all(0.0 <= value <= 1.0 for value in values)
    assert len(set(values)) > 1
    assert max(values) - min(values) >= 0.3


async def test_every_row_is_source_catalog(db: AsyncSession, migrated_schema: None) -> None:
    await _seed()
    assert {row.source for row in await _all(db)} == {"catalog"}


async def test_the_sample_rows_carry_real_courses_and_certifications(
    db: AsyncSession, migrated_schema: None
) -> None:
    await _seed()
    stored = {row.skill: row for row in await _all(db)}

    postgres = stored["postgresql"].courses
    assert postgres, "postgresql must have a course"
    course = postgres[0]
    assert course["name"] and course["provider"]
    assert course["hours"] > 0
    assert course["price_usd"] >= 0
    assert course["free"] is (course["price_usd"] == 0)
    assert course["level"] in {"beginner", "intermediate", "advanced"}

    aws = stored["amazon-web-services"].certs
    assert aws, "aws must have a certification"
    cert = aws[0]
    assert cert["name"] and cert["issuer"]
    assert cert["required_hint"] in {"required", "preferred"}
    assert cert["validity_months"] is None or cert["validity_months"] > 0


async def test_every_prerequisite_is_a_real_skill(db: AsyncSession, migrated_schema: None) -> None:
    await _seed()
    stored = await _all(db)
    known = {row.skill for row in stored}

    for row in stored:
        assert set(row.prereqs) <= known, f"{row.skill} has an unknown prerequisite"


def test_the_data_is_consistent() -> None:
    # build_catalog() validates; call the validator directly too, so a future edit fails here.
    validate_catalog(ROWS)

    aliases: dict[str, str] = {}
    for row in ROWS:
        for alias in row["aliases"]:
            assert aliases.setdefault(alias, row["skill"]) == row["skill"]

    assert len(ROWS) == len({row["skill"] for row in ROWS})


async def test_the_seed_is_idempotent(
    db: AsyncSession, migrated_schema: None, capsys: pytest.CaptureFixture[str]
) -> None:
    first_written, first_total = await _seed()
    second_written, second_total = await _seed()

    assert first_written == second_written == len(ROWS)
    assert first_total == second_total

    first = await _all(db)
    await _seed()
    second = await _all(db)

    assert _fingerprint(first) == _fingerprint(second)

    with capsys.disabled():
        print(f"idempotent: {second_total} rows, fingerprint {_fingerprint(second)[:12]}")


async def test_the_seed_does_not_need_network_or_a_model() -> None:
    app = Path(__file__).resolve().parents[2] / "app" / "catalog"
    forbidden = ("httpx", "requests", "openai", "langchain", "urllib", "socket")

    for path in app.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        for word in forbidden:
            assert f"import {word}" not in text, f"{path.name} imports {word}"
            assert f"from {word}" not in text, f"{path.name} imports {word}"


def test_the_catalogue_is_committed_data() -> None:
    data = Path(__file__).resolve().parents[2] / "app" / "catalog" / "data.py"
    assert data.exists()
    assert COURSES and CERTS
    assert "COURSES" in data.read_text(encoding="utf-8")


# --- T-030b: the coverage line the score and the learning plan need ---------------------------

# Skills at importance >= 0.8 with no exam-based certification that we can honestly link. The
# reason for each is in the T-030b report; the set is pinned so a silent regression shows up here.
TOP_SKILLS_WITHOUT_A_CERTIFICATION = {
    "algorithms",
    "csharp",
    "data-structures",
    "database-design",
    "deep-learning",
    "distributed-systems",
    "docker",
    "dotnet",
    "fastapi",
    "go",
    "javascript",
    "microservices",
    "mysql",
    "nextjs",
    "numpy",
    "pandas",
    "react",
    "rest-api",
    "sql",
    "system-design",
    "typescript",
}


async def test_every_high_importance_skill_has_a_course(
    db: AsyncSession, migrated_schema: None, capsys: pytest.CaptureFixture[str]
) -> None:
    await _seed()
    stored = await _all(db)

    high = [row for row in stored if row.importance >= 0.6]
    covered = [row for row in high if row.courses]
    missing = sorted(row.skill for row in high if not row.courses)

    with capsys.disabled():
        print(f"courses: {len(covered)}/{len(high)} skills at importance >= 0.6 covered")

    assert not missing, f"skills at importance >= 0.6 with no course: {missing}"


async def test_every_top_skill_has_a_certification_or_a_documented_reason(
    db: AsyncSession, migrated_schema: None, capsys: pytest.CaptureFixture[str]
) -> None:
    await _seed()
    stored = await _all(db)

    top = [row for row in stored if row.importance >= 0.8]
    without = {row.skill for row in top if not row.certs}

    with capsys.disabled():
        print(f"certifications: {len(top) - len(without)}/{len(top)} top skills covered")

    assert without == TOP_SKILLS_WITHOUT_A_CERTIFICATION


async def test_every_course_row_has_the_fields(db: AsyncSession, migrated_schema: None) -> None:
    await _seed()
    stored = await _all(db)

    for row in stored:
        for course in row.courses:
            assert set(course) == {
                "name",
                "provider",
                "url",
                "hours",
                "price_usd",
                "free",
                "level",
            }, f"{row.skill} has a malformed course"
            assert course["name"].strip()
            assert course["provider"].strip()
            assert course["url"].startswith("https://"), f"{row.skill} course URL"
            assert course["hours"] > 0, f"{row.skill} course hours"
            assert course["price_usd"] >= 0, f"{row.skill} course price"
            assert course["free"] is (course["price_usd"] == 0), f"{row.skill} free flag"
            assert course["level"] in {"beginner", "intermediate", "advanced"}


async def test_every_certification_row_has_the_fields(
    db: AsyncSession, migrated_schema: None
) -> None:
    await _seed()
    stored = await _all(db)

    for row in stored:
        for cert in row.certs:
            assert set(cert) == {
                "name",
                "issuer",
                "required_hint",
                "url",
                "validity_months",
            }, f"{row.skill} has a malformed certification"
            assert cert["name"].strip()
            assert cert["issuer"].strip()
            assert cert["url"].startswith("https://")
            assert cert["required_hint"] in {"required", "preferred"}
            assert cert["validity_months"] is None or cert["validity_months"] > 0


async def test_the_free_share_is_honest(
    db: AsyncSession, migrated_schema: None, capsys: pytest.CaptureFixture[str]
) -> None:
    await _seed()
    stored = await _all(db)
    courses = [course for row in stored for course in row.courses]
    free = [course for course in courses if course["price_usd"] == 0]
    share = len(free) / len(courses)

    with capsys.disabled():
        print(f"free courses: {len(free)}/{len(courses)} = {share:.1%}")

    assert share >= 0.25
