"""T-025/T-068: the JD chain — one model call, a line reference per claim, code-resolved spans.

T-068 changed what the model is asked for: the **complete requirement list with a flag and a line
reference**, and **no quotes**. The code finds every span in the document's own text, so the
copy-paste failure class is gone and the completeness cross-check can add a requirement the model
missed. These tests stub the model; the live test at the bottom carries the "five in a row" burden.
"""

import uuid
from collections.abc import AsyncIterator

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.seed import build_catalog
from app.chains.requirements import RequirementsExtractionError, extract_requirements
from app.chains.support import numbered_text, pages_from_documents, strip_line_numbers
from app.core.config import get_settings
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.matching import Canonicaliser
from app.matching.canonicalise import scan_document
from app.matching.models import split_flag_overrides
from app.prompts.requirements import REQUIREMENTS_SYSTEM_PROMPT
from app.schemas.requirements import (
    LLMCertificationRequirement,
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

#: The completeness cross-check reads a catalogue. Most tests pass an **empty** one so their result
#: does not depend on whether the local database happens to be seeded; the cross-check has its own
#: tests below with a catalogue chosen for the case. Production loads the real table.
NO_CATALOGUE = Canonicaliser([])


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


def _line_bounds(text: str, line: int) -> tuple[int, int]:
    """The offsets of the 1-based `line` in `text` (the test's own reading, not the chain's)."""
    start = 0
    for _ in range(line - 1):
        start = text.index("\n", start) + 1
    end = text.find("\n", start)
    return start, len(text) if end == -1 else end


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
            LLMSkillRequirement(
                name="Docker",
                required=False,
                line=10,
            ),
        ],
        min_years=LLMMinimumYears(
            value=3,
            line=12,
        ),
        certifications=[
            LLMCertificationRequirement(
                name="AWS Certified Solutions Architect",
                required=True,
                line=6,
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
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=NO_CATALOGUE,
    )

    assert requirements.prompt_versions == {"requirements": "p4"}
    by_name = {skill.name: skill for skill in requirements.skills}
    assert set(by_name) == {"Python", "PostgreSQL", "Kafka", "Docker"}
    assert by_name["Python"].required is True
    assert by_name["Python"].min_years == 3
    assert by_name["Kafka"].required is False
    assert by_name["Docker"].required is False
    # Nothing was excluded, overridden or added: the model's list is complete and the code agrees.
    assert requirements.warnings == []

    # Every span is the document's own text, taken from the line the model named (T-068).
    for name, line in (("Python", 4), ("PostgreSQL", 5), ("Kafka", 9), ("Docker", 10)):
        skill = by_name[name]
        start, end = _line_bounds(JD, line)
        assert start <= skill.evidence.char_start < skill.evidence.char_end <= end
        assert name.lower() in JD[skill.evidence.char_start : skill.evidence.char_end].lower()
        assert skill.evidence.artifact == "jd.txt"
        assert skill.evidence.span.startswith("chars ")

    # A numbered claim cites the **whole line** that states the number: the pairing is visible.
    python = by_name["Python"]
    assert JD[python.evidence.char_start : python.evidence.char_end] == (
        "- 3+ years of Python experience."
    )

    assert requirements.min_years is not None
    assert requirements.min_years.value == 3
    assert (
        JD[requirements.min_years.evidence.char_start : requirements.min_years.evidence.char_end]
        == "Minimum of 3 years of professional experience."
    )

    assert len(requirements.certifications) == 1
    certification = requirements.certifications[0]
    assert certification.name == "AWS Certified Solutions Architect"
    assert certification.required is True
    assert JD[certification.evidence.char_start : certification.evidence.char_end] == (
        "AWS Certified Solutions Architect"
    )


async def test_a_requirement_listed_twice_is_counted_once_and_named(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-074: the chain owns the warning — it is the route to the report — and emits it once."""
    requirements = _valid_requirements()
    requirements.skills.append(LLMSkillRequirement(name="Docker", required=False, line=10))

    result = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(requirements),
        canonicaliser=NO_CATALOGUE,
    )

    assert [skill.name for skill in result.skills].count("Docker") == 1
    repeated = [note for note in result.warnings if "Docker" in note and "twice" in note]
    assert len(repeated) == 1
    assert "'Docker'" in repeated[0] and "once" in repeated[0]


async def test_a_nice_to_have_requirement_stays_not_required(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=NO_CATALOGUE,
    )

    kafka = next(skill for skill in requirements.skills if skill.name == "Kafka")
    assert kafka.required is False


# --- the contract: a line, never a quote ---------------------------------------------------------


def test_the_structured_output_has_no_quote_or_evidence_field() -> None:
    """T-068: the model cannot copy text, because the schema has nowhere to put it."""
    for schema in (LLMSkillRequirement, LLMCertificationRequirement, LLMMinimumYears):
        assert "quote" not in schema.model_fields
        assert "evidence" not in schema.model_fields
        assert "line" in schema.model_fields

    dumped = LLMSkillRequirement(name="Python", required=True, line=4).model_dump()
    assert dumped == {"name": "Python", "required": True, "min_years": None, "line": 4}


def test_the_prompt_prints_the_number_beside_the_line() -> None:
    """T-068 R1: the model reads a number off; it must not be told to count one."""
    assert "number printed beside" in REQUIREMENTS_SYSTEM_PROMPT
    assert "Read the number off; do not count lines." in REQUIREMENTS_SYSTEM_PROMPT
    assert "Count the document's own lines" not in REQUIREMENTS_SYSTEM_PROMPT
    assert "[[section: ...]]" in REQUIREMENTS_SYSTEM_PROMPT
    assert "verbatim quote" not in REQUIREMENTS_SYSTEM_PROMPT
    assert "Never quote the JD" in REQUIREMENTS_SYSTEM_PROMPT
    # The rules that survived: keep names as written, flag from the JD's wording, be complete.
    assert "do not canonicalise" in REQUIREMENTS_SYSTEM_PROMPT
    assert "must have" in REQUIREMENTS_SYSTEM_PROMPT
    assert "nice to have" in REQUIREMENTS_SYSTEM_PROMPT
    assert "completeness matters" in REQUIREMENTS_SYSTEM_PROMPT


def test_the_number_beside_a_line_is_that_lines_own_number() -> None:
    """The number the model sees is the line's own 1-based document number (T-068 R1)."""
    prompt, mapping = numbered_text(JD)
    lines = prompt.split("\n")
    document = JD.split("\n")
    assert len(lines) == len(mapping)

    numbered = [(line, m) for line, m in zip(lines, mapping, strict=True) if m is not None]
    for expected, (line, document_line) in enumerate(numbered, start=1):
        assert document_line == expected - 1
        content = document[expected - 1]
        rendered = f"{expected:>4} | {content}" if content else f"{expected:>4} |"
        assert line == rendered

    # An annotation line keeps its own line and carries no number.
    annotations = [line for line, m in zip(lines, mapping, strict=True) if m is None]
    assert annotations
    for line in annotations:
        assert line.startswith("[[section: ")
        assert not line.lstrip()[:1].isdigit()

    # Stripping the numbers and the annotations returns the document, byte for byte.
    assert strip_line_numbers(prompt) == JD


async def test_a_requirement_without_a_line_reference_is_rejected(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    invalid = {
        "skills": [{"name": "Python", "required": True}],
        "min_years": None,
        "certifications": [],
    }

    with pytest.raises(RequirementsExtractionError) as caught:
        await extract_requirements(
            db,
            job_id=job_id,
            documents=[_document()],
            model=FakeModel(invalid),
            canonicaliser=NO_CATALOGUE,
        )

    assert str(caught.value) == "The model did not return valid requirements."


async def test_a_name_the_jd_never_writes_is_dropped_and_named(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-050: the JD chain excludes the item, like the CV chain — a question, never a gap."""
    requirements = _valid_requirements()
    requirements.skills[0] = LLMSkillRequirement(name="Go", required=True, line=4)

    result = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(requirements),
        canonicaliser=NO_CATALOGUE,
    )

    assert "Go" not in {skill.name for skill in result.skills}
    assert any("'Go'" in warning and "requirements" in warning for warning in result.warnings)
    # The document's line is never echoed into the warning.
    assert not any("3+ years of Python" in warning for warning in result.warnings)


async def test_a_wrong_line_number_still_finds_the_name_in_the_document(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The reference is a hint: a wrong number must not lose a real requirement."""
    requirements = _valid_requirements()
    requirements.skills[0] = LLMSkillRequirement(name="Redis", required=True, line=1)

    result = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(requirements),
        canonicaliser=NO_CATALOGUE,
    )

    redis = next(skill for skill in result.skills if skill.name == "Redis")
    assert JD[redis.evidence.char_start : redis.evidence.char_end] == "Redis"
    start, end = _line_bounds(JD, 5)
    assert start <= redis.evidence.char_start < redis.evidence.char_end <= end


async def test_the_line_picks_the_right_occurrence_of_a_name(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """A name written twice: the line decides which occurrence is the evidence."""
    text = "Required:\n- Python experience.\n\nNice to have:\n- Python scripting is a plus.\n"
    result = LLMRequirements(
        skills=[LLMSkillRequirement(name="Python", required=False, line=5)],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(text)],
        model=FakeModel(result),
        canonicaliser=NO_CATALOGUE,
    )

    python = requirements.skills[0]
    first = text.index("Python")
    second = text.index("Python", first + 1)
    assert python.evidence.char_start == second
    assert text[python.evidence.char_start : python.evidence.char_end] == "Python"


async def test_an_out_of_range_line_still_finds_the_name(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    requirements = _valid_requirements()
    requirements.skills[0] = LLMSkillRequirement(name="Python", required=True, min_years=3, line=99)

    result = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(requirements),
        canonicaliser=NO_CATALOGUE,
    )

    python = next(skill for skill in result.skills if skill.name == "Python")
    span = JD[python.evidence.char_start : python.evidence.char_end]
    assert span == "- 3+ years of Python experience."


async def test_an_overall_years_line_that_does_not_state_the_number_falls_back_to_the_jd(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-050: the code finds the JD's own line that states the number; the model explains."""
    requirements = _valid_requirements()
    requirements.min_years = LLMMinimumYears(value=3, line=1)

    result = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(requirements),
        canonicaliser=NO_CATALOGUE,
    )

    assert result.min_years is not None
    assert result.min_years.value == 3
    span = JD[result.min_years.evidence.char_start : result.min_years.evidence.char_end]
    assert "3" in span
    assert "year" in span.lower()


async def test_a_years_requirement_that_states_another_number_drops_the_item(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The line states "3+ years of Python"; the claim is 10 years, so the item is dropped.

    The number is what the score uses, so an unsupported number is worse than a named question
    (T-050).
    """
    requirements = _valid_requirements()
    requirements.skills[0] = LLMSkillRequirement(
        name="Python",
        required=True,
        min_years=10,
        line=4,
    )

    result = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(requirements),
        canonicaliser=NO_CATALOGUE,
    )

    assert "Python" not in {skill.name for skill in result.skills}
    assert any("'Python'" in warning for warning in result.warnings)


async def test_an_overall_years_requirement_that_states_another_number_is_dropped(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    requirements = _valid_requirements()
    requirements.min_years = LLMMinimumYears(value=10, line=12)

    result = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(requirements),
        canonicaliser=NO_CATALOGUE,
    )

    assert result.min_years is None
    assert any("overall experience minimum" in warning for warning in result.warnings)


# --- the completeness cross-check (T-068) --------------------------------------------------------


def _catalogue(*terms: tuple[str, str]) -> Canonicaliser:
    return Canonicaliser(
        [
            {"skill": skill, "display_name": display, "aliases": [display]}
            for skill, display in terms
        ]
    )


async def test_a_catalogue_skill_the_model_omits_is_added_and_named(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """A dropped requirement is a missed gap: the scan adds it from the document's own span."""
    catalogue = _catalogue(("python", "Python"), ("postgresql", "PostgreSQL"), ("redis", "Redis"))

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=catalogue,
    )

    by_name = {skill.name: skill for skill in requirements.skills}
    # The model never listed Redis; the JD names it on the same line as PostgreSQL.
    assert "Redis" in by_name
    redis = by_name["Redis"]
    assert redis.required is True
    assert redis.min_years is None
    assert JD[redis.evidence.char_start : redis.evidence.char_end] == "Redis"
    assert any(
        "'Redis'" in warning and "Added" in warning and "job requirements" in warning
        for warning in requirements.warnings
    )


async def test_a_listed_skill_is_not_added_twice(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    catalogue = _catalogue(("python", "Python"), ("postgresql", "PostgreSQL"), ("redis", "Redis"))

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=catalogue,
    )

    names = [skill.name for skill in requirements.skills]
    assert names.count("Python") == 1
    assert names.count("PostgreSQL") == 1
    assert not any(warning.startswith("Added 'Python'") for warning in requirements.warnings)


async def test_every_catalogue_alias_in_the_jd_appears_in_the_requirements(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The Done-when, literally: the list is complete against the real catalogue.

    The model drops Redis (it only lists Python/PostgreSQL/Kafka/Docker); the deterministic scan
    names every catalogue skill the JD writes, and the requirements must cover **all** of them.
    """
    catalogue = Canonicaliser(build_catalog())
    pages, full_text = pages_from_documents([_document()])
    scanned = scan_document(full_text, catalogue, pages=pages)
    assert scanned.skills  # the fixture really names catalogue skills

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=catalogue,
    )

    covered = {
        hit.skill
        for requirement in requirements.skills
        if (hit := catalogue.canonicalise(requirement.name)) is not None
    }
    assert {skill.canonical for skill in scanned.skills} <= covered


async def test_the_completeness_scan_reads_only_the_window_the_model_read(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-063 + T-068: a requirement cannot be added from text the report says was never read."""
    text = "Required:\n- Python experience.\n\nPREFERRED\n\n- Redis experience.\n"
    catalogue = _catalogue(("python", "Python"), ("redis", "Redis"))
    model = LLMRequirements(
        skills=[LLMSkillRequirement(name="Python", required=True, line=2)],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(text)],
        model=FakeModel(model),
        max_chars=text.index("PREFERRED"),
        canonicaliser=catalogue,
    )

    names = {skill.name for skill in requirements.skills}
    assert "Python" in names
    assert "Redis" not in names
    assert any(warning.startswith("document_truncated:") for warning in requirements.warnings)
    assert not any(warning.startswith("Added") for warning in requirements.warnings)


# --- the ledger and the shape -------------------------------------------------------------------


async def test_the_call_is_recorded(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=NO_CATALOGUE,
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
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=NO_CATALOGUE,
    )
    second = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=FakeModel(_valid_requirements()),
        canonicaliser=NO_CATALOGUE,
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
        canonicaliser=NO_CATALOGUE,
    )

    # The prompt ends where a section begins: the unread block is not half-quoted at the model.
    assert "Experience with Kafka operations." not in model.messages[-1].content
    assert requirements.warnings[0] == f"document_truncated:{len(text) - limit}"
    assert any(
        warning.startswith("document_unread:") and "PREFERRED" in warning
        for warning in requirements.warnings
    )


async def test_the_model_receives_the_numbered_jd(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-062 + T-068 R1: the JD's own heading arrives as a section, and every line is numbered."""
    model = FakeModel(_valid_requirements())

    await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document()],
        model=model,
        canonicaliser=NO_CATALOGUE,
    )

    sent = model.messages[-1].content
    lines = sent.split("\n")
    # The annotation is its own line and carries no number.
    assert "[[section: Required]]" in lines
    # "Nice to have:" stays unlabelled: T-062's rule wants heading case (all caps or title case),
    # and "have" is a mixed-case content word — the detector invents no labels (manager-reviewed).
    assert "[[section: Nice to have]]" not in sent
    # The body is the JD's own words, each beside its own line number.
    assert "   1 | We are hiring a Backend Engineer." in lines
    assert "   4 | - 3+ years of Python experience." in lines
    assert "  10 | - Docker knowledge is preferred." in lines
    assert "  12 | Minimum of 3 years of professional experience." in lines
    assert strip_line_numbers(sent) == JD


# --- the flag reconciliation (T-067) -------------------------------------------------------------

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
            LLMSkillRequirement(name="Python", required=True, line=4),
            LLMSkillRequirement(name="Kubernetes", required=True, line=5),
            LLMSkillRequirement(name="Kafka", required=True, line=8),
            LLMSkillRequirement(name="Docker", required=True, line=9),
            LLMSkillRequirement(name="Redis", required=False, line=10),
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
        canonicaliser=NO_CATALOGUE,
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
            LLMSkillRequirement(name="Go", required=False, line=2),
            LLMSkillRequirement(name="Rust", required=True, line=3),
        ],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(text)],
        model=FakeModel(result),
        canonicaliser=NO_CATALOGUE,
    )

    by_name = {skill.name: skill for skill in requirements.skills}
    assert by_name["Go"].required is False
    assert by_name["Rust"].required is True
    notes, rest = split_flag_overrides(requirements.warnings)
    assert notes == {}
    assert rest == []


# --- T-067 R1: the safety net must never be worse than the model it overrides --------------------


def test_a_label_like_line_is_short_and_ends_with_a_colon() -> None:
    """The flag scan's heading shape — no case rule, but not a bullet, a number or a sentence."""
    from app.chains.requirements import _label_like

    assert _label_like("Nice to have:") == "Nice to have"
    assert _label_like("  Requirements:  ") == "Requirements"
    assert _label_like("Must have:") == "Must have"
    assert _label_like("- Terraform:") is None
    assert _label_like("2. Requirements:") is None
    assert _label_like("This sentence is long enough that nobody would call it a heading:") is None
    assert _label_like("No colon here") is None


MIXED_CASE_JD = (
    "Backend Engineer role.\n\n"
    "Requirements:\n"
    "- Python and PostgreSQL experience.\n"
    "\n"
    "Nice to have:\n"
    "- Terraform experience.\n"
    "- Rust experience.\n"
)


async def test_a_mixed_case_nice_to_have_heading_overrides_the_model(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-067 R1: the spelling a JD actually writes must not be read as the heading above it.

    The section detector accepts only all caps or title case, so "Nice to have:" is no section —
    and before the fix a requirement under it inherited "Requirements" and was reported as
    required. The note must name the wording that actually decided it.
    """
    model = LLMRequirements(
        skills=[LLMSkillRequirement(name="Terraform", required=True, line=7)],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(MIXED_CASE_JD)],
        model=FakeModel(model),
        canonicaliser=NO_CATALOGUE,
    )

    terraform = requirements.skills[0]
    assert terraform.required is False
    notes, rest = split_flag_overrides(requirements.warnings)
    assert rest == []
    assert "'Terraform' is not required" in notes["Terraform"]
    assert "nice to have" in notes["Terraform"].lower()
    assert "Nice to have" in notes["Terraform"]
    assert "Requirements" not in notes["Terraform"]


MIXED_REQUIRED_JD = (
    "Backend Engineer role.\n\n"
    "Nice to have:\n"
    "- Terraform experience.\n"
    "\n"
    "Must have:\n"
    "- Rust experience.\n"
)


async def test_a_mixed_case_must_have_heading_overrides_the_model(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """The same fix in the other direction: "Must have:" is still a heading."""
    model = LLMRequirements(
        skills=[LLMSkillRequirement(name="Rust", required=False, line=7)],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(MIXED_REQUIRED_JD)],
        model=FakeModel(model),
        canonicaliser=NO_CATALOGUE,
    )

    rust = requirements.skills[0]
    assert rust.required is True
    notes, rest = split_flag_overrides(requirements.warnings)
    assert rest == []
    assert "'Rust' is required" in notes["Rust"]
    assert "must have" in notes["Rust"].lower()


STOP_JD = "Requirements:\n- Python experience.\n\nWhat you'll bring:\n- Terraform experience.\n"


async def test_a_heading_without_a_flag_stops_the_inheritance(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """T-067 R1: a heading with no flag wording ends the search — the model's verdict stands.

    Before the fix, Terraform inherited "Requirements" across "What you'll bring:" and was flipped
    to required; the scan's basis there is a section it did not even recognise as a heading.
    """
    model = LLMRequirements(
        skills=[LLMSkillRequirement(name="Terraform", required=False, line=5)],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(STOP_JD)],
        model=FakeModel(model),
        canonicaliser=NO_CATALOGUE,
    )

    assert requirements.skills[0].required is False
    notes, rest = split_flag_overrides(requirements.warnings)
    assert notes == {}
    assert rest == []


LONG_LINE_JD = (
    "Requirements:\n"
    "- Python experience.\n"
    "\n"
    "This role is for engineers who would find a nice to have list of platform tools useful here:\n"
    "- Terraform experience.\n"
)


async def test_a_colon_ended_sentence_is_not_a_heading(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    """A long prose line ending in a colon is not a context line, even when it names a flag."""
    model = LLMRequirements(
        skills=[LLMSkillRequirement(name="Terraform", required=True, line=5)],
        min_years=None,
        certifications=[],
    )

    requirements = await extract_requirements(
        db,
        job_id=job_id,
        documents=[_document(LONG_LINE_JD)],
        model=FakeModel(model),
        canonicaliser=NO_CATALOGUE,
    )

    # The model's verdict agrees with "Requirements"; the prose line's "nice to have" must not win.
    assert requirements.skills[0].required is True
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
            canonicaliser=NO_CATALOGUE,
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
    # T-068: the model names lines; the code finds every span — with the real catalogue in play.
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
