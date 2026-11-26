"""T-031: the match table — matched / missing / unmapped / excess, with evidence on every row."""

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from langchain_core.documents import Document
from pydantic import ValidationError
from sqlalchemy import func, select

from app.analysis.certs import catalogue_cert_terms
from app.catalog.seed import build_catalog
from app.chains.support import pages_from_documents
from app.db.models import LLMCall
from app.db.session import async_session_factory
from app.matching.canonicalise import Canonicaliser, scan_document
from app.matching.matcher import (
    build_match_table,
    deduplicate_requirements,
    wording_search_terms,
    write_match_table,
)
from app.matching.models import MatchTable, RequirementRow
from app.schemas.profile import (
    CandidateProfile,
    Evidence,
    Skill,
    YearsOfExperience,
)
from app.schemas.requirements import CertificationRequirement, Requirements, SkillRequirement


def _evidence(artifact: str, start: int = 0, end: int = 20) -> Evidence:
    return Evidence(
        artifact=artifact,
        span=f"chars {start}-{end}",
        char_start=start,
        char_end=end,
        page=1,
    )


def _skill(name: str, artifact: str = "cv.pdf") -> Skill:
    return Skill(name=name, evidence=_evidence(artifact))


def _requirement(
    name: str,
    *,
    required: bool = True,
    artifact: str = "jd.txt",
    start: int = 0,
    end: int = 20,
) -> SkillRequirement:
    return SkillRequirement(name=name, required=required, evidence=_evidence(artifact, start, end))


def _profile(*names: str) -> CandidateProfile:
    return CandidateProfile(
        skills=[_skill(name) for name in names],
        years=YearsOfExperience(value=5, evidence=_evidence("cv.pdf")),
    )


def _requirements(*names: str) -> Requirements:
    return Requirements(skills=[_requirement(name) for name in names])


@pytest.fixture(scope="module")
def canonicaliser() -> Canonicaliser:
    return Canonicaliser(build_catalog())


async def test_a_requirement_is_matched_only_on_the_same_canonical_skill(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Docker", "Python"),
        requirements=_requirements("Kubernetes", "Python"),
        canonicaliser=canonicaliser,
    )

    matched = {row.canonical for row in table.matched}
    missing = {row.canonical for row in table.missing}
    assert matched == {"python"}
    assert missing == {"kubernetes"}
    assert "docker" in {row.canonical for row in table.excess}


async def test_every_requirement_appears_exactly_once(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python", "PostgreSQL", "Docker", "Java"),
        requirements=_requirements("Python", "PostgreSQL", "Kubernetes", "Quantum Basket Weaving"),
        canonicaliser=canonicaliser,
    )

    requirement_texts = [row.requirement for row in table.matched + table.missing]
    unmapped = [row.text for row in table.unmapped if row.side == "requirement"]

    assert sorted(requirement_texts + unmapped) == sorted(
        ["Python", "PostgreSQL", "Kubernetes", "Quantum Basket Weaving"]
    )
    assert table.requirement_count == 4
    assert len(set(requirement_texts + unmapped)) == 4
    assert not ({row.canonical for row in table.matched} & {row.canonical for row in table.missing})


# --- T-074: a requirement listed twice is one requirement ----------------------------------------


async def test_a_requirement_listed_twice_yields_one_row_and_one_warning(
    canonicaliser: Canonicaliser,
) -> None:
    first = _requirement("Docker", start=0, end=6)
    second = _requirement("Docker", start=10, end=16)
    unique, warnings = deduplicate_requirements([first, second], canonicaliser)

    assert unique == [first]  # the first row — and its span — wins
    assert len(warnings) == 1
    assert "'Docker'" in warnings[0]
    assert "twice" in warnings[0] and "once" in warnings[0]

    table = build_match_table(
        profile=_profile("Python"),
        requirements=Requirements(skills=unique),
        canonicaliser=canonicaliser,
    )
    assert len(table.missing) == 1
    assert table.missing[0].jd_evidence == first.evidence
    assert table.requirement_count == 1


async def test_duplicated_requirements_do_not_double_the_counts(
    canonicaliser: Canonicaliser,
) -> None:
    """One skill against Python, Docker, Python, Docker is matched 1 / missing 1 (not 2 / 2)."""
    skills = [
        _requirement("Python"),
        _requirement("Docker"),
        _requirement("Python"),
        _requirement("Docker"),
    ]
    unique, warnings = deduplicate_requirements(skills, canonicaliser)
    table = build_match_table(
        profile=_profile("Python"),
        requirements=Requirements(skills=unique),
        canonicaliser=canonicaliser,
    )

    assert len(table.matched) == 1 and len(table.missing) == 1
    assert {row.canonical for row in table.matched} == {"python"}
    assert {row.canonical for row in table.missing} == {"docker"}
    assert len(warnings) == 2
    # The four buckets stay a partition.
    unmapped_requirements = [row for row in table.unmapped if row.side == "requirement"]
    assert table.requirement_count == len(table.matched) + len(table.missing) + len(
        unmapped_requirements
    )


def test_de_duplication_is_by_canonical_not_spelling(canonicaliser: Canonicaliser) -> None:
    """R1: the note says what the JD wrote — two spellings of one requirement, not "twice"."""
    unique, warnings = deduplicate_requirements(
        [_requirement("K8s"), _requirement("Kubernetes")], canonicaliser
    )

    assert [item.name for item in unique] == ["K8s"]
    assert len(warnings) == 1
    assert "more than once" in warnings[0]
    assert "'K8s'" in warnings[0] and "'Kubernetes'" in warnings[0]
    assert "twice" not in warnings[0]


def test_a_repeated_spelling_and_an_alias_are_named_truthfully(
    canonicaliser: Canonicaliser,
) -> None:
    unique, warnings = deduplicate_requirements(
        [_requirement("K8s"), _requirement("K8s"), _requirement("Kubernetes")], canonicaliser
    )

    assert [item.name for item in unique] == ["K8s"]
    assert len(warnings) == 1
    assert "more than once" in warnings[0] and "twice" not in warnings[0]
    assert "'K8s'" in warnings[0] and "'Kubernetes'" in warnings[0]


def test_two_names_the_catalogue_cannot_resolve_stay_two_questions(
    canonicaliser: Canonicaliser,
) -> None:
    assert canonicaliser.canonicalise("Quantum Basket Weaving") is None
    assert canonicaliser.canonicalise("Underwater Origami") is None

    unique, warnings = deduplicate_requirements(
        [_requirement("Quantum Basket Weaving"), _requirement("Underwater Origami")],
        canonicaliser,
    )

    assert len(unique) == 2
    assert warnings == []


async def test_the_matcher_also_refuses_a_duplicated_requirement(
    canonicaliser: Canonicaliser,
) -> None:
    """The silent safety net: a direct caller still gets one row, with no second warning."""
    table = build_match_table(
        profile=_profile("Python"),
        requirements=_requirements("Docker", "Docker"),
        canonicaliser=canonicaliser,
    )

    assert len(table.missing) == 1
    assert table.requirement_count == 1


async def test_a_match_carries_evidence_on_both_sides(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Postgres"),
        requirements=_requirements("PostgreSQL"),
        canonicaliser=canonicaliser,
    )

    [row] = table.matched
    assert row.status == "matched"
    assert row.jd_evidence.artifact == "jd.txt"
    assert row.profile_evidence is not None
    assert row.profile_evidence.artifact == "cv.pdf"
    assert row.profile_skill == "Postgres"
    assert row.matched_by == "exact"
    assert row.profile_matched_by == "alias"
    assert row.profile_alias == "postgres"


def test_a_one_sided_match_is_refused() -> None:
    with pytest.raises(ValidationError):
        RequirementRow(
            requirement="Python",
            status="matched",
            canonical="python",
            display_name="Python",
            required=True,
            matched_by="exact",
            jd_evidence=_evidence("jd.txt"),
            profile_skill="Python",
            profile_evidence=None,
        )


async def test_a_missing_requirement_carries_the_jd_span(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python"),
        requirements=_requirements("Kubernetes"),
        canonicaliser=canonicaliser,
    )

    [row] = table.missing
    assert row.status == "missing"
    assert row.jd_evidence.artifact == "jd.txt"
    assert row.profile_skill is None
    assert row.profile_evidence is None


async def test_excess_is_the_profiles_extra_skills_with_their_span(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python", "Redis"),
        requirements=_requirements("Python"),
        canonicaliser=canonicaliser,
    )

    [excess] = table.excess
    assert excess.canonical == "redis"
    assert excess.evidence.artifact == "cv.pdf"


async def test_a_phrase_outside_the_catalogue_stays_a_question(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Python", "Underwater Basket Weaving"),
        requirements=_requirements("Python", "Quantum Basket Weaving"),
        canonicaliser=canonicaliser,
    )

    requirement_unmapped = [row.text for row in table.unmapped if row.side == "requirement"]
    assert requirement_unmapped == ["Quantum Basket Weaving"]
    # A phrase is a description: not finding it is a question, never a gap.
    assert table.missing == []
    assert {row.requirement for row in table.matched} == {"Python"}
    # The profile side keeps its own question, and is not smuggled into excess.
    sides = {(row.side, row.text) for row in table.unmapped}
    assert ("profile", "Underwater Basket Weaving") in sides
    assert {row.canonical for row in table.excess} == set()


async def test_a_requirement_outside_the_catalogue_is_not_a_gap_when_the_cv_names_it(
    canonicaliser: Canonicaliser,
) -> None:
    # The premise of the test: "Racket" is a real word the catalogue does not know.
    assert canonicaliser.canonicalise("Racket") is None

    table = build_match_table(
        profile=_profile("Racket", "Python"),
        requirements=_requirements("Racket"),
        canonicaliser=canonicaliser,
    )

    [row] = table.matched
    assert row.requirement == "Racket"
    assert row.status == "matched"
    assert row.canonical == "racket"
    assert row.matched_by == "wording"
    assert row.alias == "racket"
    assert row.profile_skill == "Racket"
    assert row.profile_matched_by == "wording"
    assert table.missing == []
    # The profile text was placed by the JD's wording, so it is not also a question.
    assert table.unmapped == []


async def test_the_same_requirement_is_a_gap_when_the_cv_does_not_name_it(
    canonicaliser: Canonicaliser,
) -> None:
    jd_text = "Required: Racket and Python."
    racket = jd_text.index("Racket")
    python = jd_text.index("Python")

    table = build_match_table(
        profile=_profile("Python"),
        requirements=Requirements(
            skills=[
                _requirement("Racket", start=racket, end=racket + len("Racket")),
                _requirement("Python", start=python, end=python + len("Python")),
            ]
        ),
        canonicaliser=canonicaliser,
    )

    [row] = table.missing
    assert row.requirement == "Racket"
    assert row.status == "missing"
    assert row.canonical == "racket"
    assert row.matched_by == "wording"
    assert row.profile_skill is None
    assert jd_text[row.jd_evidence.char_start : row.jd_evidence.char_end] == "Racket"
    assert table.requirement_count == 2


async def test_the_jd_wording_is_only_searched_when_the_catalogue_cannot_resolve(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Kubernetes", "Racket", "PostgreSQL"),
        requirements=_requirements("K8s", "Terraform", "Racket programming"),
        canonicaliser=canonicaliser,
    )

    rows = {row.requirement: row for row in table.matched + table.missing}
    # A catalogue-resolved requirement still matches through its aliases.
    assert rows["K8s"].canonical == "kubernetes"
    assert rows["K8s"].matched_by == "alias"
    assert rows["Terraform"].matched_by != "wording"
    # Only the requirement the catalogue could not place uses the JD's own words.
    assert rows["Racket programming"].matched_by == "wording"
    assert rows["Racket programming"].alias == "racket"


async def test_a_placed_profile_skill_is_not_also_excess(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("PostgreSQL", "Docker"),
        requirements=_requirements("PostgreSQL tuning"),
        canonicaliser=canonicaliser,
    )

    [row] = table.matched
    assert row.matched_by == "wording"
    assert row.canonical == "postgresql-tuning"
    assert {row.canonical for row in table.excess} == {"docker"}


async def test_a_short_word_never_matches_inside_a_longer_name(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Cargo", "Redis", "Django"),
        requirements=_requirements("C", "R", "Go"),
        canonicaliser=canonicaliser,
    )

    # "go" is inside "Django", "r" inside "Redis", "c" inside "Cargo": none of them is a match.
    assert table.matched == []
    assert {row.requirement for row in table.missing} == {"C", "R", "Go"}


def test_a_short_word_or_a_common_word_is_never_a_search_term() -> None:
    assert wording_search_terms("go") == ("go", [])
    assert wording_search_terms("C") == ("c", [])
    assert wording_search_terms("R") == ("r", [])
    assert wording_search_terms("Go with C and R") == ("go with c and r", [])
    phrase, terms = wording_search_terms("Strong experience with distributed systems")
    assert phrase == "strong experience with distributed systems"
    assert terms == ["distributed", "systems"]


async def test_the_four_buckets_stay_a_partition_with_wording_rows(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("Racket", "Python", "Underwater Origami"),
        requirements=_requirements("Racket", "Zig", "Quantum Basket Weaving", "Python"),
        canonicaliser=canonicaliser,
    )

    requirement_unmapped = [row for row in table.unmapped if row.side == "requirement"]
    assert table.requirement_count == 4
    assert len(table.matched) + len(table.missing) + len(requirement_unmapped) == 4
    assert {row.canonical for row in table.matched}.isdisjoint(
        {row.canonical for row in table.missing}
    )


async def test_a_wording_match_is_deterministic(canonicaliser: Canonicaliser) -> None:
    profile = _profile("Racket", "Python")
    requirements = _requirements("Racket", "Zig", "Python")

    results = {
        build_match_table(
            profile=profile, requirements=requirements, canonicaliser=canonicaliser
        ).model_dump_json()
        for _ in range(5)
    }

    assert len(results) == 1


async def test_a_skill_in_both_lists_is_matched_once(
    canonicaliser: Canonicaliser,
) -> None:
    table = build_match_table(
        profile=_profile("PostgreSQL", "Postgres", "psql"),
        requirements=_requirements("PostgreSQL"),
        canonicaliser=canonicaliser,
    )

    assert len(table.matched) == 1
    assert table.matched[0].profile_skill == "PostgreSQL"
    assert table.excess == []


async def test_the_table_is_deterministic(canonicaliser: Canonicaliser) -> None:
    profile = _profile("PostgreSQL", "Python", "Docker")
    requirements = _requirements("Postgres", "Kubernetes", "Python")

    results = [
        build_match_table(
            profile=profile, requirements=requirements, canonicaliser=canonicaliser
        ).model_dump_json()
        for _ in range(5)
    ]

    assert len(set(results)) == 1


async def test_the_matcher_makes_no_model_call() -> None:
    job_id = uuid.uuid4()

    async with async_session_factory() as session:
        before = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    build_match_table(
        profile=_profile("Python"),
        requirements=_requirements("Python"),
        canonicaliser=Canonicaliser(build_catalog()),
    )

    async with async_session_factory() as session:
        after = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )

    assert before == after == 0


async def test_the_match_table_is_written_once_with_its_hash(
    canonicaliser: Canonicaliser, tmp_path: Path
) -> None:
    table = build_match_table(
        profile=_profile("Python"),
        requirements=_requirements("Python"),
        canonicaliser=canonicaliser,
    )
    job_id = uuid.uuid4()

    artifact = write_match_table(data_dir=tmp_path, job_id=job_id, attempt=1, table=table)

    path = tmp_path / artifact.path
    assert path.exists()
    body = path.read_bytes()
    assert hashlib.sha256(body).hexdigest() == artifact.sha256
    assert artifact.kind == "match-table"

    loaded = MatchTable.model_validate_json(body)
    assert loaded.model_dump() == table.model_dump()

    again = write_match_table(data_dir=tmp_path, job_id=job_id, attempt=1, table=table)
    assert again.sha256 == artifact.sha256
    assert path.read_bytes() == body


async def test_a_reconciled_flag_reaches_the_row_with_its_jd_span(
    canonicaliser: Canonicaliser,
) -> None:
    """T-067: the chain's reconciled verdict is the row's verdict, with the span it read."""
    jd_text = "Required: Python.\nNice to have: Kubernetes is a plus."
    python_start = jd_text.index("Python")
    kube_start = jd_text.index("Kubernetes")
    table = build_match_table(
        profile=_profile("Python"),
        requirements=Requirements(
            skills=[
                _requirement(
                    "Python",
                    required=True,
                    start=python_start,
                    end=python_start + len("Python"),
                ),
                _requirement(
                    "Kubernetes",
                    required=False,
                    start=kube_start,
                    end=kube_start + len("Kubernetes"),
                ),
            ]
        ),
        canonicaliser=canonicaliser,
    )

    rows = {row.requirement: row for row in table.matched + table.missing}
    assert rows["Python"].required is True
    assert rows["Kubernetes"].required is False
    assert rows["Kubernetes"].status == "missing"
    row = rows["Kubernetes"]
    assert jd_text[row.jd_evidence.char_start : row.jd_evidence.char_end] == "Kubernetes"


async def test_an_llm_call_row_would_be_visible_if_one_happened() -> None:
    """Guard: the count above is not vacuous — a row for the job would be found."""
    job_id = uuid.uuid4()
    async with async_session_factory() as session:
        session.add(
            LLMCall(
                job_id=job_id,
                task_id=None,
                step="extract_profile",
                role="worker",
                provider="deepseek",
                model="test-model",
                input_tokens=0,
                output_tokens=0,
                cost_usd=0,
                latency_ms=0,
                ok=True,
                error=None,
                created_at=datetime.now(UTC),
            )
        )
        await session.commit()

    async with async_session_factory() as session:
        count = await session.scalar(
            select(func.count()).select_from(LLMCall).where(LLMCall.job_id == job_id)
        )
        assert count == 1
        rows = await session.scalars(select(LLMCall).where(LLMCall.job_id == job_id))
        for row in rows:
            await session.delete(row)
        await session.commit()


def _requirement_scan(text: str):
    catalogue = build_catalog()
    pages, full_text = pages_from_documents(
        [Document(page_content=text, metadata={"source": "jd.txt", "page": 1})]
    )
    return scan_document(
        full_text,
        Canonicaliser(catalogue),
        pages=pages,
        certificates=catalogue_cert_terms(catalogue),
        suppress_issuer_skills=True,  # the requirement side
    )


def test_a_requirement_scan_names_a_certification_the_catalogue_cannot() -> None:
    """T-077: an unnameable credential is a wording requirement, not an invisible one."""
    text = "AWS Certified DevOps Engineer - Professional is required."
    scan = _requirement_scan(text)

    assert [cert.name for cert in scan.certifications] == [
        "AWS Certified DevOps Engineer - Professional"
    ]
    cert = scan.certifications[0]
    assert text[cert.evidence.char_start : cert.evidence.char_end] == cert.name


@pytest.mark.parametrize(
    "text",
    [
        "This certificate is required for the role.",
        "Our Certificate of Completion must be current.",
        "Her certification expired last year.",
        "Candidates should be Certified Kubernetes Administrators.",
    ],
)
def test_prose_and_plurals_never_invent_a_credential(text: str) -> None:
    """T-077 rework: a credential is a name, not a determiner, a pronoun or a plural."""
    assert _requirement_scan(text).certifications == []


@pytest.mark.parametrize(
    "prose",
    [
        "This certificate is required for the role.",
        "Our Certificate of Completion must be current.",
        "Her certification expired last year.",
    ],
)
def test_invented_credentials_cost_the_candidate_nothing(prose: str) -> None:
    """T-077 rework: prose must neither invent a credential nor move the score or the band."""
    from app.scoring import score_match_table

    catalogue = build_catalog()
    profile = _profile("Python")
    canonicaliser = Canonicaliser(catalogue)

    def score_for(text: str):
        scan = _requirement_scan(text)
        requirements = Requirements(
            skills=[
                SkillRequirement(name=item.term, required=True, evidence=item.evidence)
                for item in scan.skills
            ],
            certifications=[
                CertificationRequirement(name=item.name, required=True, evidence=item.evidence)
                for item in scan.certifications
            ],
        )
        table = build_match_table(
            profile=profile, requirements=requirements, canonicaliser=canonicaliser
        )
        return score_match_table(
            table,
            required_certifications=[
                cert.name for cert in requirements.certifications if cert.required
            ],
            held_certifications=[],
        )

    baseline = score_for("Python experience required.")
    with_prose = score_for(f"Python experience required. {prose}")
    assert (with_prose.score, with_prose.band) == (baseline.score, baseline.band)
    assert with_prose.factors.cert_gate == baseline.factors.cert_gate == 1.0


def test_a_plural_of_a_catalogue_credential_costs_no_certificate_gate() -> None:
    """The CKA plural is that credential, not a new one; its skill mention is a separate matter."""
    from app.scoring import score_match_table

    catalogue = build_catalog()
    canonicaliser = Canonicaliser(catalogue)
    text = "Python experience required. Candidates should be Certified Kubernetes Administrators."
    scan = _requirement_scan(text)
    requirements = Requirements(
        skills=[
            SkillRequirement(name=item.term, required=True, evidence=item.evidence)
            for item in scan.skills
        ],
        certifications=[
            CertificationRequirement(name=item.name, required=True, evidence=item.evidence)
            for item in scan.certifications
        ],
    )
    table = build_match_table(
        profile=_profile("Python"), requirements=requirements, canonicaliser=canonicaliser
    )
    scored = score_match_table(
        table,
        required_certifications=[
            cert.name for cert in requirements.certifications if cert.required
        ],
        held_certifications=[],
    )

    assert requirements.certifications == []
    assert scored.factors.cert_gate == 1.0


def test_a_profile_scan_never_produces_an_unnameable_certification() -> None:
    """The profile side must not manufacture a 'held' claim it cannot verify (T-077)."""
    text = "Holds the AWS Certified DevOps Engineer - Professional."
    catalogue = build_catalog()
    pages, full_text = pages_from_documents(
        [Document(page_content=text, metadata={"source": "cv.txt", "page": 1})]
    )
    scan = scan_document(
        full_text,
        Canonicaliser(catalogue),
        pages=pages,
        certificates=catalogue_cert_terms(catalogue),
    )

    assert scan.certifications == []


async def test_an_unnamed_certification_stays_out_of_the_skill_partition(
    canonicaliser: Canonicaliser,
) -> None:
    """The question lives in the report's `unmapped` bucket, not the skill table's partition."""
    name = "AWS Certified DevOps Engineer - Professional"
    requirements = Requirements(
        certifications=[
            CertificationRequirement(name=name, required=True, evidence=_evidence("jd.txt", 30, 70))
        ]
    )
    table = build_match_table(
        profile=_profile("Python"), requirements=requirements, canonicaliser=canonicaliser
    )

    assert table.matched == [] and table.missing == [] and table.unmapped == []


async def test_a_named_certification_does_not_become_a_question(
    canonicaliser: Canonicaliser,
) -> None:
    """A credential the catalogue knows keeps today's behaviour exactly (T-077)."""
    requirements = Requirements(
        certifications=[
            CertificationRequirement(
                name="AWS Certified Solutions Architect - Associate",
                required=True,
                evidence=_evidence("jd.txt", 30, 70),
            )
        ]
    )
    table = build_match_table(
        profile=_profile("Python"), requirements=requirements, canonicaliser=canonicaliser
    )

    assert table.unmapped == []
