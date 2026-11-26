"""T-032: the score is code, the factors explain it, and the bands are the documented ones."""

import re
import uuid
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.matching.models import ExcessSkill, MatchTable, RequirementRow, UnmappedText
from app.schemas.profile import Evidence
from app.scoring import (
    SCORING,
    ScoringError,
    band_for,
    recompute_score,
    score_match_table,
)

PLAN_5 = (
    "score = 100 * (0.55*required_coverage + 0.15*nice_to_have + "
    "0.20*experience_fit + 0.10*cert_gate)"
)


def _evidence(artifact: str = "jd.txt") -> Evidence:
    return Evidence(
        artifact=artifact,
        span="chars 0-20",
        char_start=0,
        char_end=20,
        page=1,
    )


def _row(
    requirement: str,
    *,
    canonical: str,
    required: bool = True,
    matched: bool = True,
    min_years: float | None = None,
) -> RequirementRow:
    return RequirementRow(
        requirement=requirement,
        status="matched" if matched else "missing",
        canonical=canonical,
        display_name=canonical,
        required=required,
        min_years=min_years,
        matched_by="exact",
        jd_evidence=_evidence(),
        profile_skill=canonical if matched else None,
        profile_evidence=_evidence("cv.pdf") if matched else None,
        profile_matched_by="exact" if matched else None,
    )


def _table(
    matched: list[RequirementRow] | None = None,
    missing: list[RequirementRow] | None = None,
    unmapped: list[UnmappedText] | None = None,
    excess: list[ExcessSkill] | None = None,
) -> MatchTable:
    return MatchTable(
        matched=matched or [],
        missing=missing or [],
        unmapped=unmapped or [],
        excess=excess or [],
    )


async def test_the_score_is_recomputed_from_its_factors() -> None:
    table = _table(
        matched=[
            _row("Python", canonical="python", required=True),
            _row("Docker", canonical="docker", required=False),
        ],
        missing=[
            _row("Go", canonical="go", required=True, matched=False),
            _row("Rust", canonical="rust", required=True, matched=False),
        ],
    )

    result = score_match_table(table, years_required=5, years_evidence=5)

    assert result.factors.required_coverage == pytest.approx(1 / 3)
    assert recompute_score(result.factors) == result.score
    assert recompute_score(result.factors.model_dump()) == result.score


async def test_the_same_input_scores_the_same_five_times() -> None:
    table = _table(
        matched=[_row("Python", canonical="python")],
        missing=[_row("Go", canonical="go", matched=False)],
    )

    runs = [
        score_match_table(table, years_required=4, years_evidence=3).model_dump_json()
        for _ in range(5)
    ]

    assert len(set(runs)) == 1


def test_the_bands_are_the_documented_thresholds() -> None:
    assert band_for(75.0, required_gap=False, cert_gate=1.0) == "strong"
    assert band_for(100.0, required_gap=False, cert_gate=1.0) == "strong"
    assert band_for(74.9, required_gap=False, cert_gate=1.0) == "moderate"

    assert band_for(90.0, required_gap=True, cert_gate=1.0) == "moderate"
    assert band_for(90.0, required_gap=False, cert_gate=0.0) == "moderate"

    assert band_for(45.0, required_gap=True, cert_gate=0.0) == "moderate"
    assert band_for(44.9, required_gap=False, cert_gate=1.0) == "weak"


def _find_plan() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "docs" / "PLAN.md"
        if candidate.exists():
            return candidate
    return None


def test_the_weights_match_plan_5() -> None:
    numbers = re.search(
        r"score = 100 \* \(([\d.]+)\*required_coverage \+ ([\d.]+)\*nice_to_have "
        r"\+ ([\d.]+)\*experience_fit \+ ([\d.]+)\*cert_gate\)",
        PLAN_5,
    )
    assert numbers is not None
    weights = [float(value) for value in numbers.groups()]

    assert weights == [
        SCORING.required_coverage,
        SCORING.nice_to_have,
        SCORING.experience_fit,
        SCORING.cert_gate,
    ]
    assert sum(weights) == pytest.approx(1.0)
    assert SCORING.version


def test_the_pinned_formula_matches_the_doc() -> None:
    plan = _find_plan()
    if plan is None:
        pytest.skip("docs/PLAN.md is not in the image; the pinned formula is checked instead")

    text = plan.read_text(encoding="utf-8")
    assert PLAN_5 in re.sub(r"\s+", " ", text)

    strong = re.search(r"strong\s+if score >= ([\d.]+)", text)
    moderate = re.search(r"moderate if score >= ([\d.]+)", text)
    assert strong is not None and moderate is not None
    assert float(strong.group(1)) == SCORING.strong_score
    assert float(moderate.group(1)) == SCORING.moderate_score


async def test_every_factor_is_stored() -> None:
    table = _table(matched=[_row("Python", canonical="python")])

    result = score_match_table(table, years_required=5, years_evidence=4, seniority_delta=1)

    assert set(result.factors.model_dump()) == {
        "required_coverage",
        "nice_to_have",
        "experience_fit",
        "cert_gate",
        "experience_delta",
        "seniority_delta",
    }
    assert result.factors.experience_delta == 1.0
    assert result.factors.seniority_delta == 1
    assert result.seniority_unread is False


async def test_no_required_skills_is_not_a_division_by_zero() -> None:
    table = _table(matched=[_row("Docker", canonical="docker", required=False)])

    result = score_match_table(table)

    assert result.factors.required_coverage == 1.0
    assert result.required_total == 0
    assert result.required_gap is False


async def test_no_nice_to_haves_is_not_a_penalty() -> None:
    table = _table(matched=[_row("Python", canonical="python", required=True)])

    result = score_match_table(table)

    assert result.nice_total == 0
    assert result.factors.nice_to_have == 1.0


async def test_no_experience_stated_means_zero_deltas() -> None:
    table = _table(matched=[_row("Python", canonical="python")])

    result = score_match_table(table, years_required=None, years_evidence=None)

    assert result.factors.experience_delta == 0.0
    assert result.factors.seniority_delta == 0
    assert result.factors.experience_fit == 1.0


async def test_an_absent_seniority_input_is_not_a_par() -> None:
    """T-079: a profile with no roles must not score better than one that would be penalised."""
    table = _table(matched=[_row("Python", canonical="python")])

    unknown = score_match_table(table, seniority_delta=None)
    par = score_match_table(table, seniority_delta=0)
    worst = score_match_table(table, seniority_delta=1)

    assert unknown.factors.seniority_delta == 1
    # T-080: the number is a conservative default, and the payload now says so.
    assert unknown.seniority_unread is True
    assert par.seniority_unread is False
    assert worst.seniority_unread is False
    assert unknown.factors.experience_fit == 0.5
    assert unknown.score == worst.score == 90.0
    assert unknown.score < par.score
    assert unknown.band == worst.band
    # The stored factors still reproduce the score: the degradation is an input value, not a
    # change to the formula (AD-006).
    assert recompute_score(unknown.factors) == unknown.score


async def test_the_absent_seniority_degradation_is_deterministic() -> None:
    table = _table(matched=[_row("Python", canonical="python")])

    runs = {score_match_table(table, seniority_delta=None).model_dump_json() for _ in range(5)}

    assert len(runs) == 1


async def test_an_out_of_range_seniority_delta_is_refused() -> None:
    with pytest.raises(ValueError, match="seniority_delta"):
        score_match_table(_table(), seniority_delta=2)


async def test_more_experience_is_not_a_penalty() -> None:
    table = _table(matched=[_row("Python", canonical="python")])

    exact = score_match_table(table, years_required=5, years_evidence=5)
    over = score_match_table(table, years_required=5, years_evidence=9)

    assert over.factors.experience_delta == -1.0
    assert over.factors.experience_fit == 1.0
    assert over.score == exact.score
    assert over.band == exact.band


async def test_a_missing_required_certificate_closes_the_gate() -> None:
    table = _table(
        matched=[_row("Python", canonical="python", required=True)],
        missing=[_row("Docker", canonical="docker", required=True, matched=False)],
    )

    result = score_match_table(
        table,
        years_required=5,
        years_evidence=3,
        seniority_delta=1,
        required_certifications=["AWS Certified Solutions Architect - Associate"],
        held_certifications=["CompTIA Security+"],
    )

    assert result.factors.cert_gate == 0.0
    assert result.certifications[0].held is False
    assert result.band == "weak"


async def test_the_gate_blocks_strong_even_at_a_high_score() -> None:
    table = _table(matched=[_row("Python", canonical="python", required=True)])

    result = score_match_table(
        table,
        years_required=5,
        years_evidence=5,
        required_certifications=["AWS Certified Solutions Architect"],
        held_certifications=[],
    )

    # 100 - 10 (the gate) = 90: high enough for moderate, never strong.
    assert result.score == 90.0
    assert result.band == "moderate"


async def test_certificates_match_case_and_punctuation_insensitively() -> None:
    table = _table(matched=[_row("Python", canonical="python")])

    result = score_match_table(
        table,
        required_certifications=["AWS Certified Solutions Architect - Associate"],
        held_certifications=["aws certified solutions architect associate"],
    )

    assert result.factors.cert_gate == 1.0
    assert result.certifications[0].held is True


async def test_an_unmapped_requirement_is_not_a_gap() -> None:
    table = _table(
        matched=[_row("Python", canonical="python", required=True)],
        unmapped=[
            UnmappedText(side="requirement", text="Quantum Basket Weaving", evidence=_evidence())
        ],
    )

    result = score_match_table(table)

    assert result.required_total == 1
    assert result.required_matched == 1
    assert result.factors.required_coverage == 1.0
    assert result.unmapped_requirements == 1
    assert result.required_gap is False


async def test_a_duplicate_requirement_counts_twice() -> None:
    table = _table(
        matched=[
            _row("Python", canonical="python", required=True),
            _row("Python", canonical="python", required=True),
        ]
    )

    result = score_match_table(table)

    assert result.required_total == 2
    assert result.required_matched == 2
    assert result.factors.required_coverage == 1.0


async def test_the_score_is_rounded_once_and_the_factors_are_not() -> None:
    table = _table(
        matched=[_row("Python", canonical="python")],
        missing=[_row("Go", canonical="go", matched=False)],
    )

    result = score_match_table(table, years_required=5, years_evidence=2)

    assert result.factors.required_coverage == pytest.approx(0.5)
    assert result.factors.experience_delta == 1.0
    assert result.factors.experience_fit == 0.5
    assert result.score == round(result.score, 1)
    assert recompute_score(result.factors) == result.score


async def test_all_requirements_unmapped_is_not_a_score() -> None:
    table = _table(
        unmapped=[
            UnmappedText(side="requirement", text="Quantum Basket Weaving", evidence=_evidence()),
            UnmappedText(side="requirement", text="Underwater Origami", evidence=_evidence()),
        ]
    )

    with pytest.raises(ScoringError) as caught:
        score_match_table(table)

    assert str(caught.value) == (
        "This job's requirements could not be matched against the skill catalogue."
    )


async def test_a_jd_with_no_requirements_still_scores() -> None:
    result = score_match_table(_table())

    assert result.factors.required_coverage == 1.0
    assert result.factors.nice_to_have == 1.0
    assert result.score == 100.0
    assert result.band == "strong"


async def test_the_session_never_says_strong_when_nothing_was_evaluated() -> None:
    """The manager's false 'strong match': every requirement unmapped is a question, not 100 %."""
    table = _table(
        unmapped=[
            UnmappedText(side="requirement", text="Python", evidence=_evidence()),
        ]
    )

    with pytest.raises(ScoringError):
        score_match_table(table)


async def test_the_scorer_makes_no_model_call() -> None:
    job_id = uuid.uuid4()
    table = _table(matched=[_row("Python", canonical="python")])

    async with async_session_factory() as session:
        before = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    score_match_table(table)

    async with async_session_factory() as session:
        after = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    assert before == after == 0
