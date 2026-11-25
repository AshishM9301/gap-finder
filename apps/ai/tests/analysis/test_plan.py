"""T-034: the learning plan — catalogue courses, prerequisite order, hours and cost."""

import json
import uuid

from sqlalchemy import delete, func, select

from app.analysis import (
    Narrative,
    build_learning_plan,
    build_report,
    certification_report,
    ordered_courses,
    seniority_delta,
    write_analysis,
)
from app.db.models import Analysis, LLMCall
from app.db.session import async_session_factory
from app.matching.models import MatchTable, RequirementRow
from app.schemas.profile import CandidateProfile, Evidence, Role, YearsOfExperience
from app.schemas.requirements import Requirements
from app.scoring import score_match_table

JD = "We need Python and Kubernetes."


def _ev() -> Evidence:
    return Evidence(artifact="jd.txt", span="chars 0-6", char_start=0, char_end=6, page=1)


def _course(name, provider, hours, price=0):
    return {
        "name": name,
        "provider": provider,
        "url": f"https://example.test/{name.lower().replace(' ', '-')}",
        "hours": hours,
        "price_usd": price,
        "free": price == 0,
        "level": "beginner",
    }


def _catalogue(skill, *, courses=(), prereqs=(), importance=0.5):
    return {
        "skill": skill,
        "display_name": skill.title(),
        "aliases": [skill],
        "importance": importance,
        "prereqs": list(prereqs),
        "courses": list(courses),
        "certs": [],
    }


def _missing(skill, *, required=True) -> RequirementRow:
    return RequirementRow(
        requirement=skill,
        status="missing",
        canonical=skill,
        display_name=skill.title(),
        required=required,
        matched_by="exact",
        jd_evidence=_ev(),
    )


def _table(*skills, required=True) -> MatchTable:
    return MatchTable(missing=[_missing(skill, required=required) for skill in skills])


def _profile() -> CandidateProfile:
    return CandidateProfile(
        roles=[],
        years=YearsOfExperience(value=5, evidence=_ev()),
    )


def _plan(table, catalogue):
    return build_learning_plan(table=table, catalogue_rows=catalogue)


def test_every_gap_with_a_catalogue_entry_has_a_course() -> None:
    catalogue = [
        _catalogue("python", courses=[_course("Python 101", "Coursera", 20)], importance=0.9),
        _catalogue("kafka", courses=[_course("Kafka 101", "Confluent", 5)], importance=0.7),
    ]
    table = _table("python", "kafka")

    plan = _plan(table, catalogue)

    assert [step["skill"] for step in plan.steps] == ["python", "kafka"]
    for step in plan.steps:
        assert plan.courses[step["skill"]], step["skill"]
        assert step["est_hours"] > 0


def test_a_gap_with_no_catalogue_entry_is_still_a_step() -> None:
    catalogue = [
        _catalogue("python", courses=[_course("Python 101", "Coursera", 20)]),
    ]
    table = _table("python", "quantum-basket-weaving")

    plan = _plan(table, catalogue)

    steps = {step["skill"]: step for step in plan.steps}
    assert "quantum-basket-weaving" in steps
    assert plan.courses["quantum-basket-weaving"] == []
    assert steps["quantum-basket-weaving"]["est_hours"] == 0
    assert steps["quantum-basket-weaving"]["free"] is False


def test_the_courses_come_from_the_catalogue() -> None:
    python_course = _course("Python for Everybody", "University of Michigan (Coursera)", 60)
    catalogue = [_catalogue("python", courses=[python_course])]

    plan = _plan(_table("python"), catalogue)

    [course] = plan.courses["python"]
    assert course["name"] == python_course["name"]
    assert course["provider"] == python_course["provider"]
    assert course["url"] == python_course["url"]


def test_the_order_respects_prerequisites() -> None:
    catalogue = [
        _catalogue("top", prereqs=["middle"], courses=[_course("Top", "Coursera", 5)]),
        _catalogue("middle", prereqs=["base"], courses=[_course("Middle", "Coursera", 5)]),
        _catalogue("base", courses=[_course("Base", "Coursera", 5)]),
    ]
    table = _table("top", "middle", "base")

    plan = _plan(table, catalogue)

    assert [step["skill"] for step in plan.steps] == ["base", "middle", "top"]
    assert [step["step"] for step in plan.steps] == [1, 2, 3]
    assert plan.steps[1]["prereqs"] == ["base"]
    assert plan.steps[2]["prereqs"] == ["middle"]


def test_required_gaps_come_before_nice_to_haves() -> None:
    catalogue = [
        _catalogue("nice-skill", importance=0.95, courses=[_course("Nice", "Coursera", 5)]),
        _catalogue("required-skill", importance=0.3, courses=[_course("Req", "Coursera", 5)]),
    ]
    table = MatchTable(
        missing=[
            _missing("nice-skill", required=False),
            _missing("required-skill", required=True),
        ]
    )

    plan = _plan(table, catalogue)

    assert [step["skill"] for step in plan.steps] == ["required-skill", "nice-skill"]


def test_hours_and_cost_sum_correctly() -> None:
    catalogue = [
        _catalogue(
            "kubernetes",
            courses=[
                _course("Kubernetes Basics", "Coursera", 10, 0),
                _course("CKA Prep", "Linux Foundation", 5, 49),
            ],
        )
    ]

    plan = _plan(_table("kubernetes"), catalogue)

    [step] = plan.steps
    assert step["est_hours"] == 15
    assert step["free"] is False
    assert plan.total_hours == 15
    assert plan.total_cost_usd == 49


def test_a_free_course_is_marked_free_and_costs_nothing() -> None:
    catalogue = [
        _catalogue("python", courses=[_course("Python 101", "Coursera", 20, 0)]),
    ]

    plan = _plan(_table("python"), catalogue)

    [step] = plan.steps
    assert step["free"] is True
    assert plan.total_cost_usd == 0
    assert plan.courses["python"][0]["free"] is True


def test_a_course_platform_comes_before_a_documentation_site() -> None:
    courses = [
        _course("MDN async", "MDN Web Docs", 4),
        _course("Async JS", "Coursera", 10),
        _course("More docs", "pytest", 5),
    ]

    ordered = ordered_courses(courses)

    assert [course["name"] for course in ordered] == [
        "Async JS",
        "MDN async",
        "More docs",
    ]


def test_the_plan_is_deterministic() -> None:
    catalogue = [
        _catalogue("a", courses=[_course("A", "Coursera", 5)]),
        _catalogue("b", prereqs=["a"], courses=[_course("B", "Coursera", 5)]),
        _catalogue("c", courses=[_course("C", "Coursera", 5)]),
    ]
    table = _table("c", "b", "a")

    runs = {json.dumps(_plan(table, catalogue).steps, sort_keys=True) for _ in range(5)}

    assert len(runs) == 1


async def test_the_planner_makes_no_model_call() -> None:
    job_id = uuid.uuid4()
    table = _table("python")
    catalogue = [_catalogue("python", courses=[_course("Python 101", "Coursera", 20)])]

    async with async_session_factory() as session:
        before = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    _plan(table, catalogue)

    async with async_session_factory() as session:
        after = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    assert before == after == 0


async def test_the_plan_lands_in_the_payload_and_the_row(migrated_schema: None) -> None:
    catalogue = [
        _catalogue(
            "kubernetes",
            prereqs=["docker"],
            importance=0.9,
            courses=[_course("Kubernetes Basics", "Coursera", 10)],
        ),
        _catalogue("rust", importance=0.75, courses=[_course("The Rust Book", "Rust", 20)]),
    ]
    table = _table("kubernetes", "rust")
    scored = score_match_table(table)
    certification = certification_report(
        requirements=Requirements(skills=[], certifications=[]),
        profile=_profile(),
        catalogue={},
        jd_text=JD,
    )
    plan = _plan(table, catalogue)

    payload = build_report(
        job_id=uuid.uuid4(),
        table=table,
        score=scored,
        certification=certification,
        narrative=Narrative(fit_summary="A read.", tips=["One."]),
        catalogue_rows=catalogue,
        cv_text="",
        jd_text=JD,
        models={"manager": "fake", "worker": "fake"},
        plan=plan,
    )

    assert payload["learning_plan"] == plan.steps
    assert payload["learning_plan"][0]["skill"] == "kubernetes"
    gap = next(entry for entry in payload["missing"] if entry["skill"] == "kubernetes")
    assert [course["name"] for course in gap["courses"]] == ["Kubernetes Basics"]

    job_id = uuid.uuid4()
    async with async_session_factory() as session:
        row = await write_analysis(session, job_id=job_id, payload=payload)
    async with async_session_factory() as session:
        stored = await session.scalar(select(Analysis).where(Analysis.job_id == job_id))
        await session.execute(delete(Analysis).where(Analysis.job_id == job_id))
        await session.commit()

    assert row.learning_plan == payload["learning_plan"]
    assert stored is not None
    assert stored.learning_plan == payload["learning_plan"]
    assert stored.payload["learning_plan"] == payload["learning_plan"]


def test_a_prerequisite_outside_the_plan_is_still_reported() -> None:
    catalogue = [
        _catalogue(
            "kubernetes",
            prereqs=["docker"],
            courses=[_course("Kubernetes Basics", "Coursera", 10)],
        )
    ]

    plan = _plan(_table("kubernetes"), catalogue)

    assert plan.steps[0]["prereqs"] == ["docker"]


# --- T-079: an input we do not have may not raise the score -------------------------------------

SENIOR_JD = "We need a Senior Backend Engineer for the platform team."


def _titled(title: str) -> CandidateProfile:
    return CandidateProfile(
        roles=[Role(title=title, evidence=_ev())],
        years=YearsOfExperience(value=5, evidence=_ev()),
    )


def test_a_profile_with_no_roles_does_not_score_better_than_a_penalised_one() -> None:
    """An empty role list is the scan's absent input, not a par (T-079)."""
    table = _table("python")
    unseen = _profile()  # roles=[], the shape profile_from_scan returns
    junior = _titled("Junior Developer")

    assert seniority_delta(SENIOR_JD, unseen) is None
    assert seniority_delta(SENIOR_JD, junior) == 1

    unjudged = score_match_table(table, seniority_delta=seniority_delta(SENIOR_JD, unseen))
    judged = score_match_table(table, seniority_delta=seniority_delta(SENIOR_JD, junior))
    assert unjudged.factors.seniority_delta == judged.factors.seniority_delta == 1
    assert unjudged.factors.experience_fit == judged.factors.experience_fit == 0.5
    assert unjudged.score <= judged.score


def test_a_profile_with_roles_keeps_todays_seniority_delta() -> None:
    """Only the absent input moves; a level the profile states is scored as before (T-079)."""
    assert seniority_delta(SENIOR_JD, _titled("Junior Developer")) == 1
    assert seniority_delta(SENIOR_JD, _titled("Senior Developer")) == 0
    assert seniority_delta(SENIOR_JD, _titled("Staff Engineer")) == -1
    # A role with no ladder word is still a role the analysis judged: the documented 0, not the
    # absent-input degradation (the golden pair-03 case).
    assert seniority_delta(SENIOR_JD, _titled("Engineer")) == 0
    # A JD that states no level is 0 for every profile.
    assert seniority_delta(JD, _profile()) == 0


def test_the_scans_level_is_used_without_inventing_a_role() -> None:
    """The scan found the level; the profile stays role-free and the hint is not a role (T-079)."""
    scan_profile = _profile()
    assert scan_profile.roles == []

    assert seniority_delta(SENIOR_JD, scan_profile, level=4) == 0
    assert seniority_delta(SENIOR_JD, scan_profile, level=2) == 1
    assert scan_profile.roles == []
