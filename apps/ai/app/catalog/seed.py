"""Build, validate and upsert the skill catalogue.

The catalogue is committed data (`app/catalog/data.py`) plus this loader. There is no network call
and no model call anywhere on this path; the seed is a deterministic file → SQL operation, and
running it twice leaves the same rows.
"""

import re
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.data import CATEGORIES, CERTS, COURSES
from app.catalog.models import SkillCatalog

CANONICAL = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class CatalogError(ValueError):
    """The catalogue data is inconsistent. Raised at import/seed time, never to a user."""


def build_catalog() -> list[dict[str, Any]]:
    """The rows, with the category applied and courses/certs merged in."""
    rows: list[dict[str, Any]] = []
    for category, skills in CATEGORIES.items():
        for spec in skills:
            rows.append(
                {
                    **spec,
                    "category": category,
                    "certs": list(CERTS.get(spec["skill"], [])),
                    "courses": list(COURSES.get(spec["skill"], [])),
                    "source": "catalog",
                }
            )
    rows.sort(key=lambda row: row["skill"])
    validate_catalog(rows)
    return rows


def validate_catalog(rows: list[dict[str, Any]]) -> None:
    """Everything the matcher and the learning plan rely on, checked once.

    A duplicate skill, an alias that points at two skills, or a prerequisite that is not a row is
    a broken catalogue — fail loudly here rather than at match time.
    """
    skills = [row["skill"] for row in rows]
    if len(skills) != len(set(skills)):
        duplicates = sorted({skill for skill in skills if skills.count(skill) > 1})
        raise CatalogError(f"duplicate skills: {duplicates}")

    seen: dict[str, str] = {}
    for row in rows:
        skill = row["skill"]
        if not CANONICAL.match(skill):
            raise CatalogError(f"canonical name is not lowercase-hyphenated: {skill}")
        if not row["display_name"].strip():
            raise CatalogError(f"missing display_name: {skill}")
        if not 0.0 <= float(row["importance"]) <= 1.0:
            raise CatalogError(f"importance out of range: {skill}")
        if row["source"] != "catalog":
            raise CatalogError(f"seed rows must be source=catalog: {skill}")
        if not row["aliases"]:
            raise CatalogError(f"no aliases: {skill}")
        if skill in row["aliases"]:
            raise CatalogError(f"alias repeats the canonical name: {skill}")
        for alias in row["aliases"]:
            if not alias.strip():
                raise CatalogError(f"blank alias: {skill}")
            if alias in seen and seen[alias] != skill:
                raise CatalogError(f"alias '{alias}' is claimed by {seen[alias]} and {skill}")
            seen[alias] = skill
        for alias in row["aliases"]:
            if alias in skills and alias != skill:
                raise CatalogError(f"alias '{alias}' shadows the skill {alias}")

    known = set(skills)
    for row in rows:
        for prereq in row["prereqs"]:
            if prereq == row["skill"]:
                raise CatalogError(f"self-prerequisite: {row['skill']}")
            if prereq not in known:
                raise CatalogError(f"unknown prerequisite {prereq} for {row['skill']}")

    edges = {row["skill"]: list(row["prereqs"]) for row in rows}
    state: dict[str, int] = {}

    def visit(node: str) -> None:
        if state.get(node) == 2:
            return
        if state.get(node) == 1:
            raise CatalogError(f"prerequisite cycle through {node}")
        state[node] = 1
        for parent in edges[node]:
            visit(parent)
        state[node] = 2

    for skill in edges:
        visit(skill)


def _changed() -> Any:
    """Update only rows whose data actually moved, so a second seed is a no-op."""
    excluded = insert(SkillCatalog).excluded
    return (
        SkillCatalog.display_name.is_distinct_from(excluded.display_name)
        | SkillCatalog.aliases.is_distinct_from(excluded.aliases)
        | SkillCatalog.category.is_distinct_from(excluded.category)
        | SkillCatalog.importance.is_distinct_from(excluded.importance)
        | SkillCatalog.certs.is_distinct_from(excluded.certs)
        | SkillCatalog.courses.is_distinct_from(excluded.courses)
        | SkillCatalog.prereqs.is_distinct_from(excluded.prereqs)
        | SkillCatalog.source.is_distinct_from(excluded.source)
    )


async def seed_catalog(session: AsyncSession) -> tuple[int, int]:
    """Upsert every row; drop catalogue rows that are no longer in the data.

    Rows an agent added later (`source = 'agent'`) are left alone. Returns
    `(rows in the data, rows in the table)`.
    """
    rows = build_catalog()
    statement = insert(SkillCatalog).values(rows)
    statement = statement.on_conflict_do_update(
        index_elements=[SkillCatalog.skill],
        set_={
            "display_name": statement.excluded.display_name,
            "aliases": statement.excluded.aliases,
            "category": statement.excluded.category,
            "importance": statement.excluded.importance,
            "certs": statement.excluded.certs,
            "courses": statement.excluded.courses,
            "prereqs": statement.excluded.prereqs,
            "source": statement.excluded.source,
            "updated_at": func.now(),
        },
        where=_changed(),
    )
    await session.execute(statement)
    await session.execute(
        delete(SkillCatalog).where(
            SkillCatalog.source == "catalog",
            SkillCatalog.skill.not_in([row["skill"] for row in rows]),
        )
    )
    await session.commit()

    total = await session.scalar(select(func.count()).select_from(SkillCatalog))
    return len(rows), int(total or 0)
