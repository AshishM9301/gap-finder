"""T-029c: one repair pass per extraction chain — and never more than one.

The retry is a *fresh* attempt with the same strictness. These tests stub the model, so they need no
key; the live tests at the bottom of the two chain test files carry the "five in a row" burden.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.profile import ProfileExtractionError, extract_profile
from app.chains.requirements import RequirementsExtractionError, extract_requirements
from app.core.config import Settings, get_settings
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.matching import Canonicaliser
from app.schemas.profile import (
    LLMCertification,
    LLMEducation,
    LLMEvidence,
    LLMProfile,
    LLMRole,
    LLMSkill,
    LLMYears,
)
from app.schemas.requirements import (
    LLMCertificationRequirement,
    LLMMinimumYears,
    LLMRequirements,
    LLMSkillRequirement,
)

#: The completeness cross-check is not what these tests are about; an empty catalogue keeps the
#: result independent of whether the local database happens to be seeded (T-068).
NO_CATALOGUE = Canonicaliser([])

OUTPUT_MARKER = "MODEL-OUTPUT-MARKER"

CV = (
    "SUMMARY\n\n"
    "Python engineer with five years of experience.\n\n"
    "SKILLS\n\n"
    "PostgreSQL, Redis, FastAPI.\n\n"
    "EXPERIENCE\n\n"
    "Backend Engineer at Acme (2019-2024).\n\n"
    "EDUCATION\n\n"
    "BSc Computer Science, University of X.\n\n"
    "CERTIFICATIONS\n\n"
    "AWS Certified Solutions Architect."
)

JD = (
    "We are hiring a Backend Engineer.\n\n"
    "Required:\n"
    "- 3+ years of Python experience.\n"
    "- PostgreSQL and Redis are required.\n"
    "- AWS Certified Solutions Architect is required.\n\n"
    "Nice to have:\n"
    "- Kafka experience is a plus.\n\n"
    "Minimum of 3 years of professional experience."
)


def _cv(text: str = CV) -> Document:
    return Document(
        page_content=text,
        metadata={
            "source": "cv.pdf",
            "mime": "application/pdf",
            "page": 1,
            "char_start": 0,
            "char_end": len(text),
        },
    )


def _jd(text: str = JD) -> Document:
    return Document(
        page_content=text,
        metadata={
            "source": "jd.txt",
            "mime": "text/plain",
            "page": 1,
            "char_start": 0,
            "char_end": len(text),
        },
    )


def _valid_profile() -> LLMProfile:
    return LLMProfile(
        skills=[
            LLMSkill(
                name="Python",
                evidence=LLMEvidence(quote="Python engineer with five years of experience."),
            ),
            LLMSkill(name="PostgreSQL", evidence=LLMEvidence(quote="PostgreSQL, Redis, FastAPI.")),
        ],
        roles=[
            LLMRole(
                title="Backend Engineer",
                employer="Acme",
                evidence=LLMEvidence(quote="Backend Engineer at Acme (2019-2024)."),
            )
        ],
        years=LLMYears(
            value=5,
            evidence=LLMEvidence(quote="Backend Engineer at Acme (2019-2024)."),
        ),
        education=[
            LLMEducation(
                institution="University of X",
                degree="BSc Computer Science",
                evidence=LLMEvidence(quote="BSc Computer Science, University of X."),
            )
        ],
        certifications=[
            LLMCertification(
                name="AWS Certified Solutions Architect",
                issuer="AWS",
                evidence=LLMEvidence(quote="AWS Certified Solutions Architect."),
            )
        ],
    )


def _valid_requirements() -> LLMRequirements:
    return LLMRequirements(
        skills=[
            LLMSkillRequirement(
                name="Python",
                required=True,
                min_years=3,
                line=4,
            ),
            LLMSkillRequirement(
                name="PostgreSQL",
                required=True,
                line=5,
            ),
            LLMSkillRequirement(
                name="Kafka",
                required=False,
                line=9,
            ),
        ],
        min_years=LLMMinimumYears(
            value=3,
            line=11,
        ),
        certifications=[
            LLMCertificationRequirement(
                name="AWS Certified Solutions Architect",
                required=True,
                line=6,
            )
        ],
    )


class ScriptedStructured:
    """Returns the scripted turn; the last turn repeats, so "always bad" is one entry."""

    def __init__(self, model: "ScriptedModel") -> None:
        self._model = model

    async def ainvoke(self, messages):
        self._model.calls.append(list(messages))
        index = min(len(self._model.calls), len(self._model.turns)) - 1
        turn = self._model.turns[index]
        if isinstance(turn, Exception):
            raise turn
        return {
            "raw": AIMessage(
                content="",
                usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            ),
            "parsed": turn.get("parsed"),
            "parsing_error": turn.get("parsing_error"),
        }


class ScriptedModel:
    model_name = "scripted-model"

    def __init__(self, turns: list[dict[str, Any] | Exception]) -> None:
        self.turns = turns
        self.calls: list[list[Any]] = []

    def with_structured_output(self, schema, *, include_raw: bool = False):
        assert include_raw is True
        return ScriptedStructured(self)


def _text(call: list[Any]) -> str:
    return " ".join(str(getattr(message, "content", "")) for message in call)


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


@pytest.fixture
async def job_id() -> AsyncIterator[uuid.UUID]:
    value = uuid.uuid4()
    yield value

    async with async_session_factory() as session:
        await session.execute(delete(LLMCall).where(LLMCall.job_id == value))
        await session.commit()


async def _calls(job_id: uuid.UUID) -> list[LLMCall]:
    async with async_session_factory() as session:
        rows = await session.scalars(
            select(LLMCall).where(LLMCall.job_id == job_id).order_by(LLMCall.id)
        )
        return list(rows)


async def test_a_bad_profile_turn_is_repaired(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = ScriptedModel([{"parsing_error": "bad turn"}, {"parsed": _valid_profile()}])

    profile = await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    assert {skill.name for skill in profile.skills} == {"Python", "PostgreSQL"}
    assert len(model.calls) == 2

    rows = await _calls(job_id)
    assert [row.ok for row in rows] == [False, True]
    assert rows[0].error == "StructuredOutputError"
    assert rows[1].input_tokens == 10
    assert rows[1].output_tokens == 5


async def test_a_bad_requirements_turn_is_repaired(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = ScriptedModel([{"parsing_error": "bad turn"}, {"parsed": _valid_requirements()}])

    requirements = await extract_requirements(
        db, job_id=job_id, documents=[_jd()], model=model, canonicaliser=NO_CATALOGUE
    )

    assert {skill.name for skill in requirements.skills} == {"Python", "PostgreSQL", "Kafka"}
    assert len(model.calls) == 2

    rows = await _calls(job_id)
    assert [row.ok for row in rows] == [False, True]
    assert rows[0].error == "StructuredOutputError"


async def test_the_requirements_repair_asks_for_a_line_not_a_quote(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-068: the JD repair instruction matches the contract the retry can satisfy."""
    model = ScriptedModel([{"parsing_error": "bad turn"}, {"parsed": _valid_requirements()}])

    await extract_requirements(
        db, job_id=job_id, documents=[_jd()], model=model, canonicaliser=NO_CATALOGUE
    )

    first, second = model.calls
    assert "could not be used" not in _text(first)
    repair = str(second[-1].content)
    assert "could not be used" in repair
    assert "The model did not return valid requirements." in repair
    assert "number printed beside" in repair
    assert "[[section: ...]]" in repair
    # The quote-based instruction belongs to the CV chain only.
    assert "character for character" not in repair
    assert "verbatim" not in repair


async def test_a_rejected_requirement_is_excluded_not_repaired_into_existence(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-050: the exclusion policy is the same on the first turn and on a retry — a bad claim is
    dropped and named, it is never accepted because the attempt is a retry."""
    bad = _valid_requirements()
    bad.skills[0] = LLMSkillRequirement(name="Go", required=True, line=4)
    model = ScriptedModel([{"parsed": bad}])

    requirements = await extract_requirements(
        db, job_id=job_id, documents=[_jd()], model=model, canonicaliser=NO_CATALOGUE
    )

    assert len(model.calls) == 1
    assert "Go" not in {skill.name for skill in requirements.skills}
    assert any("'Go'" in warning for warning in requirements.warnings)
    rows = await _calls(job_id)
    assert [row.ok for row in rows] == [True]


async def test_the_retry_happens_at_most_once(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = ScriptedModel([{"parsing_error": "still bad"}])

    with pytest.raises(RequirementsExtractionError) as caught:
        await extract_requirements(
            db, job_id=job_id, documents=[_jd()], model=model, canonicaliser=NO_CATALOGUE
        )

    assert str(caught.value) == "The model did not return valid requirements."
    assert len(model.calls) == 2

    rows = await _calls(job_id)
    assert len(rows) == 2
    assert [row.ok for row in rows] == [False, False]


async def test_a_provider_failure_is_retried_once_then_fails_safely(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = ScriptedModel([RuntimeError("sk-secret in the URL")])

    with pytest.raises(ProfileExtractionError) as caught:
        await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    assert "sk-secret" not in str(caught.value)
    assert str(caught.value) == "The profile extraction call failed."
    assert len(model.calls) == 2

    rows = await _calls(job_id)
    assert [row.error for row in rows] == ["RuntimeError", "RuntimeError"]


async def test_the_retry_carries_the_failure_reason(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = ScriptedModel([{"parsing_error": "bad turn"}, {"parsed": _valid_profile()}])

    await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    first, second = model.calls
    assert "could not be used" not in _text(first)
    assert "could not be used" in _text(second)
    assert "The model did not return a valid profile." in _text(second)


async def test_the_retry_never_echoes_the_model_output(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    bad_turn = {"parsed": {"skills": OUTPUT_MARKER}}
    model = ScriptedModel([bad_turn, {"parsed": _valid_profile()}])

    await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    assert len(model.calls) == 2
    assert OUTPUT_MARKER not in _text(model.calls[1])
    rows = await _calls(job_id)
    assert OUTPUT_MARKER not in " ".join(str(row.error) for row in rows)


async def test_a_second_bad_years_quote_is_still_rejected(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-050: the years claim is resolved in code — but a number the document never states fails.

    The model claims twelve years; the CV says five and has no "12" anywhere. The code search finds
    nothing, so the repair pass runs and then the fixed error stands. The repair names the claim.
    """
    bad = _valid_profile()
    bad.years = LLMYears(
        value=12, evidence=LLMEvidence(quote="twelve years of experience elsewhere.")
    )
    model = ScriptedModel([{"parsed": bad}])

    with pytest.raises(ProfileExtractionError) as caught:
        await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    assert str(caught.value) == "The model cited evidence that is not in the document."
    assert len(model.calls) == 2
    repair = _text(model.calls[1])
    assert "years of experience" in repair
    assert "character for character" in repair

    rows = await _calls(job_id)
    assert [row.error for row in rows] == ["EvidenceError", "EvidenceError"]


async def test_a_dropped_item_does_not_spend_a_retry(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-047: the exclusion policy makes the repair pass rare, it does not remove it."""
    bad = _valid_profile()
    bad.skills[0] = LLMSkill(name="Go", evidence=LLMEvidence(quote="Go is my main language."))
    model = ScriptedModel([{"parsed": bad}])

    profile = await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    assert len(model.calls) == 1
    assert profile.warnings
    rows = await _calls(job_id)
    assert [row.ok for row in rows] == [True]


async def test_the_retry_count_is_configuration(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert Settings.model_fields["ai_chain_max_attempts"].default == 2

    monkeypatch.setattr(get_settings(), "ai_chain_max_attempts", 1)
    model = ScriptedModel([{"parsing_error": "bad turn"}])

    with pytest.raises(ProfileExtractionError):
        await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    assert len(model.calls) == 1
    assert len(await _calls(job_id)) == 1


async def test_the_retry_spends_from_the_model_call_budget(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_max_model_calls_per_job", 1)
    model = ScriptedModel([{"parsing_error": "bad turn"}])

    with pytest.raises(ProfileExtractionError) as caught:
        await extract_profile(db, job_id=job_id, documents=[_cv()], model=model)

    assert str(caught.value) == "The analysis has used its model-call allowance."
    # The retry was refused, not spent: one call, one ledger row.
    assert len(model.calls) == 1
    assert len(await _calls(job_id)) == 1


async def test_an_empty_document_is_not_retried(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = ScriptedModel([{"parsed": _valid_profile()}])

    with pytest.raises(ProfileExtractionError) as caught:
        await extract_profile(db, job_id=job_id, documents=[_cv("")], model=model)

    assert str(caught.value) == "The document has no text to profile."
    assert model.calls == []
    assert await _calls(job_id) == []
