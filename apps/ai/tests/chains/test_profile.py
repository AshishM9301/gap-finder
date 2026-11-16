import uuid
from collections.abc import AsyncIterator

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.profile import ProfileExtractionError, extract_profile
from app.core.config import get_settings
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.schemas.profile import (
    LLMCertification,
    LLMEducation,
    LLMEvidence,
    LLMProfile,
    LLMRole,
    LLMSkill,
    LLMYears,
)

DOCUMENT = (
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


def _document(text: str = DOCUMENT) -> Document:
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
                evidence=LLMEvidence(quote="AWS Certified Solutions Architect."),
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
                usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            ),
            "parsed": self._model.result,
            "parsing_error": self._model.parsing_error,
        }


class FakeModel:
    model_name = "fake-model"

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
    profile = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_profile())
    )

    assert profile.prompt_versions == {"profile": "p2"}
    assert {skill.name for skill in profile.skills} == {"Python", "PostgreSQL"}
    for skill in profile.skills:
        assert (
            DOCUMENT[skill.evidence.char_start : skill.evidence.char_end]
            .lower()
            .find(skill.name.lower())
            >= 0
        )
        assert skill.evidence.artifact == "cv.pdf"
        assert skill.evidence.page == 1
        assert skill.evidence.span.startswith("chars ")

    assert profile.roles[0].title == "Backend Engineer"
    assert profile.years.value == 5
    assert profile.years.evidence.span
    assert profile.education[0].institution == "University of X"
    assert profile.certifications[0].name == "AWS Certified Solutions Architect"


async def test_the_call_is_recorded_in_llm_calls(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_profile())
    )

    rows = await _calls(job_id)
    assert len(rows) == 1
    row = rows[0]
    assert row.ok is True
    assert row.model == "fake-model"
    assert row.role == "worker"
    assert row.provider == "deepseek"
    assert row.input_tokens == 10
    assert row.output_tokens == 5
    assert row.cost_usd == 0


async def test_a_provider_failure_records_the_class_and_raises_a_safe_error(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    model = FakeModel(_valid_profile(), error=RuntimeError("sk-secret in the URL"))

    with pytest.raises(ProfileExtractionError) as caught:
        await extract_profile(db, job_id=job_id, documents=[_document()], model=model)

    assert "sk-secret" not in str(caught.value)
    rows = await _calls(job_id)
    # T-029c: the provider failure gets one retry, so the audit shows both attempts.
    assert len(rows) == 2
    assert [row.ok for row in rows] == [False, False]
    assert {row.error for row in rows} == {"RuntimeError"}


async def test_a_field_without_evidence_is_rejected(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    invalid = {
        "skills": [{"name": "Python", "evidence": {"quote": ""}}],
        "roles": [],
        "years": {"value": 5, "evidence": {"quote": "Backend Engineer at Acme (2019-2024)."}},
        "education": [],
        "certifications": [],
    }

    with pytest.raises(ProfileExtractionError):
        await extract_profile(db, job_id=job_id, documents=[_document()], model=FakeModel(invalid))


async def test_a_quote_that_is_not_in_the_document_drops_the_item_and_names_it(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-047: an item we cannot cite is excluded and named — it must not kill the analysis."""
    profile = _valid_profile()
    profile.skills[0] = LLMSkill(name="Go", evidence=LLMEvidence(quote="Go is my main language."))

    result = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(profile)
    )

    assert {skill.name for skill in result.skills} == {"PostgreSQL"}
    assert any("'Go'" in warning and "skills" in warning for warning in result.warnings), (
        result.warnings
    )
    # The quote itself is never echoed, so a bad citation cannot leak into a message.
    assert "Go is my main language" not in " ".join(result.warnings)


async def test_a_quote_that_does_not_contain_its_claim_drops_the_item_and_names_it(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The manager's reproduction: a role title in `skills`, with a quote about something else."""
    profile = _valid_profile()
    profile.skills[0] = LLMSkill(
        name="Application Developer",
        evidence=LLMEvidence(quote="Python engineer with five years of experience."),
    )

    result = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(profile)
    )

    assert {skill.name for skill in result.skills} == {"PostgreSQL"}
    assert any("'Application Developer'" in warning for warning in result.warnings)
    # The rest of the profile survives: one bad label out of many is not the whole analysis.
    assert result.roles[0].title == "Backend Engineer"
    assert result.years.value == 5
    assert result.certifications[0].name == "AWS Certified Solutions Architect"


async def test_an_empty_document_fails_loudly(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    with pytest.raises(ProfileExtractionError) as caught:
        await extract_profile(
            db,
            job_id=job_id,
            documents=[_document("   \n\n  ")],
            model=FakeModel(_valid_profile()),
        )

    assert str(caught.value) == "The document has no text to profile."


async def test_the_years_claim_is_resolved_from_the_document_when_the_quote_does_not_locate(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-050: the code finds the document's own line that states the number; the model explains."""
    profile = _valid_profile()
    profile.years = LLMYears(
        value=5, evidence=LLMEvidence(quote="Five years in backend engineering elsewhere.")
    )

    result = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(profile)
    )

    assert result.years.value == 5
    span = DOCUMENT[result.years.evidence.char_start : result.years.evidence.char_end]
    assert "five" in span.lower()
    assert "year" in span.lower()
    # The rest of the profile is untouched by the years detour.
    assert {skill.name for skill in result.skills} == {"Python", "PostgreSQL"}


async def test_the_years_claim_still_fails_when_the_document_states_no_number(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The one remaining fatal path: a document that never states the number cannot evidence it."""
    text = "SUMMARY\n\nBackend engineer at Acme.\n\nEDUCATION\n\nBSc Computer Science."

    with pytest.raises(ProfileExtractionError) as caught:
        await extract_profile(
            db, job_id=job_id, documents=[_document(text)], model=FakeModel(_valid_profile())
        )

    assert str(caught.value) == "The model cited evidence that is not in the document."


async def test_a_blank_quote_drops_the_item_and_names_it(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """A whitespace-only quote cites nothing: the item goes, the profile still returns."""
    profile = _valid_profile()
    profile.skills[0] = LLMSkill(name="Python", evidence=LLMEvidence(quote="   "))

    result = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(profile)
    )

    assert {skill.name for skill in result.skills} == {"PostgreSQL"}
    assert any("'Python'" in warning for warning in result.warnings)


async def test_the_shape_is_deterministic(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    first = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_profile())
    )
    second = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(_valid_profile())
    )

    assert first.model_dump() == second.model_dump()


async def test_a_long_document_is_truncated_with_a_warning(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    text = DOCUMENT + "\n\n" + ("filler line. " * 100)
    profile = await extract_profile(
        db,
        job_id=job_id,
        documents=[_document(text)],
        model=FakeModel(_valid_profile()),
        max_chars=60,
    )

    assert any(warning.startswith("document_truncated:") for warning in profile.warnings)


@pytest.mark.skipif(
    not get_settings().ai_worker_api_key,
    reason="no DeepSeek key in the environment",
)
async def test_a_live_extraction_produces_evidence(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    # T-029c: the repair pass must make five consecutive live runs survive a bad model turn.
    for _ in range(5):
        profile = await extract_profile(db, job_id=job_id, documents=[_document()])

        assert profile.skills
        for skill in profile.skills:
            assert (
                DOCUMENT[skill.evidence.char_start : skill.evidence.char_end]
                .lower()
                .find(skill.name.lower())
                >= 0
            )


#: Resume-shaped on purpose (T-047/T-050): wrapped runs, a line break with no separator, a
#: letter-spaced heading, an em dash, abbreviations, "5+ years", a job title that looks like a
#: skill, and one skill the catalogue cannot name.
RESUME_SHAPED = (
    "Fictional resume for the live chain check.\n\n"
    "Application Developer at Web Spiders \u2014 Kolkata (2019-2024).\n\n"
    "Built mobile apps with React Native - dependencies (custom SDKs,\n"
    "deep-link customisation) shipped to both stores.\n\n"
    "A B O U T  M E\n"
    "Passionate full-stack and mobile developer with 5+ years of experience.\n\n"
    "School of Mechanical Engineering, KIIT\n"
    "Jul 2017 \u2013 Jun 2021\n"
    "Bachelor of Technology, Mechanical Engineering\n\n"
    "Stack: Postgres, K8s, JS, and Underwater Origami.\n"
)


@pytest.mark.skipif(
    not get_settings().ai_worker_api_key,
    reason="no DeepSeek key in the environment",
)
async def test_a_live_resume_shaped_extraction_cites_its_own_words(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """Five consecutive runs: a real resume must never end the analysis (T-050)."""
    for _ in range(5):
        profile = await extract_profile(db, job_id=job_id, documents=[_document(RESUME_SHAPED)])

        assert profile.skills or profile.roles
        for skill in profile.skills:
            span = RESUME_SHAPED[skill.evidence.char_start : skill.evidence.char_end]
            assert skill.name.lower() in span.lower(), skill.name
        for role in profile.roles:
            span = RESUME_SHAPED[role.evidence.char_start : role.evidence.char_end]
            assert role.title.lower() in span.lower(), role.title
        assert profile.years.evidence.char_start < profile.years.evidence.char_end
