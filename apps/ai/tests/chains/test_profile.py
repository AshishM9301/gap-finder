import uuid
from collections.abc import AsyncIterator

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chains.profile import ProfileExtractionError, extract_profile
from app.chains.support import ReadWindow, read_window, strip_section_labels
from app.core.config import get_settings
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.llm.pii import redact_text
from app.prompts.profile import profile_messages
from app.schemas.profile import (
    LLMCertification,
    LLMEducation,
    LLMEvidence,
    LLMJudgements,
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


# --- T-063: the span budget — what the model reads, and what it is told it did not ----------------

#: The skills at the very end of the long CV. A budget that cuts at 12 000 cannot see them.
TAIL_SKILLS = "Kubernetes, Terraform, Kafka, dbt, Airflow, Redis, FastAPI, PostgreSQL, Python, Go."


def _long_cv(total: int = 30_000) -> str:
    """A ~30 000-character CV whose **last** 1 000 characters carry the skills (T-063)."""
    head = "SUMMARY\n\nBackend engineer with eight years of experience.\n\nEXPERIENCE\n\n"
    line = "Built backend services in Python and PostgreSQL for internal teams.\n\n"
    tail = f"SKILLS\n\n{TAIL_SKILLS}\n"
    body = -(-(total - len(head) - len(tail)) // len(line))
    return head + line * body + tail


def _tail_profile() -> LLMProfile:
    return LLMProfile(
        skills=[
            LLMSkill(name="Kubernetes", evidence=LLMEvidence(quote=TAIL_SKILLS)),
            LLMSkill(name="Go", evidence=LLMEvidence(quote=TAIL_SKILLS)),
        ],
        roles=[
            LLMRole(
                title="Backend Engineer",
                employer="",
                evidence=LLMEvidence(quote="Backend engineer with eight years of experience."),
            )
        ],
        years=LLMYears(
            value=8,
            evidence=LLMEvidence(quote="Backend engineer with eight years of experience."),
        ),
        education=[],
        certifications=[],
    )


async def test_a_thirty_thousand_character_cv_is_read_whole(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The failure this fixes: the tail of a long CV was invisible, and its skills became gaps."""
    text = _long_cv()
    assert len(text) >= 30_000
    model = FakeModel(_tail_profile())

    profile = await extract_profile(db, job_id=job_id, documents=[_document(text)], model=model)

    # The model was **given** the tail: the message it received carries the last line of the CV...
    sent = model.messages[-1].content
    assert TAIL_SKILLS in sent
    # ...which the old budget could not have reached — this is why the test would fail before T-063.
    assert TAIL_SKILLS not in text[:12_000]

    # The claims the model made from that line are in the profile, with real spans.
    assert {skill.name for skill in profile.skills} == {"Kubernetes", "Go"}
    assert not any(warning.startswith("document_truncated:") for warning in profile.warnings)


async def test_a_document_under_the_budget_is_unchanged(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """Nothing moves for a short document: the same bytes, plus the label lines (T-062/T-063)."""
    model = FakeModel(_valid_profile())

    profile = await extract_profile(db, job_id=job_id, documents=[_document()], model=model)

    sent = model.messages[-1].content
    assert strip_section_labels(sent) == profile_messages(redact_text(DOCUMENT))[1].content
    assert "[[section:" in sent
    assert profile.warnings == []


# --- T-062's missing half: the labels reach the model's actual message ----------------------------


async def test_the_model_receives_the_labelled_document(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """At the call site, not just at the function: the prompt carries the sections (T-062)."""
    model = FakeModel(_valid_profile())

    await extract_profile(db, job_id=job_id, documents=[_document()], model=model)

    sent = model.messages[-1].content
    assert "[[section: SUMMARY]]" in sent
    assert "[[section: SKILLS]]" in sent
    assert "[[section: EXPERIENCE]]" in sent
    # The body is the document's own words: the labels are lines, not a rewrite.
    assert strip_section_labels(sent) == DOCUMENT


async def test_a_label_is_never_evidence_but_the_heading_is(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The two artifacts stay apart at the call site: the model cannot cite the tool's own line."""
    profile = _valid_profile()
    # The model quotes the label syntax instead of the document...
    profile.skills[0] = LLMSkill(
        name="Kubernetes", evidence=LLMEvidence(quote="[[section: SKILLS]]")
    )
    # ...and the heading itself, which is document text.
    profile.skills[1] = LLMSkill(name="SKILLS", evidence=LLMEvidence(quote="SKILLS"))

    result = await extract_profile(
        db, job_id=job_id, documents=[_document()], model=FakeModel(profile)
    )

    names = {skill.name for skill in result.skills}
    assert "Kubernetes" not in names
    assert any("'Kubernetes'" in warning for warning in result.warnings)
    assert "SKILLS" in names
    skill = next(item for item in result.skills if item.name == "SKILLS")
    assert DOCUMENT[skill.evidence.char_start : skill.evidence.char_end] == "SKILLS"


async def test_a_truncated_document_is_labelled_without_moving_the_cut(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-063's window and T-062's labels compose: same cut point, same `<n>`, plus the labels."""
    text = _sections_text()
    limit = text.index("EDUCATION")
    model = FakeModel(_sections_profile())

    profile = await extract_profile(
        db,
        job_id=job_id,
        documents=[_document(text)],
        model=model,
        max_chars=limit,
    )

    sent = model.messages[-1].content
    assert "[[section: SUMMARY]]" in sent
    assert "[[section: EXPERIENCE]]" in sent
    assert "EDUCATION" not in sent  # the dropped tail stays dropped
    assert strip_section_labels(sent) == text[:limit]  # the same cut T-063 chose
    assert profile.warnings[0] == f"document_truncated:{len(text) - limit}"


def _sections_text() -> str:
    return (
        "SUMMARY\n\n"
        "Backend engineer with five years of experience.\n\n"
        "EXPERIENCE\n\n"
        "Built services in Python.\n\n"
        "EDUCATION\n\n"
        "BSc Computer Science.\n\n"
        "CERTIFICATIONS\n\n"
        "AWS Certified Solutions Architect."
    )


def _sections_profile() -> LLMProfile:
    return LLMProfile(
        skills=[LLMSkill(name="Python", evidence=LLMEvidence(quote="Built services in Python."))],
        roles=[],
        years=LLMYears(
            value=5,
            evidence=LLMEvidence(quote="Backend engineer with five years of experience."),
        ),
        education=[],
        certifications=[],
    )


def test_the_cut_lands_between_sections_never_inside_a_claim() -> None:
    text = _sections_text()
    limit = text.index("EDUCATION")

    window = read_window(text, limit)

    assert isinstance(window, ReadWindow)
    assert window.text == text[:limit]
    assert window.cut_section is None  # nothing was cut in half
    assert window.dropped_sections == ("EDUCATION", "CERTIFICATIONS")
    assert window.dropped_chars == len(text) - limit


def test_a_section_bigger_than_the_whole_budget_is_cut_between_lines() -> None:
    """A section can be bigger than the budget: the cut is then a **line** break, never a word."""
    text = (
        "EXPERIENCE\n\n"
        + "Fixed a bug in the billing service.\n" * 60
        + "\nCERTIFICATIONS\n\nAWS Certified Solutions Architect."
    )

    window = read_window(text, 400)

    assert text.startswith(window.text)
    # The next character of the document is a line break: no line was half-read, and no word split.
    assert text[len(window.text)] == "\n"
    assert window.text.splitlines() == text.splitlines()[: len(window.text.splitlines())]
    assert window.cut_section == "EXPERIENCE"
    assert window.dropped_sections == ("CERTIFICATIONS",)


def test_the_warning_says_how_much_and_what_kind() -> None:
    text = _sections_text()
    window = read_window(text, text.index("EDUCATION"))

    warnings = window.warnings(document="your resume")

    assert warnings[0] == f"document_truncated:{window.dropped_chars}"
    assert warnings[1] == (
        "document_unread:2 whole sections of your resume were not read (EDUCATION, CERTIFICATIONS)"
    )


def test_a_cut_inside_a_section_names_that_section() -> None:
    text = (
        "EXPERIENCE\n\n"
        + "Fixed a bug in the billing service.\n" * 60
        + "\nCERTIFICATIONS\n\nAWS Certified Solutions Architect."
    )

    warnings = read_window(text, 400).warnings(document="your resume")

    assert any("the section 'EXPERIENCE'" in warning for warning in warnings)
    assert any("1 whole section" in warning and "CERTIFICATIONS" in warning for warning in warnings)


async def test_the_chain_reports_the_dropped_sections_it_was_told_about(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """End to end: the warning the payload will carry comes out of the chain (T-048's channel)."""
    text = _sections_text()
    profile = await extract_profile(
        db,
        job_id=job_id,
        documents=[_document(text)],
        model=FakeModel(_sections_profile()),
        max_chars=text.index("EDUCATION"),
    )

    assert profile.warnings[0].startswith("document_truncated:")
    assert any(
        warning.startswith("document_unread:") and "EDUCATION" in warning
        for warning in profile.warnings
    )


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


# --- T-066: the ambiguity triage and the judgement call ------------------------------------------


class ScriptedStructured:
    def __init__(self, model: "ScriptedModel", schema) -> None:
        self._model = model
        self._schema = schema

    async def ainvoke(self, messages):
        self._model.calls.append((self._schema, messages))
        result = self._model.responses[self._schema]
        return {
            "raw": AIMessage(
                content="",
                usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            ),
            "parsed": result,
            "parsing_error": None,
        }


class ScriptedModel:
    """One result per schema: the profile turn and the judgement turn are different calls."""

    model_name = "fake-judge"

    def __init__(self, responses) -> None:
        self.responses = responses
        self.calls: list[tuple[object, object]] = []

    def with_structured_output(self, schema, *, include_raw: bool = False):
        assert include_raw is True
        return ScriptedStructured(self, schema)


NEGATED_DOCUMENT = (
    "SUMMARY\n\n"
    "Backend engineer with five years of experience.\n\n"
    "EXPERIENCE\n\n"
    "I have never used Kubernetes.\n\n"
    "SKILLS\n\n"
    "PostgreSQL.\n"
)


def _negated_profile() -> LLMProfile:
    return LLMProfile(
        skills=[
            LLMSkill(
                name="Kubernetes",
                evidence=LLMEvidence(quote="I have never used Kubernetes."),
            ),
            LLMSkill(name="PostgreSQL", evidence=LLMEvidence(quote="PostgreSQL.")),
        ],
        roles=[
            LLMRole(
                title="Backend Engineer",
                employer="Acme",
                evidence=LLMEvidence(quote="Backend engineer with five years of experience."),
            )
        ],
        years=LLMYears(
            value=5,
            evidence=LLMEvidence(quote="Backend engineer with five years of experience."),
        ),
        education=[],
        certifications=[],
    )


def _judgement_prompt(model: ScriptedModel) -> str:
    for schema, messages in model.calls:
        if schema is LLMJudgements:
            return str(messages[-1].content)
    raise AssertionError("the judgement call was never made")


async def test_a_negated_skill_is_excluded_and_named(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The failure T-066 exists for: "I have never used Kubernetes" must not be a matched skill."""
    model = ScriptedModel(
        {
            LLMProfile: _negated_profile(),
            LLMJudgements: {"judgements": [{"index": 1, "strength": "negated"}]},
        }
    )

    profile = await extract_profile(
        db, job_id=job_id, documents=[_document(NEGATED_DOCUMENT)], model=model
    )

    assert {skill.name for skill in profile.skills} == {"PostgreSQL"}
    warning = next(warning for warning in profile.warnings if "'Kubernetes'" in warning)
    assert "denies it" in warning and "negation" in warning
    # The sentence is never echoed into the warning.
    assert "never used" not in warning
    # The judgement prompt carries the claim and its own sentence, not the whole document.
    prompt = _judgement_prompt(model)
    assert "Kubernetes" in prompt
    assert "I have never used Kubernetes." in prompt
    # One judgement call, on the judge role, with its own step name.
    rows = await _calls(job_id)
    steps = sorted(row.step for row in rows)
    assert steps == ["extract_profile", "judge_ambiguity"]
    judge_row = next(row for row in rows if row.step == "judge_ambiguity")
    assert judge_row.role == "judge"
    assert judge_row.ok is True


async def test_the_judgement_prompt_is_far_smaller_than_the_document(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """Only the ambiguous sentence goes to the judge — the document stays where it is."""
    filler = "Built backend services for internal teams. "
    text = (
        "Backend engineer with five years of experience. "
        + filler * 800
        + "I have never used Kubernetes."
    )
    assert len(text) > 30_000
    model = ScriptedModel(
        {
            LLMProfile: LLMProfile(
                skills=[
                    LLMSkill(
                        name="Kubernetes",
                        evidence=LLMEvidence(quote="I have never used Kubernetes."),
                    )
                ],
                roles=[
                    LLMRole(
                        title="Backend Engineer",
                        evidence=LLMEvidence(
                            quote="Backend engineer with five years of experience."
                        ),
                    )
                ],
                years=LLMYears(
                    value=5,
                    evidence=LLMEvidence(quote="Backend engineer with five years of experience."),
                ),
                education=[],
                certifications=[],
            ),
            LLMJudgements: {"judgements": [{"index": 1, "strength": "negated"}]},
        }
    )

    await extract_profile(db, job_id=job_id, documents=[_document(text)], model=model)

    prompt = _judgement_prompt(model)
    assert len(prompt) < 2_000
    assert len(prompt) * 10 < len(text)
    # The ordinary lines are absent: the judge sees the ambiguous sentence and nothing else.
    assert "Built backend services" not in prompt
    assert "I have never used Kubernetes." in prompt


async def test_a_document_with_no_ambiguous_span_makes_no_judgement_call(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The triage is the gate: no ambiguity, no call — the ledger proves it."""
    model = ScriptedModel({LLMProfile: _valid_profile()})

    profile = await extract_profile(db, job_id=job_id, documents=[_document()], model=model)

    assert [schema for schema, _messages in model.calls] == [LLMProfile]
    rows = await _calls(job_id)
    assert len(rows) == 1
    assert rows[0].step == "extract_profile"
    assert profile.prompt_versions == {"profile": "p2"}


async def test_a_mentioned_skill_is_kept_with_its_verdict_on_the_span(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """`mentioned` is not `evidenced`, but it is not disqualifying: the verdict rides on it."""
    document = (
        "SUMMARY\n\n"
        "Backend engineer with five years of experience.\n\n"
        "EXPERIENCE\n\n"
        "At the Senior engineer meetup I learned about Kubernetes.\n\n"
        "SKILLS\n\n"
        "PostgreSQL.\n"
    )
    profile_result = LLMProfile(
        skills=[
            LLMSkill(
                name="Kubernetes",
                evidence=LLMEvidence(
                    quote="At the Senior engineer meetup I learned about Kubernetes."
                ),
            ),
            LLMSkill(name="PostgreSQL", evidence=LLMEvidence(quote="PostgreSQL.")),
        ],
        roles=[],
        years=LLMYears(
            value=5,
            evidence=LLMEvidence(quote="Backend engineer with five years of experience."),
        ),
        education=[],
        certifications=[],
    )
    model = ScriptedModel(
        {
            LLMProfile: profile_result,
            LLMJudgements: {"judgements": [{"index": 1, "strength": "mentioned"}]},
        }
    )

    result = await extract_profile(db, job_id=job_id, documents=[_document(document)], model=model)

    skill = next(item for item in result.skills if item.name == "Kubernetes")
    assert skill.evidence.judgement is not None
    assert skill.evidence.judgement.strength == "mentioned"
    assert skill.evidence.judgement.trigger == "title"
    assert result.prompt_versions == {"profile": "p2", "judgement": "j1"}
    assert not any("'Kubernetes'" in warning for warning in result.warnings)


async def test_an_unanswered_span_is_excluded_and_named(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """A verdict that never arrives is not a pass: the same exclusion policy as a bad quote."""
    model = ScriptedModel({LLMProfile: _negated_profile(), LLMJudgements: {"judgements": []}})

    profile = await extract_profile(
        db, job_id=job_id, documents=[_document(NEGATED_DOCUMENT)], model=model
    )

    assert {skill.name for skill in profile.skills} == {"PostgreSQL"}
    warning = next(warning for warning in profile.warnings if "'Kubernetes'" in warning)
    assert "did not resolve" in warning


def test_the_report_carries_the_judgement_beside_the_match() -> None:
    """The payload keeps its keys plus `judgements`, and each verdict names its span (T-066)."""
    from app.analysis import build_report, catalogue_certs, certification_report
    from app.analysis.narrative import Narrative
    from app.analysis.report import REPORT_KEYS
    from app.catalog.seed import build_catalog
    from app.matching import Canonicaliser, build_match_table
    from app.schemas.profile import CandidateProfile, Evidence, Judgement, Skill, YearsOfExperience
    from app.schemas.requirements import Requirements, SkillRequirement
    from app.scoring import score_match_table

    cv = (
        "Python engineer with five years of experience. "
        "At the Senior engineer meetup I learned about Kubernetes."
    )
    jd = "Required: Python and Kubernetes."
    catalogue = build_catalog()

    def evidence(needle: str, artifact: str) -> Evidence:
        start = cv.index(needle)
        return Evidence(
            artifact=artifact,
            span=f"chars {start}-{start + len(needle)}",
            char_start=start,
            char_end=start + len(needle),
            page=1,
        )

    kubernetes = evidence("Kubernetes", "cv.pdf").model_copy(
        update={"judgement": Judgement(strength="mentioned", trigger="title")}
    )
    profile = CandidateProfile(
        skills=[
            Skill(name="Python", evidence=evidence("Python", "cv.pdf")),
            Skill(name="Kubernetes", evidence=kubernetes),
        ],
        roles=[],
        years=YearsOfExperience(value=5, evidence=evidence("five years", "cv.pdf")),
    )
    requirements = Requirements(
        skills=[
            SkillRequirement(name="Python", required=True, evidence=evidence("Python", "jd.txt")),
            SkillRequirement(
                name="Kubernetes", required=True, evidence=evidence("Kubernetes", "jd.txt")
            ),
        ],
        min_years=None,
        certifications=[],
    )
    table = build_match_table(
        profile=profile, requirements=requirements, canonicaliser=Canonicaliser(catalogue)
    )
    payload = build_report(
        job_id=uuid.uuid4(),
        table=table,
        score=score_match_table(table),
        certification=certification_report(
            requirements=requirements,
            profile=profile,
            catalogue=catalogue_certs(catalogue),
            jd_text=jd,
        ),
        narrative=Narrative(fit_summary="A plain read.", tips=[]),
        catalogue_rows=catalogue,
        cv_text=cv,
        jd_text=jd,
        models={"worker": "fake-worker"},
    )

    assert set(payload) == REPORT_KEYS
    assert "judgements" in REPORT_KEYS
    assert payload["judgements"] == [
        {
            "skill": "kubernetes",
            "strength": "mentioned",
            "trigger": "title",
            "doc_evidence": "Kubernetes",
        }
    ]
    # The match itself is unchanged by the verdict: it is still a matched requirement.
    assert "kubernetes" in {entry["skill"] for entry in payload["matched"]}
