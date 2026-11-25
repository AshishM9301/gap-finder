"""T-043/T-069: the golden gate — replay hand-labelled pairs through the deterministic surface.

The chains are the only non-deterministic part of the product, so the dataset stores their
**recorded output**: a candidate profile and a requirements set, in the chains' own shape (a
quote that resolves into the document). The gate replays those fixtures through the code that
must not drift: the canonicaliser, the matcher, the scorer, the certification report, the
learning plan, the report builder and the six checks (T-031 … T-035).

**T-069 added a second fixture set to every pair** — the deterministic scan's own output
(`scan_document` → `profile_from_scan`, T-064 … T-079, re-recorded from the same documents). The
gate **measures the scan set**; the chains' recorded output stays as the **contract** for the
deterministic surface, its fingerprints committed in the baseline, so a change to the matcher,
scorer, plan or report still shows up on the input the original gate was built on. A scan fixture
is recorded by the scan and never by hand: its skill `name` is a catalogue **canonical** and its
citation is the evidence span (T-078), so the chain's name-in-quote rule applies to the chain
fixtures only. A test re-runs the scan over every pair and refuses a fixture that is not its
output, so a catalogue or scan change cannot leave a stale recording behind.

Nothing here calls a model, opens a socket or reads the database. The catalogue is the committed
one (`build_catalog()`), so the gate is free and offline — which is the whole point: a check that
needs a provider key is a nightly job, not a build gate.

The **labels are the truth and the fixtures are the extraction**. A fixture that misses a skill
the labels say the CV has costs recall; a fixture that invents one costs precision; a fixture
whose JD quote does not contain the requirement costs citation correctness. A hand label the
document's own text contradicts may be corrected — named in the baseline's decision block — but
the labels never move to fit a fixture.
"""

from __future__ import annotations

import dataclasses
import functools
import hashlib
import json
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.analysis.certs import (
    catalogue_cert_terms,
    catalogue_certs,
    certification_report,
)
from app.analysis.narrative import Narrative
from app.analysis.plan import build_learning_plan
from app.analysis.report import build_report
from app.analysis.seniority import seniority_delta
from app.catalog.seed import build_catalog
from app.chains.requirements import flag_signal
from app.chains.support import (
    EvidenceError,
    Page,
    require_in_quote,
    require_number,
    resolve_evidence,
)
from app.evaluation.checks import CHECK_NAMES, GateContext, evaluate
from app.matching.canonicalise import (
    Canonicaliser,
    ScanError,
    profile_from_scan,
    scan_document,
)
from app.matching.matcher import MatchError, build_match_table
from app.parsers.base import detect_sections
from app.schemas.profile import (
    CandidateProfile,
    Certification,
    Education,
    Evidence,
    Role,
    Skill,
    YearsOfExperience,
)
from app.schemas.requirements import (
    CertificationRequirement,
    MinimumYears,
    Requirements,
    SkillRequirement,
)
from app.scoring import ScoringError, score_match_table

HERE = Path(__file__).resolve().parent
DATASET_DIR = HERE / "dataset"
BASELINE_PATH = HERE / "baseline.json"

#: The metrics the gate records, compares and prints. A new metric is a new baseline entry; a
#: metric that disappears from a run is a regression, not an omission.
METRIC_NAMES: tuple[str, ...] = (
    "match_recall",
    "match_precision",
    "citation_correctness",
    "label_agreement",
    "checks_agreement",
    "score_stability",
)

#: The deterministic surface the dataset must exercise (a test asserts every flag is on).
SURFACE_FLAGS: tuple[str, ...] = (
    "matcher",
    "matcher_alias",
    "matcher_normalised",
    "matcher_unmapped",
    "matcher_no_requirements",
    "scorer",
    "scorer_cert_gate",
    "planner",
    "report",
    "checks",
)

LABEL_KEYS: tuple[str, ...] = (
    "skills_held",
    "requirements",
    "gaps",
    "requirement_unmapped",
    "profile_unmapped",
    "certs_named",
    "certs_held",
    "expected_failed_checks",
)

_NAMESPACE = uuid.UUID("6f9c2b18-6a3f-4a52-9c1e-0f3c9b2d7a41")


class DatasetError(ValueError):
    """The dataset or its labels are malformed. Never user content in the message."""


class BaselineRegression(AssertionError):
    """A measured number is below the recorded baseline (or the dataset shrank)."""


# --- loading -----------------------------------------------------------------------------------


def _evidence(text: str, artifact: str, quote: str) -> Evidence:
    """Resolve a fixture quote to a real span, with the chains' own resolver."""
    page = Page(text=text, start=0, end=len(text), source=artifact, number=1)
    return resolve_evidence(quote, [page], text)


def _skills(payload: Sequence[Mapping[str, Any]], text: str, artifact: str) -> list[Skill]:
    built: list[Skill] = []
    for item in payload:
        require_in_quote(item["name"], item["quote"])
        built.append(Skill(name=item["name"], evidence=_evidence(text, artifact, item["quote"])))
    return built


def _candidate_profile(payload: Mapping[str, Any], cv_text: str, artifact: str) -> CandidateProfile:
    years_payload = payload["years"]
    require_number(years_payload["quote"], float(years_payload["value"]))
    roles = [
        Role(
            title=item["title"],
            employer=item.get("employer"),
            evidence=_evidence(cv_text, artifact, item["quote"]),
        )
        for item in payload.get("roles", [])
    ]
    for item, role in zip(payload.get("roles", []), roles, strict=True):
        require_in_quote(role.title, item["quote"])
    education = [
        Education(
            institution=item["institution"],
            degree=item.get("degree"),
            evidence=_evidence(cv_text, artifact, item["quote"]),
        )
        for item in payload.get("education", [])
    ]
    certifications = [
        Certification(
            name=item["name"],
            issuer=item.get("issuer"),
            evidence=_evidence(cv_text, artifact, item["quote"]),
        )
        for item in payload.get("certifications", [])
    ]
    for item, certification in zip(payload.get("certifications", []), certifications, strict=True):
        require_in_quote(certification.name, item["quote"])

    return CandidateProfile(
        skills=_skills(payload.get("skills", []), cv_text, artifact),
        roles=roles,
        years=YearsOfExperience(
            value=float(years_payload["value"]),
            evidence=_evidence(cv_text, artifact, years_payload["quote"]),
        ),
        education=education,
        certifications=certifications,
        prompt_versions={"profile": "golden-fixture"},
    )


def _requirements(payload: Mapping[str, Any], jd_text: str, artifact: str) -> Requirements:
    skills: list[SkillRequirement] = []
    for item in payload.get("skills", []):
        require_in_quote(item["name"], item["quote"])
        min_years = item.get("min_years")
        if min_years is not None:
            require_number(item["quote"], float(min_years))
        skills.append(
            SkillRequirement(
                name=item["name"],
                required=bool(item["required"]),
                min_years=float(min_years) if min_years is not None else None,
                evidence=_evidence(jd_text, artifact, item["quote"]),
            )
        )

    certifications: list[CertificationRequirement] = []
    for item in payload.get("certifications", []):
        require_in_quote(item["name"], item["quote"])
        certifications.append(
            CertificationRequirement(
                name=item["name"],
                required=bool(item["required"]),
                evidence=_evidence(jd_text, artifact, item["quote"]),
            )
        )

    min_years_payload = payload.get("min_years")
    min_years = None
    if min_years_payload is not None:
        require_number(min_years_payload["quote"], float(min_years_payload["value"]))
        min_years = MinimumYears(
            value=float(min_years_payload["value"]),
            evidence=_evidence(jd_text, artifact, min_years_payload["quote"]),
        )

    return Requirements(
        skills=skills,
        min_years=min_years,
        certifications=certifications,
        prompt_versions={"requirements": "golden-fixture"},
    )


# --- the scan's output: the measured fixture set (T-069) ---------------------------------------


@dataclass(frozen=True)
class ScanFixture:
    """What the deterministic scan read out of one pair — the extraction the gate measures."""

    profile: CandidateProfile
    requirements: Requirements
    level: int | None


def _page(text: str, artifact: str) -> Page:
    return Page(text=text, start=0, end=len(text), source=artifact, number=1)


def _quote(text: str, evidence: Evidence) -> str:
    return text[evidence.char_start : evidence.char_end]


def _number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value


def scan_fixture(
    cv_text: str,
    jd_text: str,
    *,
    cv_artifact: str,
    jd_artifact: str,
    canonicaliser: Canonicaliser,
    catalogue_rows: Sequence[Mapping[str, Any]],
) -> ScanFixture:
    """The pair's documents through the product's scan glue — the re-record's one source of truth.

    The profile side is `profile_from_scan`: skills by canonical, certifications by the catalogue's
    label, years and the span that states them (T-064/T-077/T-078). The requirement side is the
    same scan read with `suppress_issuer_skills=True` (T-076), the document's own terms as the names
    (what `_add_unlisted_skills` writes, T-068), and the flag reconciliation's verdict on each span
    (T-067). The CV's level rides separately: the profile has no level field, and `seniority_delta`
    takes the scan's reading as an explicit hint (T-079).
    """
    certificates = catalogue_cert_terms(catalogue_rows)
    cv_scan = scan_document(
        cv_text, canonicaliser, pages=[_page(cv_text, cv_artifact)], certificates=certificates
    )
    jd_scan = scan_document(
        jd_text,
        canonicaliser,
        pages=[_page(jd_text, jd_artifact)],
        certificates=certificates,
        suppress_issuer_skills=True,
    )
    try:
        profile = profile_from_scan(cv_scan)
    except ScanError as error:
        raise DatasetError("the scan found no stated years in a CV") from error
    profile = profile.model_copy(update={"prompt_versions": {"profile": "scan-fixture"}})

    sections = detect_sections(jd_text)
    skills: list[SkillRequirement] = []
    for item in jd_scan.skills:
        signal = flag_signal(jd_text, item.evidence, sections)
        skills.append(
            SkillRequirement(
                name=item.term,
                required=signal.required if signal is not None else True,
                evidence=item.evidence,
            )
        )
    certifications: list[CertificationRequirement] = []
    for item in jd_scan.certifications:
        signal = flag_signal(jd_text, item.evidence, sections)
        certifications.append(
            CertificationRequirement(
                name=item.name,
                required=signal.required if signal is not None else True,
                evidence=item.evidence,
            )
        )
    requirements = Requirements(
        skills=skills,
        min_years=(
            MinimumYears(value=jd_scan.years.value, evidence=jd_scan.years.evidence)
            if jd_scan.years is not None
            else None
        ),
        certifications=certifications,
        prompt_versions={"requirements": "scan-fixture"},
    )
    return ScanFixture(profile=profile, requirements=requirements, level=cv_scan.level)


def scan_payload(fixture: ScanFixture, cv_text: str, jd_text: str) -> dict[str, Any]:
    """The JSON block a pair commits for its scan fixture — every quote is an evidence span."""
    profile = fixture.profile
    years = profile.years
    min_years = fixture.requirements.min_years
    return {
        "level": fixture.level,
        "profile": {
            "skills": [
                {"name": item.name, "quote": _quote(cv_text, item.evidence)}
                for item in profile.skills
            ],
            "roles": [],
            "years": {"value": _number(years.value), "quote": _quote(cv_text, years.evidence)},
            "certifications": [
                {
                    "name": item.name,
                    "issuer": item.issuer,
                    "quote": _quote(cv_text, item.evidence),
                }
                for item in profile.certifications
            ],
        },
        "requirements": {
            "skills": [
                {
                    "name": item.name,
                    "required": item.required,
                    "min_years": item.min_years,
                    "quote": _quote(jd_text, item.evidence),
                }
                for item in fixture.requirements.skills
            ],
            "min_years": (
                {"value": _number(min_years.value), "quote": _quote(jd_text, min_years.evidence)}
                if min_years is not None
                else None
            ),
            "certifications": [
                {
                    "name": item.name,
                    "required": item.required,
                    "quote": _quote(jd_text, item.evidence),
                }
                for item in fixture.requirements.certifications
            ],
        },
    }


@functools.lru_cache(maxsize=1)
def _scan_index() -> tuple[frozenset[str], frozenset[str], Canonicaliser]:
    """The committed catalogue's scan contract: canonicals, certificate labels, a resolver."""
    rows = build_catalog()
    canonicals = frozenset(str(row["skill"]) for row in rows)
    labels = frozenset(str(cert["name"]) for row in rows for cert in row.get("certs") or [])
    return canonicals, labels, Canonicaliser(rows)


def _scan_profile(
    payload: Mapping[str, Any], text: str, artifact: str, pair_id: str
) -> CandidateProfile:
    """A committed scan profile, validated by the scan's contract (T-078), not the chain's.

    A scan skill's `name` is a catalogue canonical, so it is **not** in its quote; the evidence span
    is the citation. A scan certification's `name` is the catalogue's label (a credential the
    catalogue cannot name is never on the profile side, T-077). Roles stay empty (T-064): the level
    is the separate hint, and inventing a title is what this task exists to avoid.
    """
    canonicals, labels, _ = _scan_index()
    if payload.get("roles"):
        raise DatasetError(f"{pair_id}: a scan profile states a role (T-064 forbids it)")
    years_payload = payload.get("years") or {}
    require_number(years_payload["quote"], float(years_payload["value"]))

    skills: list[Skill] = []
    for item in payload.get("skills", []):
        if str(item["name"]) not in canonicals:
            raise DatasetError(f"{pair_id}: a scan skill is not a catalogue canonical")
        skills.append(Skill(name=item["name"], evidence=_evidence(text, artifact, item["quote"])))

    certifications: list[Certification] = []
    for item in payload.get("certifications", []):
        if str(item["name"]) not in labels:
            raise DatasetError(f"{pair_id}: a scan certification is not a catalogue label")
        certifications.append(
            Certification(
                name=item["name"],
                issuer=item.get("issuer"),
                evidence=_evidence(text, artifact, item["quote"]),
            )
        )

    return CandidateProfile(
        skills=skills,
        years=YearsOfExperience(
            value=float(years_payload["value"]),
            evidence=_evidence(text, artifact, years_payload["quote"]),
        ),
        certifications=certifications,
        prompt_versions={"profile": "scan-fixture"},
    )


def _scan_requirements(
    payload: Mapping[str, Any], text: str, artifact: str, pair_id: str
) -> Requirements:
    """A committed scan requirements set, validated by the scan's contract."""
    _, labels, canonicaliser = _scan_index()
    skills: list[SkillRequirement] = []
    for item in payload.get("skills", []):
        # The scan names a requirement by the document's own term; the matcher resolves it. A term
        # the catalogue cannot resolve could not have come out of the scan.
        if canonicaliser.canonicalise(str(item["name"])) is None:
            raise DatasetError(
                f"{pair_id}: a scan requirement does not resolve through the catalogue"
            )
        if item.get("min_years") is not None:
            raise DatasetError(f"{pair_id}: a scan requirement carries a per-skill years claim")
        skills.append(
            SkillRequirement(
                name=item["name"],
                required=bool(item["required"]),
                evidence=_evidence(text, artifact, item["quote"]),
            )
        )

    certifications: list[CertificationRequirement] = []
    for item in payload.get("certifications", []):
        name = str(item["name"])
        if name not in labels:
            # T-077: a credential the catalogue cannot name is the JD's own wording, and the
            # wording is a quote from the document.
            require_in_quote(name, item["quote"])
        certifications.append(
            CertificationRequirement(
                name=name,
                required=bool(item["required"]),
                evidence=_evidence(text, artifact, item["quote"]),
            )
        )

    min_years_payload = payload.get("min_years")
    min_years = None
    if min_years_payload is not None:
        require_number(min_years_payload["quote"], float(min_years_payload["value"]))
        min_years = MinimumYears(
            value=float(min_years_payload["value"]),
            evidence=_evidence(text, artifact, min_years_payload["quote"]),
        )

    return Requirements(
        skills=skills,
        min_years=min_years,
        certifications=certifications,
        prompt_versions={"requirements": "scan-fixture"},
    )


def label_digest(labels: Mapping[str, Any]) -> str:
    """The digest a pair's hand labels are pinned by — the labels-did-not-move test (T-069)."""
    return hashlib.sha256(json.dumps(labels, sort_keys=True).encode("utf-8")).hexdigest()


def _validate_labels(pair_id: str, labels: Mapping[str, Any]) -> None:
    missing = [key for key in LABEL_KEYS if key not in labels]
    if missing:
        raise DatasetError(f"{pair_id}: labels are missing {missing}")
    held = set(labels["skills_held"])
    wanted = set(labels["requirements"])
    if set(labels["gaps"]) != wanted - held:
        raise DatasetError(f"{pair_id}: the gap labels disagree with requirement - skills_held")
    unknown = [name for name in labels["expected_failed_checks"] if name not in CHECK_NAMES]
    if unknown:
        raise DatasetError(f"{pair_id}: expected_failed_checks names an unknown check {unknown}")


@dataclass(frozen=True)
class Pair:
    """One labelled pair: the two documents, both fixture sets, and the hand labels.

    `profile`/`requirements` are the **measured** set — the deterministic scan's output (T-069).
    `chain_profile`/`chain_requirements` are the chains' recorded output, kept as the contract for
    the deterministic surface; `as_recorded()` swaps them in. `scan_level` is the level the scan
    read in the CV, passed to `seniority_delta` explicitly because the profile has no level field
    (T-064/T-079).
    """

    id: str
    edge: str
    cv_text: str
    jd_text: str
    cv_artifact: str
    jd_artifact: str
    profile: CandidateProfile
    requirements: Requirements
    chain_profile: CandidateProfile
    chain_requirements: Requirements
    labels: Mapping[str, Any]
    raw: Mapping[str, Any]
    scan_level: int | None = None

    def as_recorded(self) -> Pair:
        """The same pair with the chains' recorded output as the active fixture set."""
        return dataclasses.replace(
            self,
            profile=self.chain_profile,
            requirements=self.chain_requirements,
            scan_level=None,
        )


def load_pair(payload: Mapping[str, Any]) -> Pair:
    pair_id = str(payload.get("id") or "").strip()
    if not pair_id:
        raise DatasetError("a pair has no id")
    edge = str(payload.get("edge") or "").strip()
    if not edge:
        raise DatasetError(f"{pair_id}: the pair does not say which edge it exists for")
    cv = payload.get("cv") or {}
    jd = payload.get("jd") or {}
    cv_text = str(cv.get("text") or "")
    jd_text = str(jd.get("text") or "")
    if not cv_text.strip() or not jd_text.strip():
        raise DatasetError(f"{pair_id}: a pair needs both a CV and a JD")
    labels = payload.get("labels") or {}
    _validate_labels(pair_id, labels)
    cv_artifact = str(cv.get("artifact") or "cv.txt")
    jd_artifact = str(jd.get("artifact") or "jd.txt")
    scan = payload.get("scan")
    if not isinstance(scan, Mapping) or not scan:
        raise DatasetError(f"{pair_id}: the pair has no scan fixture (T-069)")
    try:
        recorded_profile = _candidate_profile(payload.get("profile") or {}, cv_text, cv_artifact)
        recorded_requirements = _requirements(
            payload.get("requirements") or {}, jd_text, jd_artifact
        )
        profile = _scan_profile(scan.get("profile") or {}, cv_text, cv_artifact, pair_id)
        requirements = _scan_requirements(
            scan.get("requirements") or {}, jd_text, jd_artifact, pair_id
        )
    except EvidenceError as error:
        # The chains' own rule refused the fixture: a quote is not in its document. Never echo the
        # quote — the pair id and the fixed message are enough to fix it.
        raise DatasetError(
            f"{pair_id}: a fixture quote does not resolve into its document"
        ) from error
    level = scan.get("level")
    if level is not None and not isinstance(level, int):
        raise DatasetError(f"{pair_id}: the scan fixture's level is not an integer")

    return Pair(
        id=pair_id,
        edge=edge,
        cv_text=cv_text,
        jd_text=jd_text,
        cv_artifact=cv_artifact,
        jd_artifact=jd_artifact,
        profile=profile,
        requirements=requirements,
        chain_profile=recorded_profile,
        chain_requirements=recorded_requirements,
        labels=labels,
        raw=payload,
        scan_level=level,
    )


def dataset_files(dataset_dir: Path | None = None) -> list[Path]:
    """Every committed dataset file, sorted — the PII scan walks these."""
    root = Path(dataset_dir or DATASET_DIR)
    return sorted(path for path in root.glob("*.json"))


def load_pairs(dataset_dir: Path | None = None) -> list[Pair]:
    pairs: list[Pair] = []
    seen: set[str] = set()
    for path in dataset_files(dataset_dir):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise DatasetError(f"{path.name}: not valid JSON") from error
        pair = load_pair(payload)
        if pair.id in seen:
            raise DatasetError(f"{path.name}: duplicate pair id")
        seen.add(pair.id)
        pairs.append(pair)
    return pairs


# --- running one pair --------------------------------------------------------------------------


@dataclass
class PairOutcome:
    """What the deterministic code produced for one pair, in the labels' vocabulary."""

    pair_id: str
    edge: str
    matched: set[str]
    missing: set[str]
    excess: set[str]
    requirement_unmapped: list[str]
    profile_unmapped: list[str]
    score: float
    band: str
    failed_checks: list[str]
    certs_named: list[str]
    certs_held: set[str]
    plan_steps: int
    plan_hours: float
    jd_text: str
    report: dict[str, Any]
    executed: tuple[str, ...]
    fingerprint: str
    match_kinds: set[str] = field(default_factory=set)
    error: str | None = None


def _fingerprint(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, default=str)


def run_pair(
    pair: Pair,
    *,
    canonicaliser: Canonicaliser,
    catalogue_rows: Sequence[Mapping[str, Any]],
    reference_year: int,
) -> PairOutcome:
    """The whole deterministic pipeline for one pair, with no model call and no I/O."""
    try:
        table = build_match_table(
            profile=pair.profile,
            requirements=pair.requirements,
            canonicaliser=canonicaliser,
        )
        scored = score_match_table(
            table,
            years_required=(
                pair.requirements.min_years.value
                if pair.requirements.min_years is not None
                else None
            ),
            years_evidence=pair.profile.years.value,
            seniority_delta=seniority_delta(pair.jd_text, pair.profile, level=pair.scan_level),
            required_certifications=[
                cert.name for cert in pair.requirements.certifications if cert.required
            ],
            held_certifications=[cert.name for cert in pair.profile.certifications],
        )
    except (ScoringError, MatchError) as error:
        # A matcher that cannot resolve anything is a finding, not a crash: the gate records a
        # total miss and the metrics fail loudly.
        return PairOutcome(
            pair_id=pair.id,
            edge=pair.edge,
            matched=set(),
            missing=set(),
            excess=set(),
            requirement_unmapped=[],
            profile_unmapped=[],
            score=0.0,
            band="weak",
            failed_checks=[],
            certs_named=[],
            certs_held=set(),
            plan_steps=0,
            plan_hours=0.0,
            jd_text=pair.jd_text,
            report={},
            executed=("matcher",),
            fingerprint=_fingerprint({"error": type(error).__name__}),
            error=type(error).__name__,
        )

    certification = certification_report(
        requirements=pair.requirements,
        profile=pair.profile,
        catalogue=catalogue_certs(catalogue_rows),
        jd_text=pair.jd_text,
        cv_text=pair.cv_text,
    )
    plan = build_learning_plan(table=table, catalogue_rows=list(catalogue_rows))
    report = build_report(
        job_id=uuid.uuid5(_NAMESPACE, pair.id),
        table=table,
        score=scored,
        certification=certification,
        narrative=Narrative(
            fit_summary="A golden-fixture read: the prose is not what the gate measures.",
            tips=[],
        ),
        catalogue_rows=list(catalogue_rows),
        cv_text=pair.cv_text,
        jd_text=pair.jd_text,
        models={"manager": "golden-fixture", "worker": "golden-fixture"},
        plan=plan,
        created_at=datetime(reference_year, 1, 1, tzinfo=UTC),
    )
    failed = evaluate(
        report,
        GateContext(catalogue_rows=list(catalogue_rows), table=table, now_year=reference_year),
    )

    matched = {row.canonical for row in table.matched}
    missing = {row.canonical for row in table.missing}
    excess = {row.canonical for row in table.excess}
    match_kinds = {row.matched_by for row in [*table.matched, *table.excess]} | {
        row.profile_matched_by for row in table.matched if row.profile_matched_by is not None
    }
    certs_named = [entry["name"] for entry in report["certs_required"]]
    certs_held = {entry["name"] for entry in report["certs_required"] if entry["held"]}

    fingerprint = _fingerprint(
        {
            "score": scored.score,
            "band": scored.band,
            "factors": scored.factors.model_dump(),
            "matched": sorted(matched),
            "missing": sorted(missing),
            "excess": sorted(excess),
            "unmapped": sorted(
                [
                    *(row.text for row in table.unmapped if row.side == "requirement"),
                    *(row.text for row in table.unmapped if row.side == "profile"),
                ]
            ),
            "certs": report["certs_required"],
            "plan": report["learning_plan"],
            "failed_checks": failed,
        }
    )

    return PairOutcome(
        pair_id=pair.id,
        edge=pair.edge,
        matched=matched,
        missing=missing,
        excess=excess,
        requirement_unmapped=[row.text for row in table.unmapped if row.side == "requirement"],
        profile_unmapped=[row.text for row in table.unmapped if row.side == "profile"],
        score=scored.score,
        band=scored.band,
        failed_checks=failed,
        certs_named=certs_named,
        certs_held=certs_held,
        plan_steps=len(report["learning_plan"]),
        plan_hours=plan.total_hours,
        jd_text=pair.jd_text,
        report=report,
        executed=(
            "matcher",
            "scorer",
            "certification",
            "planner",
            "report",
            "checks",
            *(f"check:{name}" for name in CHECK_NAMES),
        ),
        fingerprint=fingerprint,
        match_kinds=match_kinds,
    )


# --- the gate ----------------------------------------------------------------------------------


def _ratio(numerator: float, denominator: float) -> float:
    """No denominator → nothing was measured, so there is nothing to miss."""
    return 1.0 if denominator == 0 else numerator / denominator


def _norm(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).casefold()).strip()


def _expected(pair: Pair) -> tuple[set[str], set[str], set[str]]:
    held = set(pair.labels["skills_held"])
    wanted = set(pair.labels["requirements"])
    return held & wanted, wanted - held, held - wanted


def _labels_agree(pair: Pair, outcome: PairOutcome) -> bool:
    expected_matched, expected_missing, expected_excess = _expected(pair)
    labels = pair.labels
    return (
        outcome.matched == expected_matched
        and outcome.missing == expected_missing
        and outcome.excess == expected_excess
        and sorted(outcome.requirement_unmapped) == sorted(labels["requirement_unmapped"])
        and sorted(outcome.profile_unmapped) == sorted(labels["profile_unmapped"])
        and outcome.certs_named == list(labels["certs_named"])
        and outcome.certs_held == set(labels["certs_held"])
    )


def _citation_ok(outcome: PairOutcome) -> tuple[int, int]:
    """Gaps whose JD span really contains the requirement and really comes from the JD."""
    correct = total = 0
    for entry in outcome.report.get("missing", []):
        total += 1
        claim = _norm(entry.get("requirement") or entry.get("skill", ""))
        evidence = _norm(entry.get("jd_evidence", ""))
        literal = str(entry.get("jd_evidence", ""))
        if claim and claim in evidence and literal and literal in outcome.jd_text:
            correct += 1
    return correct, total


@dataclass
class GateRun:
    """Every number the gate measures, plus the baseline it was compared against."""

    pairs: list[Pair]
    outcomes: list[PairOutcome]
    metrics: dict[str, float]
    baseline: dict[str, Any]
    regressions: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.regressions

    @property
    def reference_year(self) -> int:
        return int(self.baseline.get("reference_year") or 2026)

    def exercised(self) -> set[str]:
        flags: set[str] = set()
        if self.outcomes:
            flags.update({"matcher", "scorer", "report", "checks"})
        for outcome in self.outcomes:
            if outcome.error:
                continue
            if outcome.plan_steps:
                flags.add("planner")
            if outcome.certs_named:
                flags.add("scorer_cert_gate")
            if "alias" in outcome.match_kinds:
                flags.add("matcher_alias")
            if "normalised" in outcome.match_kinds:
                flags.add("matcher_normalised")
            if outcome.failed_checks:
                flags.add("checks_failing")
        for pair in self.pairs:
            if pair.labels["requirement_unmapped"] or pair.labels["profile_unmapped"]:
                flags.add("matcher_unmapped")
            if not pair.requirements.skills:
                flags.add("matcher_no_requirements")
        return flags

    def lines(self) -> list[str]:
        """The one-line-per-metric report, printed even under `pytest -q`."""
        baseline_metrics = self.baseline.get("metrics") or {}
        lines = [
            f"dataset: {len(self.pairs)} pair(s), reference year {self.reference_year}, "
            f"baseline {self.baseline.get('version') or '?'}",
            "fixtures: the deterministic scan's output (the chains' recording is the contract)",
        ]
        for name in METRIC_NAMES:
            actual = self.metrics.get(name, float("nan"))
            recorded = baseline_metrics.get(name)
            suffix = "" if recorded is None else f"  (baseline {float(recorded):.3f})"
            lines.append(f"{name:<21} = {actual:.3f}{suffix}")
        lines.append("verdict: " + ("PASS (no metric below its baseline)" if self.ok else "FAIL"))
        flags = self.exercised()
        lines.append("surface: " + ", ".join(sorted(flags)))
        for outcome in self.outcomes:
            state = outcome.error or "ok"
            lines.append(
                f"  {outcome.pair_id:<46} score {outcome.score:>5.1f} {outcome.band:<8}"
                f" matched {len(outcome.matched)} missing {len(outcome.missing)}"
                f" excess {len(outcome.excess)} checks {outcome.failed_checks or 'pass'}"
                f" [{state}]"
            )
        if self.regressions:
            lines.append("regressions: " + "; ".join(self.regressions))
        return lines


def _measure(
    pairs: Sequence[Pair], outcomes: Sequence[PairOutcome], stable: Sequence[bool]
) -> dict[str, float]:
    expected_total = found_total = true_positive = 0
    citation_correct = citation_total = 0
    labelled = checks_ok = 0

    for pair, outcome in zip(pairs, outcomes, strict=True):
        expected_matched, _, _ = _expected(pair)
        expected_total += len(expected_matched)
        found_total += len(outcome.matched)
        true_positive += len(outcome.matched & expected_matched)

        correct, total = _citation_ok(outcome)
        citation_correct += correct
        citation_total += total

        labelled += 1 if _labels_agree(pair, outcome) else 0
        checks_ok += (
            1 if outcome.failed_checks == list(pair.labels["expected_failed_checks"]) else 0
        )

    return {
        "match_recall": _ratio(true_positive, expected_total),
        "match_precision": _ratio(true_positive, found_total),
        "citation_correctness": _ratio(citation_correct, citation_total),
        "label_agreement": _ratio(labelled, len(pairs)),
        "checks_agreement": _ratio(checks_ok, len(pairs)),
        "score_stability": _ratio(sum(1 for flag in stable if flag), len(pairs)),
    }


def evaluate_pairs(
    pairs: Sequence[Pair],
    *,
    canonicaliser: Canonicaliser,
    catalogue_rows: Sequence[Mapping[str, Any]],
    reference_year: int = 2026,
) -> tuple[list[PairOutcome], list[bool]]:
    """Replay every pair twice: the second run is the determinism measurement (T-043)."""
    outcomes: list[PairOutcome] = []
    stable: list[bool] = []
    for pair in pairs:
        first = run_pair(
            pair,
            canonicaliser=canonicaliser,
            catalogue_rows=catalogue_rows,
            reference_year=reference_year,
        )
        second = run_pair(
            pair,
            canonicaliser=canonicaliser,
            catalogue_rows=catalogue_rows,
            reference_year=reference_year,
        )
        outcomes.append(first)
        stable.append(first.fingerprint == second.fingerprint)
    return outcomes, stable


def run_gate(
    *,
    dataset_dir: Path | None = None,
    baseline_path: Path | None = None,
    pairs: Sequence[Pair] | None = None,
    baseline: Mapping[str, Any] | None = None,
    canonicaliser: Canonicaliser | None = None,
    catalogue_rows: Sequence[Mapping[str, Any]] | None = None,
) -> GateRun:
    """Load the dataset, replay it twice per pair, measure, and compare to the baseline."""
    dataset = list(pairs if pairs is not None else load_pairs(dataset_dir))
    recorded = dict(
        baseline
        if baseline is not None
        else json.loads(Path(baseline_path or BASELINE_PATH).read_text(encoding="utf-8"))
    )
    rows = list(catalogue_rows if catalogue_rows is not None else build_catalog())
    index = canonicaliser or Canonicaliser(rows)
    reference_year = int(recorded.get("reference_year") or 2026)

    outcomes, stable = evaluate_pairs(
        dataset,
        canonicaliser=index,
        catalogue_rows=rows,
        reference_year=reference_year,
    )

    metrics = _measure(dataset, outcomes, stable)

    regressions: list[str] = []
    recorded_pairs = recorded.get("dataset_pairs")
    if isinstance(recorded_pairs, int) and len(dataset) < recorded_pairs:
        regressions.append(
            f"dataset has {len(dataset)} pairs, the baseline recorded {recorded_pairs}"
        )
    for name in METRIC_NAMES:
        floor = (recorded.get("metrics") or {}).get(name)
        if floor is None:
            regressions.append(f"{name} is not in the baseline")
        elif metrics[name] + 1e-9 < float(floor):
            regressions.append(f"{name} {metrics[name]:.3f} < baseline {float(floor):.3f}")

    return GateRun(
        pairs=dataset,
        outcomes=outcomes,
        metrics=metrics,
        baseline=recorded,
        regressions=regressions,
    )


def assert_gate(run: GateRun) -> None:
    """Fail the build when a number is below the baseline or the dataset shrank."""
    if run.regressions:
        raise BaselineRegression(
            "the golden gate is below its baseline: " + "; ".join(run.regressions)
        )


# --- showing the numbers under `pytest -q` ------------------------------------------------------

_LINES_ATTR = "_golden_gate_lines"


def store_lines(config: Any, lines: Sequence[str]) -> None:
    """Hand the measured report to the local conftest's terminal-summary hook."""
    setattr(config, _LINES_ATTR, list(lines))


def stored_lines(config: Any) -> list[str]:
    return list(getattr(config, _LINES_ATTR, None) or [])
