"""T-033: the report — gaps with evidence, certifications, the score's prose, and the row."""

import json
import uuid

import httpx
import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select

from app.analysis import (
    Narrative,
    build_report,
    catalogue_certs,
    certification_report,
    seniority_delta,
    write_analysis,
    write_narrative,
)
from app.analysis.narrative import fallback_narrative
from app.analysis.report import REPORT_KEYS, SENIORITY_NOTE
from app.catalog.seed import build_catalog
from app.db.models import Analysis
from app.db.session import async_session_factory
from app.matching import Canonicaliser, build_match_table
from app.matching.models import flag_override_warning
from app.queue.jobs import create_job
from app.queue.models import Job
from app.schemas.profile import (
    CandidateProfile,
    Certification,
    Evidence,
    Role,
    Skill,
    YearsOfExperience,
)
from app.schemas.requirements import CertificationRequirement, Requirements, SkillRequirement
from app.scoring import score_match_table

CV = (
    "Python engineer with five years of experience. Docker and PostgreSQL. "
    "AWS Certified Solutions Architect."
)
JD = (
    "Senior Backend Engineer. Required: Python, Kubernetes and PostgreSQL. "
    "Nice to have: Rust. AWS Certified Solutions Architect is required."
)
CATALOGUE = build_catalog()


def _ev(text: str, needle: str, artifact: str) -> Evidence:
    start = text.index(needle)
    end = start + len(needle)
    return Evidence(
        artifact=artifact,
        span=f"chars {start}-{end}",
        char_start=start,
        char_end=end,
        page=1,
    )


def _profile(*, with_cert: bool = False) -> CandidateProfile:
    return CandidateProfile(
        skills=[
            Skill(name="Python", evidence=_ev(CV, "Python", "cv.pdf")),
            Skill(name="Docker", evidence=_ev(CV, "Docker", "cv.pdf")),
        ],
        roles=[Role(title="Backend Engineer", evidence=_ev(CV, "Python", "cv.pdf"))],
        years=YearsOfExperience(value=5, evidence=_ev(CV, "five years", "cv.pdf")),
        certifications=(
            [
                Certification(
                    name="aws certified solutions architect",
                    evidence=_ev(CV, "AWS Certified", "cv.pdf"),
                )
            ]
            if with_cert
            else []
        ),
    )


def _requirements() -> Requirements:
    return Requirements(
        skills=[
            SkillRequirement(name="Python", required=True, evidence=_ev(JD, "Python", "jd.txt")),
            SkillRequirement(
                name="Kubernetes", required=True, evidence=_ev(JD, "Kubernetes", "jd.txt")
            ),
            SkillRequirement(
                name="PostgreSQL", required=True, evidence=_ev(JD, "PostgreSQL", "jd.txt")
            ),
            SkillRequirement(name="Rust", required=False, evidence=_ev(JD, "Rust", "jd.txt")),
        ],
        min_years=None,
        certifications=[
            CertificationRequirement(
                name="AWS Certified Solutions Architect",
                required=True,
                evidence=_ev(JD, "AWS Certified Solutions Architect", "jd.txt"),
            )
        ],
    )


def _table(profile: CandidateProfile | None = None):
    return build_match_table(
        profile=profile or _profile(),
        requirements=_requirements(),
        canonicaliser=Canonicaliser(CATALOGUE),
    )


def _payload(
    profile: CandidateProfile | None = None,
    *,
    warnings: list[str] | None = None,
    seniority_delta: int | None = 0,
):
    table = _table(profile)
    scored = score_match_table(
        table, years_required=5, years_evidence=5, seniority_delta=seniority_delta
    )
    certification = certification_report(
        requirements=_requirements(),
        profile=profile or _profile(),
        catalogue=catalogue_certs(CATALOGUE),
        jd_text=JD,
    )
    payload = build_report(
        job_id=uuid.uuid4(),
        table=table,
        score=scored,
        certification=certification,
        narrative=Narrative(fit_summary="A plain read.", tips=["Close the gaps."]),
        catalogue_rows=CATALOGUE,
        cv_text=CV,
        jd_text=JD,
        models={"manager": "fake-manager", "worker": "fake-worker"},
        warnings=warnings or (),
    )
    return table, scored, certification, payload


async def test_the_payload_has_exactly_the_contract_keys() -> None:
    _, _, _, payload = _payload()

    assert set(payload) == REPORT_KEYS


async def test_an_unread_level_is_said_in_the_payload_not_claimed_as_a_level() -> None:
    """T-080: the worst-case +1 is a default; the payload carries the reason for it."""
    _, scored, _, payload = _payload(seniority_delta=None)

    assert scored.factors.seniority_delta == 1
    assert scored.seniority_unread is True
    assert payload["factors"]["seniority_unread"] is True  # the late narrative reads this
    assert payload["seniority_note"] == SENIORITY_NOTE
    assert "could not read your title" in payload["seniority_note"]


async def test_a_level_that_was_read_adds_no_note() -> None:
    _, scored, _, payload = _payload(seniority_delta=0)

    assert scored.seniority_unread is False
    assert "seniority_unread" not in payload["factors"]
    assert payload["seniority_note"] is None


async def test_the_unmapped_bucket_reaches_the_payload_from_both_sides() -> None:
    """T-048: a skill the catalogue cannot name is a question — never a gap, never an extra."""
    profile = _profile()
    profile.skills.append(Skill(name="Underwater Origami", evidence=_ev(CV, "Python", "cv.pdf")))
    requirements = _requirements()
    requirements.skills.append(
        SkillRequirement(
            name="Quantum Basket Weaving",
            required=True,
            evidence=_ev(JD, "Python", "jd.txt"),
        )
    )
    table = build_match_table(
        profile=profile, requirements=requirements, canonicaliser=Canonicaliser(CATALOGUE)
    )
    scored = score_match_table(table, years_required=5, years_evidence=5)
    certification = certification_report(
        requirements=requirements,
        profile=profile,
        catalogue=catalogue_certs(CATALOGUE),
        jd_text=JD,
    )
    payload = build_report(
        job_id=uuid.uuid4(),
        table=table,
        score=scored,
        certification=certification,
        narrative=Narrative(fit_summary="A plain read.", tips=[]),
        catalogue_rows=CATALOGUE,
        cv_text=CV,
        jd_text=JD,
        models={"manager": "m", "worker": "w"},
    )

    sides = {(entry["side"], entry["text"]) for entry in payload["unmapped"]}
    assert sides == {
        ("profile", "Underwater Origami"),
        ("requirement", "Quantum Basket Weaving"),
    }
    assert all(entry["evidence"] for entry in payload["unmapped"])

    # Neither side is smuggled into a bucket that would blame the candidate.
    assert "underwater-origami" not in {row["skill"] for row in payload["excess"]}
    assert "quantum-basket-weaving" not in {row["skill"] for row in payload["missing"]}

    # The catalogue size is in the payload, so the page does not hard-code it.
    assert payload["catalogue_rows"] == len(CATALOGUE)

    # The score is computed over the resolvable requirements only: the unmapped one changes nothing.
    baseline = score_match_table(_table(), years_required=5, years_evidence=5)
    assert scored.score == baseline.score
    assert scored.required_total == baseline.required_total


async def test_the_chain_warnings_reach_the_payload() -> None:
    """A dropped claim is visible to the user, not only in the artefact (T-047/T-050 → T-048)."""
    warning = (
        "Excluded 'Application Developer' from skills: its claim is not supported by the quote "
        "it cited."
    )

    _, _, _, payload = _payload(warnings=[warning])

    assert payload["warnings"] == [warning]


FLAG_JD = "Senior Backend Engineer.\nRequired: Python.\nNice to have: Kafka is a plus.\n"


def _flag_payload() -> tuple[dict, object]:
    """A report whose Kafka flag was reconciled by the chain, with the note it emitted (T-067)."""
    requirements = Requirements(
        skills=[
            SkillRequirement(
                name="Python", required=True, evidence=_ev(FLAG_JD, "Python", "jd.txt")
            ),
            SkillRequirement(
                name="Kafka", required=False, evidence=_ev(FLAG_JD, "Kafka", "jd.txt")
            ),
        ]
    )
    profile = _profile()
    table = build_match_table(
        profile=profile, requirements=requirements, canonicaliser=Canonicaliser(CATALOGUE)
    )
    scored = score_match_table(table)
    certification = certification_report(
        requirements=requirements,
        profile=profile,
        catalogue=catalogue_certs(CATALOGUE),
        jd_text=FLAG_JD,
    )
    note = flag_override_warning(
        "Kafka",
        model_required=True,
        required=False,
        keyword="a plus",
        heading=None,
        line="Nice to have: Kafka is a plus.",
    )
    payload = build_report(
        job_id=uuid.uuid4(),
        table=table,
        score=scored,
        certification=certification,
        narrative=Narrative(fit_summary="A plain read.", tips=[]),
        catalogue_rows=CATALOGUE,
        cv_text=CV,
        jd_text=FLAG_JD,
        models={"manager": "m", "worker": "w"},
        warnings=[note, "Excluded 'X' from skills: its claim is not supported."],
    )
    return payload, scored


async def test_a_flag_override_reaches_the_requirement_it_names() -> None:
    payload, _ = _flag_payload()

    [kafka] = [entry for entry in payload["missing"] if entry["requirement"] == "Kafka"]
    assert kafka["required"] is False
    assert kafka["jd_line"] == "Nice to have: Kafka is a plus."
    assert kafka["flag_note"] is not None
    assert "'Kafka' is not required" in kafka["flag_note"]
    assert "a plus" in kafka["flag_note"]

    [python] = [entry for entry in payload["matched"] if entry["requirement"] == "Python"]
    assert python["required"] is True
    assert python["jd_line"] == "Required: Python."
    assert python["flag_note"] is None


async def test_the_flag_note_is_not_also_a_plain_warning() -> None:
    """The note travels in `warnings` but belongs to its entry — never both at once."""
    payload, _ = _flag_payload()

    assert not any(warning.startswith("flag_overridden") for warning in payload["warnings"])
    assert payload["warnings"] == ["Excluded 'X' from skills: its claim is not supported."]


async def test_the_flag_note_moves_no_requirement_in_or_out() -> None:
    """A flag flip changes the weight, never the membership of the set (T-067)."""
    payload, scored = _flag_payload()

    assert {entry["skill"] for entry in payload["matched"] + payload["missing"]} == {
        "python",
        "kafka",
    }
    assert len(payload["missing"]) == 1
    assert scored.required_total == 1  # only Python survives as required
    assert scored.required_matched == 1


async def test_a_report_with_no_unmapped_text_says_so_with_an_empty_list() -> None:
    _, _, _, payload = _payload()

    assert payload["unmapped"] == []
    assert payload["warnings"] == []


async def test_the_truncation_warning_reaches_the_payload_with_its_kind() -> None:
    """T-063: what the chain could not read is in the report — the amount and the unit both."""
    warnings = [
        "document_truncated:1200",
        "document_unread:2 whole sections of your resume were not read "
        "(Certifications, Publications)",
    ]

    _, _, _, payload = _payload(warnings=warnings)

    assert payload["warnings"] == warnings
    # The amount stays machine-readable (`docs/API.md` §4 keeps the `document_truncated:<n>` shape).
    amount = payload["warnings"][0].split(":", 1)[1]
    assert amount.isdigit() and int(amount) == 1200
    # It is a coverage note, not a dropped claim: nothing here blames an item.
    assert not any(warning.startswith("Excluded ") for warning in payload["warnings"])


async def test_every_gap_cites_the_jd_span_that_requires_it() -> None:
    _, _, _, payload = _payload()

    assert payload["missing"], "the fixture must produce gaps"
    for entry in payload["missing"]:
        assert entry["jd_evidence"], entry["skill"]
        assert entry["doc_evidence"] is None
        assert entry["skill"].casefold()[:4] in entry["jd_evidence"].casefold()


async def test_the_gaps_carry_importance_and_are_ordered_by_it() -> None:
    _, _, _, payload = _payload()

    importances = [entry["importance"] for entry in payload["missing"]]
    assert importances == sorted(importances, reverse=True)
    assert all(0.0 <= value <= 1.0 for value in importances)


async def test_the_certifications_are_required_or_preferred_and_split() -> None:
    _, _, certification, payload = _payload()

    assert len(payload["certs_required"]) == 1
    entry = payload["certs_required"][0]
    assert entry["name"] == "AWS Certified Solutions Architect"
    assert entry["required"] is True
    assert entry["held"] is False
    assert entry["issuer"] == "Amazon Web Services"
    assert "AWS Certified" in entry["evidence"]

    # The contract's `certs_required` carries a `held` flag, so a missing cert appears there too;
    # `certs_missing` is exactly the not-held subset. Coverage and consistency, not disjointness.
    assert payload["certs_missing"] == ["AWS Certified Solutions Architect"]
    assert certification.missing == payload["certs_missing"]
    assert {entry["name"] for entry in certification.entries} == {
        "AWS Certified Solutions Architect"
    }
    assert all(entry["held"] is False for entry in payload["certs_required"])


async def test_a_held_certification_is_not_missing() -> None:
    _, _, certification, payload = _payload(_profile(with_cert=True))

    assert payload["certs_required"][0]["held"] is True
    assert payload["certs_missing"] == []
    assert len(certification.held) == 1


async def test_an_unnamed_certification_is_never_held_and_is_named_for_the_user() -> None:
    """T-077: a credential outside our catalogue is a question — never a silent pass."""
    name = "AWS Certified DevOps Engineer - Professional"
    requirements = _requirements()
    requirements.certifications.append(
        CertificationRequirement(
            name=name, required=True, evidence=_ev(JD, "Senior Backend Engineer", "jd.txt")
        )
    )
    # Even a CV that claims the very same credential must not make it 'held'.
    profile = _profile(with_cert=True)
    profile.certifications.append(Certification(name=name, evidence=_ev(CV, "Python", "cv.pdf")))
    table = build_match_table(
        profile=profile, requirements=requirements, canonicaliser=Canonicaliser(CATALOGUE)
    )
    certification = certification_report(
        requirements=requirements,
        profile=profile,
        catalogue=catalogue_certs(CATALOGUE),
        jd_text=JD,
        cv_text=CV,
    )
    scored = score_match_table(
        table,
        years_required=5,
        years_evidence=5,
        required_certifications=[c.name for c in requirements.certifications if c.required],
        held_certifications=[item["name"] for item in certification.entries if item["held"]],
    )
    payload = build_report(
        job_id=uuid.uuid4(),
        table=table,
        score=scored,
        certification=certification,
        narrative=Narrative(fit_summary="A plain read.", tips=[]),
        catalogue_rows=CATALOGUE,
        cv_text=CV,
        jd_text=JD,
        models={"manager": "m", "worker": "w"},
    )

    entry = next(item for item in payload["certs_required"] if item["name"] == name)
    assert entry["held"] is False
    assert entry["issuer"] is None
    assert scored.factors.cert_gate == 0.0
    assert any(name in warning for warning in payload["warnings"])
    assert any(
        item["side"] == "requirement" and item["text"] == name for item in payload["unmapped"]
    )


async def test_a_named_certification_has_no_new_warning() -> None:
    """A credential the catalogue knows keeps today's report exactly (T-077)."""
    requirements = _requirements()
    certification = certification_report(
        requirements=requirements,
        profile=_profile(with_cert=True),
        catalogue=catalogue_certs(CATALOGUE),
        jd_text=JD,
        cv_text=CV,
    )

    assert certification.warnings == []
    assert certification.entries[0]["held"] is True


async def test_a_scanned_certification_carries_its_date_into_the_held_evidence() -> None:
    """T-075: the report's `held_evidence` is what `freshness` reads, so the year must reach it."""
    from langchain_core.documents import Document

    from app.analysis.certs import catalogue_cert_terms
    from app.chains.support import pages_from_documents
    from app.matching.canonicalise import profile_from_scan, scan_document

    text = (
        "Backend engineer with five years of experience.\n\n"
        "Certifications\n\n"
        "AWS Certified Solutions Architect - Associate, 2025\n"
    )
    jd = "AWS Certified Solutions Architect - Associate is required."
    pages, full_text = pages_from_documents(
        [Document(page_content=text, metadata={"source": "cv.txt", "page": 1})]
    )
    scan = scan_document(
        full_text,
        Canonicaliser(CATALOGUE),
        pages=pages,
        certificates=catalogue_cert_terms(CATALOGUE),
    )
    certification = certification_report(
        requirements=Requirements(
            min_years=None,
            certifications=[
                CertificationRequirement(
                    name="AWS Certified Solutions Architect - Associate",
                    required=True,
                    evidence=_ev(jd, "AWS Certified Solutions Architect - Associate", "jd.txt"),
                )
            ],
        ),
        profile=profile_from_scan(scan),
        catalogue=catalogue_certs(CATALOGUE),
        jd_text=jd,
        cv_text=full_text,
    )

    entry = certification.entries[0]
    assert entry["held"] is True
    assert "2025" in entry["held_evidence"]


async def test_the_score_and_band_are_copied_not_recomputed() -> None:
    _, scored, _, payload = _payload()

    assert payload["score"] == scored.score
    assert payload["band"] == scored.band
    assert payload["factors"] == scored.factors.model_dump()


async def test_the_coverage_denominator_excludes_unmapped_requirements() -> None:
    requirements = _requirements()
    requirements.skills.append(
        SkillRequirement(
            name="Quantum Basket Weaving",
            required=True,
            evidence=_ev(JD, "Python", "jd.txt"),
        )
    )
    table = build_match_table(
        profile=_profile(), requirements=requirements, canonicaliser=Canonicaliser(CATALOGUE)
    )
    scored = score_match_table(table)

    assert scored.unmapped_requirements == 1
    assert scored.required_total == 3  # Python, Kubernetes, PostgreSQL — not the unmapped one
    assert scored.required_matched == 1  # the profile has Python, not PostgreSQL


async def test_the_three_sets_are_disjoint_and_complete() -> None:
    table = _table()

    matched = {row.canonical for row in table.matched}
    missing = {row.canonical for row in table.missing}
    excess = {row.canonical for row in table.excess}
    unmapped = [row.text for row in table.unmapped if row.side == "requirement"]

    assert not matched & missing
    assert not matched & excess
    assert not missing & excess
    assert unmapped == []
    assert len(table.matched) + len(table.missing) + len(unmapped) == 4


def test_the_seniority_ladder() -> None:
    under = CandidateProfile(
        skills=[],
        roles=[Role(title="Junior Developer", evidence=_ev(CV, "Python", "cv.pdf"))],
        years=YearsOfExperience(value=2, evidence=_ev(CV, "Python", "cv.pdf")),
    )
    par = CandidateProfile(
        skills=[],
        roles=[Role(title="Senior Engineer", evidence=_ev(CV, "Python", "cv.pdf"))],
        years=YearsOfExperience(value=8, evidence=_ev(CV, "Python", "cv.pdf")),
    )
    unknown = CandidateProfile(
        skills=[],
        roles=[Role(title="Engineer", evidence=_ev(CV, "Python", "cv.pdf"))],
        years=YearsOfExperience(value=8, evidence=_ev(CV, "Python", "cv.pdf")),
    )

    assert seniority_delta("We need a Senior Backend Engineer.", under) == 1
    assert seniority_delta("We need a Senior Backend Engineer.", par) == 0
    assert seniority_delta("We need a Backend Engineer.", unknown) == 0
    assert seniority_delta("We need a Mid-level engineer.", par) == -1


class _NarrativeModel:
    model_name = "fake-manager"

    def __init__(self, content: str) -> None:
        self.content = content

    async def ainvoke(self, _messages):
        return AIMessage(
            content=self.content,
            usage_metadata={"input_tokens": 7, "output_tokens": 7, "total_tokens": 14},
        )


class _BrokenModel:
    model_name = "fake-broken"

    async def ainvoke(self, _messages):
        raise RuntimeError("the provider is down")


async def _narrative(model) -> Narrative:
    async with async_session_factory() as session:
        return await write_narrative(
            session,
            job_id=uuid.uuid4(),
            score=45.0,
            band="moderate",
            factors={
                "required_coverage": 0.5,
                "nice_to_have": 1.0,
                "experience_fit": 1.0,
                "cert_gate": 1.0,
                "experience_delta": 0.0,
                "seniority_delta": 0,
            },
            gaps=["Kubernetes"],
            unmapped=["Quantum Basket Weaving"],
            certifications=[],
            model=model,
        )


async def test_the_model_writes_the_narrative() -> None:
    narrative = await _narrative(
        _NarrativeModel('{"fit_summary": "You are close.", "tips": ["Learn Kubernetes."]}')
    )

    assert narrative.fit_summary == "You are close."
    assert narrative.tips == ["Learn Kubernetes."]


async def test_the_narrative_asks_for_the_fast_manager(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, str] = {}

    async def fake_call_model(_db, *, role, step, **_kwargs):
        captured["role"] = role
        captured["step"] = step
        return AIMessage(
            content='{"fit_summary": "Fast and plain.", "tips": ["One."]}',
            usage_metadata={"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
        )

    monkeypatch.setattr("app.analysis.narrative.call_model", fake_call_model)
    narrative = await _narrative(None)

    assert captured == {"role": "manager_fast", "step": "narrative"}
    assert narrative.fit_summary == "Fast and plain."


@pytest.mark.parametrize(
    ("band", "expected"),
    [("strong", "Strong fit"), ("moderate", "Moderate fit"), ("weak", "Weak fit")],
)
def test_the_fallback_is_band_aware_and_non_empty(band: str, expected: str) -> None:
    narrative = fallback_narrative(band=band, gaps=["Kubernetes"], certifications=[])

    assert expected in narrative.fit_summary
    assert narrative.fit_summary
    assert narrative.tips


async def test_a_broken_narrative_falls_back_without_lying() -> None:
    narrative = await _narrative(_BrokenModel())

    assert "Moderate" in narrative.fit_summary
    assert narrative.tips


async def test_an_unparseable_narrative_falls_back() -> None:
    narrative = await _narrative(_NarrativeModel("not json at all"))

    assert narrative.fit_summary
    assert narrative.tips


async def test_markdown_fences_around_the_json_are_tolerated() -> None:
    narrative = await _narrative(
        _NarrativeModel('```json\n{"fit_summary": "Fine.", "tips": ["One."]}\n```')
    )

    assert narrative.fit_summary == "Fine."


async def test_the_row_is_written_once_and_matches_the_payload(
    migrated_schema: None,
) -> None:
    _, _, _, payload = _payload()
    job_id = uuid.uuid4()

    async with async_session_factory() as session:
        first = await write_analysis(session, job_id=job_id, payload=payload)
    async with async_session_factory() as session:
        second = await write_analysis(session, job_id=job_id, payload=payload)

    async with async_session_factory() as session:
        rows = list(await session.scalars(select(Analysis).where(Analysis.job_id == job_id)))
        await session.execute(delete(Analysis).where(Analysis.job_id == job_id))
        await session.commit()

    assert first.id != second.id
    assert len(rows) == 1
    row = rows[0]
    assert row.payload == second.payload == payload
    assert row.score == payload["score"]
    assert row.band == payload["band"]
    assert row.factors == payload["factors"]


async def test_the_columns_hold_no_document_text(migrated_schema: None) -> None:
    _, _, _, payload = _payload()
    job_id = uuid.uuid4()

    async with async_session_factory() as session:
        row = await write_analysis(session, job_id=job_id, payload=payload)

    columns = json.dumps(
        {
            "matched": row.matched,
            "missing": row.missing,
            "excess": row.excess,
            "certs_required": row.certs_required,
            "certs_missing": row.certs_missing,
            "learning_plan": row.learning_plan,
            "tips": row.tips,
            "fit_summary": row.fit_summary,
        }
    )

    async with async_session_factory() as session:
        await session.execute(delete(Analysis).where(Analysis.job_id == job_id))
        await session.commit()

    assert "Python engineer with five years" not in columns
    assert "Required: Python" not in columns


async def test_the_admin_view_shows_the_report_id_and_score(
    migrated_schema: None,
) -> None:
    from app.main import app

    async with async_session_factory() as session:
        job = await create_job(
            session,
            session_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            jd_text="We need Python.",
        )

    _, _, _, payload = _payload()
    async with async_session_factory() as session:
        row = await write_analysis(session, job_id=job.id, payload=payload)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/admin/jobs/{job.id}")

    async with async_session_factory() as session:
        await session.execute(delete(Analysis).where(Analysis.job_id == job.id))
        await session.execute(delete(Job).where(Job.id == job.id))
        await session.commit()

    assert response.status_code == 200
    analysis = response.json()["analysis"]
    assert isinstance(analysis["created_at"], str)
    assert {key: analysis[key] for key in ("id", "score", "band")} == {
        "id": str(row.id),
        "score": row.score,
        "band": row.band,
    }
    assert "payload" not in analysis
