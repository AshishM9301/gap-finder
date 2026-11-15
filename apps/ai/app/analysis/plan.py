"""The learning plan: the catalogue's courses, ordered so a prerequisite comes before what needs it.

Code, not a model. Nothing here invents a course, an hour or a price: every step is the catalogue's
own courses for a gap, and the order is the catalogue's own `prereqs` graph. A gap with no catalogue
entry is still a step — with no courses — because the gap is the fact and the courses are the help.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.matching.models import MatchTable

#: Platforms that publish an actual course (or a vendor's training arm). Anything else in the
#: catalogue is a documentation/tutorial site; a course comes first when a skill has both, because
#: the user asked how to learn, not where the docs live.
COURSE_PROVIDERS = (
    "coursera",
    "edx",
    "freecodecamp",
    "udemy",
    "udacity",
    "deeplearning.ai",
    "ibm",
    "linux foundation",
    "red hat",
    "hashicorp",
    "databricks academy",
    "aws skill builder",
    "microsoft learn",
    "pluralsight",
    "jetbrains",
    "mongodb university",
    "redis university",
    "confluent",
    "dbt labs",
    "snowflake",
    "scrum.org",
    "atlassian",
    "explosion",
    "vmware",
    "learnquest",
)


def _provider(course: Mapping[str, Any]) -> str:
    return str(course.get("provider", "")).strip().casefold()


def course_rank(course: Mapping[str, Any]) -> int:
    """0 for a course provider, 1 for documentation/tutorial sites. Stable within a rank."""
    provider = _provider(course)
    return 0 if any(platform in provider for platform in COURSE_PROVIDERS) else 1


def ordered_courses(courses: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """A skill's courses: course platform first, then docs, catalogue order kept within a rank."""
    ranked = sorted(
        (dict(course) for course in courses),
        key=course_rank,
    )
    return ranked


@dataclass
class LearningPlan:
    steps: list[dict[str, Any]] = field(default_factory=list)
    courses: dict[str, list[dict[str, Any]]] = field(default_factory=dict)

    @property
    def total_hours(self) -> float:
        return round(sum(float(step["est_hours"]) for step in self.steps), 1)

    @property
    def total_cost_usd(self) -> float:
        return round(
            sum(
                float(course["price_usd"])
                for courses in self.courses.values()
                for course in courses
            ),
            1,
        )


def _gap_priority(required: bool, importance: float, skill: str) -> tuple[Any, ...]:
    # Required gaps before nice-to-haves, the most important first, then the canonical name so
    # the order is deterministic even when the priorities tie.
    return (not required, -importance, skill)


def build_learning_plan(
    *,
    table: MatchTable,
    catalogue_rows: list[dict[str, Any]],
) -> LearningPlan:
    """One step per missing skill, in prerequisite order, with the catalogue's courses."""
    rows = {row["skill"]: row for row in catalogue_rows}

    gaps: dict[str, bool] = {}
    for gap in table.missing:
        gaps[gap.canonical] = gaps.get(gap.canonical, False) or gap.required

    planned = set(gaps)
    prereqs: dict[str, set[str]] = {
        skill: {
            str(parent)
            for parent in (rows.get(skill, {}).get("prereqs") or [])
            if parent in planned
        }
        for skill in planned
    }

    def priority(skill: str) -> tuple[Any, ...]:
        return _gap_priority(gaps[skill], float(rows.get(skill, {}).get("importance", 0.5)), skill)

    order: list[str] = []
    remaining = {skill: set(parents) for skill, parents in prereqs.items()}
    while remaining:
        ready = sorted((skill for skill, parents in remaining.items() if not parents), key=priority)
        if not ready:
            # A cycle in the catalogue would be a data bug (the catalogue validator rejects one);
            # fall back to a stable order rather than dropping the gaps.
            ready = sorted(remaining, key=priority)
        order.extend(ready)
        for skill in ready:
            remaining.pop(skill, None)
        for parents in remaining.values():
            parents.difference_update(ready)

    steps: list[dict[str, Any]] = []
    courses_by_skill: dict[str, list[dict[str, Any]]] = {}
    for index, skill in enumerate(order, start=1):
        row = rows.get(skill, {})
        courses = ordered_courses(list(row.get("courses") or []))
        courses_by_skill[skill] = courses
        est_hours = round(sum(float(course["hours"]) for course in courses), 1)
        free = bool(courses) and all(bool(course["free"]) for course in courses)
        steps.append(
            {
                "step": index,
                "skill": skill,
                "prereqs": list(row.get("prereqs") or []),
                "est_hours": est_hours,
                "free": free,
            }
        )

    return LearningPlan(steps=steps, courses=courses_by_skill)
