import uuid
from collections.abc import AsyncIterator

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.requirements import RequirementsExtractionError, extract_requirements
from app.chains.support import strip_section_labels
from app.core.config import get_settings
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.matching.models import split_flag_overrides
from app.schemas.requirements import (
    LLMCertificationRequirement,
    LLMEvidence,
    LLMMinimumYears,
    LLMRequirements,
    LLMSkillRequirement,
)

JD = (
    "We are hiring a Backend Engineer.\n\n"
    "Required:\n"
    "- 3+ years of Python experience.\n"
    "- PostgreSQL and Redis are required.\n"
    "- AWS Certified Solutions Architect is required.\n\n"
    "Nice to have:\n"
    "- Kafka experience is a plus.\n"
    "- Docker knowledge is preferred.\n\n"
    "Minimum of 3 years of professional experience."
)


def _document(text: str = JD) -> Document:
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


def _valid_requirements() -> LLMRequirements:
    return LLMRequirements(
        skills=[
            LLMSkillRequirement(
                name="Python",
                required=True,
                min_years=3,
                evidence=LLMEvidence(quote="3+ years of Python experience."),
            ),
            LLMSkillRequirement(
                name="PostgreSQL",
                required=True,
                evidence=LLMEvidence(quote="PostgreSQL and Redis are required."),
            ),
            LLMSkillRequirement(
                name="Kafka",
                required=False,
                evidence=LLMEvidence(quote="Kafka experience is a plus."),
            ),
            LLMSkillRequirement(
                name="Docker",
                required=False,
                evidence=LLMEvidence(quote="Docker knowledge is preferred."),
            ),
        ],
        min_years=LLMMinimumYears(
            value=3,
            evidence=LLMEvidence(quote="Minimum of 3 years of professional experience."),
        ),
        certifications=[
            LLMCertificationRequirement(
                name="AWS Certified Solutions Architect",
                required=True,
                evidence=LLMEvidence(quote="AWS Certified Solutions Architect is required."),
            )
        ],
    )


class FakeStructured:
    def __init__(self, model: "FakeModel") -> None:
        self._model = model

    async def ainvoke(self, messages):
        self._model.messages = messages
        if self._model.error is not None:
            raise self._model.error
        return {
            "raw": AIMessage(
                content="",
                usage_metadata={"input_tokens": 12, "output_tokens": 6, "total_tokens": 18},
            ),
            "parsed": self._model.result,
            "parsing_error": self._model.parsing_error,
        }


class FakeModel:
    model_name = "fake-requirements-model"

    def __init__(self, result, *, error: Exception | None = None, parsing_error=None) -> None:
        self.result = result
        self.error = error
        self.parsing_error = parsing_error
        self.messages = None

    def with_structured_output(self, schema, *, include_raw: bool = False):
        assert include_raw is True
        return FakeStructured(self)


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
        rows = await session.scalars(select(LLMCall).where(LLMCall.job_id == job_id))
        return list(rows)


async def test_a_valid_extraction_resolves_every_span(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    requirements = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_requirements())
    )

    assert requirements.prompt_versions == {"requirements": "p2"}
    by_name = {skill.name: skill for skill in requirements.skills}
    assert by_name["Python"].required is True
    assert by_name["Python"].min_years == 3
    assert by_name["Kafka"].required is False
    assert by_name["Docker"].required is False

    for skill in requirements.skills:
        span = JD[skill.evidence.char_start : skill.evidence.char_end]
        assert skill.name.lower() in span.lower()
        assert skill.evidence.artifact == "jd.txt"
        assert skill.evidence.span.startswith("chars ")

    assert requirements.min_years is not None
    assert requirements.min_years.value == 3
    assert (
        "3 years"
        in JD[requirements.min_years.evidence.char_start : requirements.min_years.evidence.char_end]
    )
    assert requirements.certifications[0].name == "AWS Certified Solutions Architect"
    assert requirements.certifications[0].required is True


async def test_a_nice_to_have_requirement_stays_not_required(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    requirements = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_requirements())
    )

    kafka = next(skill for skill in requirements.skills if skill.name == "Kafka")
    assert kafka.required is False


async def test_a_requirement_without_evidence_is_rejected(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    invalid = {
        "skills": [{"name": "Python", "required": True, "evidence": {"quote": ""}}],
        "min_years": None,
        "certifications": [],
    }

    with pytest.raises(RequirementsExtractionError):
        await extract_requirements(
            db, job_id=job_id, documents=[_document()], model=FakeModel(invalid)
        )


async def test_a_quote_that_is_not_in_the_jd_drops_the_requirement_and_names_it(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-050: the JD chain excludes the item, like the CV chain — a question, never a gap."""
    requirements = _valid_requirements()
    requirements.skills[0] = LLMSkillRequirement(
        name="Go", required=True, evidence=LLMEvidence(quote="Go is required.")
    )

    result = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(requirements)
    )

    assert "Go" not in {skill.name for skill in result.skills}
    assert any("'Go'" in warning and "requirements" in warning for warning in result.warnings)
    # The quote itself is never echoed.
    assert "Go is required" not in " ".join(result.warnings)


async def test_a_quote_that_does_not_contain_its_claim_drops_the_requirement(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    requirements = _valid_requirements()
    requirements.skills[0] = LLMSkillRequirement(
        name="Kubernetes",
        required=True,
        evidence=LLMEvidence(quote="3+ years of Python experience."),
    )

    result = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(requirements)
    )

    assert "Kubernetes" not in {skill.name for skill in result.skills}
    assert any("'Kubernetes'" in warning for warning in result.warnings)


async def test_the_overall_years_claim_is_resolved_from_the_jd_when_the_quote_does_not_locate(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-050: the code finds the JD's own span that states the number; the model explains."""
    requirements = _valid_requirements()
    requirements.min_years = LLMMinimumYears(
        value=3, evidence=LLMEvidence(quote="Minimum of three years of experience.")
    )

    result = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(requirements)
    )

    assert result.min_years is not None
    assert result.min_years.value == 3
    span = JD[result.min_years.evidence.char_start : result.min_years.evidence.char_end]
    assert "3" in span
    assert "year" in span.lower()


async def test_a_years_requirement_that_states_another_number_drops_the_item(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The quote has a number in it — but not the number the model claimed.

    "3+ years of Python" is not evidence for "10 years of Python". The item is **dropped** rather
    than accepted at the wrong number (T-050): the number is what the score uses.
    """
    requirements = _valid_requirements()
    requirements.skills[0] = LLMSkillRequirement(
        name="Python",
        required=True,
        min_years=10,
        evidence=LLMEvidence(quote="3+ years of Python experience."),
    )

    result = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(requirements)
    )

    assert "Python" not in {skill.name for skill in result.skills}
    assert any("'Python'" in warning for warning in result.warnings)


async def test_an_overall_years_requirement_that_states_another_number_is_dropped(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    requirements = _valid_requirements()
    requirements.min_years = LLMMinimumYears(
        value=10, evidence=LLMEvidence(quote="Minimum of 3 years of professional experience.")
    )

    result = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(requirements)
    )

    assert result.min_years is None
    assert any("overall experience minimum" in warning for warning in result.warnings)


async def test_the_call_is_recorded(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_requirements())
    )

    rows = await _calls(job_id)
    assert len(rows) == 1
    row = rows[0]
    assert row.ok is True
    assert row.step == "extract_requirements"
    assert row.model == "fake-requirements-model"
    assert row.input_tokens == 12
    assert row.output_tokens == 6
    assert row.cost_usd == 0


async def test_the_shape_is_deterministic(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    first = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_requirements())
    )
    second = await extract_requirements(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_requirements())
    )

    assert first.model_dump() == second.model_dump()


async def test_a_long_jd_is_cut_between_sections_and_says_so(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-063: the model is given whole sections, and the cut names what it left out."""
    text = JD + "\n\nPREFERRED\n\n" + "Experience with Kafka operations.\n" * 100
    limit = text.index("PREFERRED")
    model = FakeModel(_valid_requirements())

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(text)],
        model=model,
        max_chars=limit,
    )

    # The prompt ends where a section begins: the unread block is not half-quoted at the model.
    assert "Experience with Kafka operations." not in model.messages[-1].content
    assert requirements.warnings[0] == f"document_truncated:{len(text) - limit}"
    assert any(
        warning.startswith("document_unread:") and "PREFERRED" in warning
        for warning in requirements.warnings
    )


async def test_the_model_receives_the_labelled_jd(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-062's wiring on the JD side: the JD's own heading arrives as a section."""
    model = FakeModel(_valid_requirements())

    await extract_requirements(db, job_id=job_id, documents=[_document()], model=model)

    sent = model.messages[-1].content
    assert "[[section: Required]]" in sent
    # "Nice to have:" stays unlabelled: T-062's rule wants heading case (all caps or title case),
    # and "have" is a mixed-case content word — the detector invents no labels (manager-reviewed).
    assert "[[section: Nice to have]]" not in sent
    # The body is the JD's own words, required/nice-to-have wording included.
    assert strip_section_labels(sent) == JD
    assert "Nice to have:\n- Kafka experience is a plus." in sent


FLAG_JD = (
    "Backend Engineer role.\n\n"
    "REQUIRED\n"
    "- Python and PostgreSQL experience.\n"
    "- Kubernetes is essential.\n\n"
    "NICE TO HAVE\n"
    "- Kafka experience is a plus.\n"
    "- Docker knowledge.\n"
    "- Redis is required.\n"
)


def _flag_requirements() -> LLMRequirements:
    return LLMRequirements(
        skills=[
            LLMSkillRequirement(
                name="Python",
                required=True,
                evidence=LLMEvidence(quote="Python and PostgreSQL experience."),
            ),
            LLMSkillRequirement(
                name="Kubernetes",
                required=True,
                evidence=LLMEvidence(quote="Kubernetes is essential."),
            ),
            LLMSkillRequirement(
                name="Kafka",
                required=True,
                evidence=LLMEvidence(quote="Kafka experience is a plus."),
            ),
            LLMSkillRequirement(
                name="Docker",
                required=True,
                evidence=LLMEvidence(quote="Docker knowledge."),
            ),
            LLMSkillRequirement(
                name="Redis",
                required=False,
                evidence=LLMEvidence(quote="Redis is required."),
            ),
        ],
        min_years=None,
        certifications=[],
    )


async def test_the_jd_wording_overrides_the_models_flag_both_ways(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-067: two signals, one verdict — the keyword wins and the disagreement is named."""
    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(FLAG_JD)],
        model=FakeModel(_flag_requirements()),
    )

    by_name = {skill.name: skill for skill in requirements.skills}
    # The model said required; its own line says "a plus".
    assert by_name["Kafka"].required is False
    # The model said preferred; its own line says "required", even under "NICE TO HAVE".
    assert by_name["Redis"].required is True
    # A bare item under "NICE TO HAVE" inherits the heading's wording.
    assert by_name["Docker"].required is False
    # Agreement changes nothing: the heading and the line both say required.
    assert by_name["Python"].required is True
    assert by_name["Kubernetes"].required is True

    notes, rest = split_flag_overrides(requirements.warnings)
    assert rest == []
    assert set(notes) == {"Kafka", "Docker", "Redis"}
    assert "'Kafka' is not required" in notes["Kafka"]
    assert "a plus" in notes["Kafka"]
    assert "the model read it as required" in notes["Kafka"]
    assert "'Docker' is not required" in notes["Docker"]
    assert "NICE TO HAVE" in notes["Docker"]
    assert "'Redis' is required" in notes["Redis"]
    assert "the model read it as not required" in notes["Redis"]


async def test_no_keyword_leaves_the_models_verdict_alone(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The scan is a safety net, not the truth: no keyword, no override, no note."""
    text = "We build distributed systems.\n- Go experience.\n- Rust experience.\n"
    result = LLMRequirements(
        skills=[
            LLMSkillRequirement(
                name="Go", required=False, evidence=LLMEvidence(quote="Go experience.")
            ),
            LLMSkillRequirement(
                name="Rust", required=True, evidence=LLMEvidence(quote="Rust experience.")
            ),
        ],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db, job_id=job_id, documents=[_document(text)], model=FakeModel(result)
    )

    by_name = {skill.name: skill for skill in requirements.skills}
    assert by_name["Go"].required is False
    assert by_name["Rust"].required is True
    notes, rest = split_flag_overrides(requirements.warnings)
    assert notes == {}
    assert rest == []


async def test_a_provider_failure_is_safe(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    with pytest.raises(RequirementsExtractionError) as caught:
        await extract_requirements(
            db,
            job_id=job_id,
            documents=[_document()],
            model=FakeModel(_valid_requirements(), error=RuntimeError("secret-jd-marker")),
        )

    assert "secret-jd-marker" not in str(caught.value)
    rows = await _calls(job_id)
    assert rows[0].ok is False
    assert rows[0].error == "RuntimeError"


@pytest.mark.skipif(
    not get_settings().ai_worker_api_key,
    reason="no DeepSeek key in the environment",
)
async def test_a_live_extraction_produces_evidence(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    # T-029c: the repair pass must make five consecutive live runs survive a bad model turn.
    for _ in range(5):
        requirements = await extract_requirements(db, job_id=job_id, documents=[_document()])

        assert requirements.skills
        for skill in requirements.skills:
            assert (
                JD[skill.evidence.char_start : skill.evidence.char_end]
                .lower()
                .find(skill.name.lower())
                >= 0
            )
