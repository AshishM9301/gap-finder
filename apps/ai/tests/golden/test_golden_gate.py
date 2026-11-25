"""T-043: the golden gate — the dataset, the metrics, the baseline and the offline proof.

`pytest -q tests/golden` runs this file: it replays every labelled pair through the deterministic
surface, prints one line per metric (in the terminal summary, so `-q` cannot swallow it), and fails
when a metric drops below the committed baseline. No provider key is read and no socket is opened.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import socket
from pathlib import Path
from typing import Any

import pytest
from golden_gate import (
    BASELINE_PATH,
    DATASET_DIR,
    METRIC_NAMES,
    SURFACE_FLAGS,
    BaselineRegression,
    GateRun,
    Pair,
    assert_gate,
    dataset_files,
    evaluate_pairs,
    label_digest,
    load_pairs,
    run_gate,
    scan_fixture,
    scan_payload,
    store_lines,
)

from app.catalog.seed import build_catalog
from app.matching.canonicalise import Canonicaliser

#: Two capitalised words in a row is what a person's name looks like. Every such phrase in the
#: dataset is on this list — a new one must be checked by a human before it is added, so a real
#: name cannot slip into the fixtures unnoticed.
SAFE_PHRASES: frozenset[str] = frozenset(
    {
        "Amazon Web",
        "Apache Spark",
        "Application Security",
        "Automation Engineer",
        "Backend Developer",
        "Backend Engineer",
        "Certified Kubernetes",
        "Certified Machine",
        "Certified Solutions",
        "Cloud Administrator",
        "Cloud Platform",
        "Code Review",
        "Data Engineer",
        "End Testing",
        "Full Stack",
        "Integration Testing",
        "Junior Developer",
        "Kubernetes Administrator",
        "Linux Foundation",
        "Machine Learning",
        "Penetration Testing",
        "Platform Engineer",
        "Python Developer",
        "Quantum Basket",
        "Senior Frontend",
        "Technical Documentation",
        "Underwater Origami",
    }
)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?:\+?\d[^\w\n]?){9,}")
_NAMEISH = re.compile(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b")


@pytest.fixture(scope="module")
def gate(pytestconfig: Any) -> GateRun:
    """The measured run. The lines are stored before the verdict, so a failing gate still prints."""
    run = run_gate()
    store_lines(pytestconfig, run.lines())
    assert_gate(run)
    return run


# --- the gate itself ---------------------------------------------------------------------------


def test_the_gate_is_green_against_the_committed_baseline(gate: GateRun) -> None:
    assert gate.ok, gate.regressions
    assert set(gate.metrics) == set(METRIC_NAMES)
    recorded = gate.baseline["metrics"]
    for name in METRIC_NAMES:
        assert gate.metrics[name] + 1e-9 >= float(recorded[name]), name


def test_the_gate_prints_one_line_per_metric(gate: GateRun) -> None:
    lines = gate.lines()

    for name in METRIC_NAMES:
        measured = [line for line in lines if line.startswith(f"{name} ")]
        assert len(measured) == 1, name
        assert " = " in measured[0]
        assert re.search(r"= \d+\.\d{3}", measured[0]), name


def test_the_gate_is_deterministic() -> None:
    first = run_gate()
    second = run_gate()

    assert first.metrics == second.metrics
    assert [outcome.fingerprint for outcome in first.outcomes] == [
        outcome.fingerprint for outcome in second.outcomes
    ]
    assert [outcome.score for outcome in first.outcomes] == [
        outcome.score for outcome in second.outcomes
    ]


def test_the_gate_opens_no_socket_and_calls_no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("the golden gate opened a network connection")

    async def refuse_model(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("the golden gate called a model")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    for module_name in ("app.llm.caller", "app.analysis.narrative"):
        module = __import__(module_name, fromlist=["call_model"])
        if hasattr(module, "call_model"):
            monkeypatch.setattr(module, "call_model", refuse_model)

    run = run_gate()

    assert run.ok, run.regressions
    assert len(run.outcomes) == len(run.pairs)


def test_the_gate_covers_the_deterministic_surface(gate: GateRun) -> None:
    flags = gate.exercised()

    assert set(SURFACE_FLAGS) <= flags, sorted(set(SURFACE_FLAGS) - flags)
    for outcome in gate.outcomes:
        for name in (
            "matcher",
            "scorer",
            "planner",
            "report",
            "checks",
        ):
            assert name in outcome.executed, (outcome.pair_id, name)
        for check in ("schema", "evidence", "coverage", "arithmetic", "catalogue", "freshness"):
            assert f"check:{check}" in outcome.executed, (outcome.pair_id, check)


def test_a_stricter_baseline_fails_the_gate() -> None:
    recorded = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    recorded["metrics"]["match_recall"] = 1.001

    run = run_gate(baseline=recorded)

    assert not run.ok
    assert any("match_recall" in line for line in run.regressions)
    with pytest.raises(BaselineRegression, match="match_recall"):
        assert_gate(run)


def test_a_lowered_baseline_still_passes() -> None:
    """The baseline is a floor, not an equality — lowering it is the move EVAL.md forbids.

    This is the inverse of the test above: it proves the comparison is `measured < floor`, so a
    lowered baseline hides a regression instead of causing one. The gate cannot detect that; the
    review of the baseline diff has to.
    """
    recorded = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    recorded["metrics"]["match_recall"] = 0.9

    run = run_gate(baseline=recorded)

    assert run.ok
    assert run.metrics["match_recall"] == pytest.approx(1.0)


def test_a_dataset_that_shrank_fails_the_gate() -> None:
    recorded = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    recorded["dataset_pairs"] = int(recorded["dataset_pairs"]) + 1

    run = run_gate(baseline=recorded)

    assert not run.ok
    assert any("dataset has" in line for line in run.regressions)


def test_a_broken_extraction_fails_the_gate() -> None:
    target_id = "pair-01-node-backend-happy-path"
    pairs = []
    for pair in load_pairs():
        if pair.id == target_id:
            trimmed = pair.profile.model_copy(update={"skills": pair.profile.skills[1:]})
            pair = dataclasses.replace(pair, profile=trimmed)
        pairs.append(pair)

    run = run_gate(pairs=pairs)

    assert not run.ok
    assert any("match_recall" in line for line in run.regressions)


def test_a_broken_canonicaliser_fails_the_gate() -> None:
    # Empty aliases and the same canonical names: only exact and normalised matching survives, so
    # the alias-only pair (node / postgres / js) resolves nothing.
    rows = [{**row, "aliases": []} for row in build_catalog()]

    run = run_gate(catalogue_rows=rows)

    assert not run.ok
    assert any("match_recall" in line or "label_agreement" in line for line in run.regressions)


# --- the dataset -------------------------------------------------------------------------------


def test_the_dataset_has_at_least_twenty_hand_labelled_pairs() -> None:
    pairs = load_pairs()

    assert len(pairs) >= 20
    assert len({pair.id for pair in pairs}) == len(pairs)
    canonical = {row["skill"] for row in build_catalog()}
    for pair in pairs:
        assert pair.edge, pair.id
        labels = pair.labels
        assert labels["skills_held"] or labels["requirements"], pair.id
        assert set(labels["gaps"]) == set(labels["requirements"]) - set(labels["skills_held"]), (
            pair.id
        )
        for name in [
            *labels["skills_held"],
            *labels["requirements"],
            *labels["gaps"],
        ]:
            assert name in canonical, (pair.id, name)


def test_every_fixture_cites_its_own_document() -> None:
    for pair in load_pairs():
        profile_sets = (
            (pair.raw["profile"], pair.chain_profile, pair.cv_text),
            (pair.raw["scan"]["profile"], pair.profile, pair.cv_text),
        )
        for payload, profile, text in profile_sets:
            for item, skill in zip(payload["skills"], profile.skills, strict=True):
                span = text[skill.evidence.char_start : skill.evidence.char_end]
                assert span == item["quote"], (pair.id, item["name"])
            years = profile.years.evidence
            assert text[years.char_start : years.char_end] == payload["years"]["quote"]
            for item, cert in zip(
                payload.get("certifications", []), profile.certifications, strict=True
            ):
                span = text[cert.evidence.char_start : cert.evidence.char_end]
                assert span == item["quote"], (pair.id, item["name"])

        requirement_sets = (
            (pair.raw["requirements"], pair.chain_requirements, pair.jd_text),
            (pair.raw["scan"]["requirements"], pair.requirements, pair.jd_text),
        )
        for payload, requirements, text in requirement_sets:
            for item, requirement in zip(
                payload.get("skills", []), requirements.skills, strict=True
            ):
                span = text[requirement.evidence.char_start : requirement.evidence.char_end]
                assert span == item["quote"], (pair.id, item["name"])
            for item, requirement in zip(
                payload.get("certifications", []),
                requirements.certifications,
                strict=True,
            ):
                span = text[requirement.evidence.char_start : requirement.evidence.char_end]
                assert span == item["quote"], (pair.id, item["name"])
            declared = payload.get("min_years")
            if declared is not None:
                assert requirements.min_years is not None, pair.id
                years = requirements.min_years.evidence
                assert text[years.char_start : years.char_end] == declared["quote"], pair.id


def test_the_dataset_holds_no_personal_data() -> None:
    files = dataset_files()
    assert files, DATASET_DIR

    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "@" not in text, f"{path.name}: an e-mail address"
        assert not _PHONE.search(text), f"{path.name}: a phone-number-like digit run"
        for phrase in _NAMEISH.findall(text):
            assert phrase in SAFE_PHRASES, f"{path.name}: an unchecked name-like phrase {phrase}"


def test_the_baseline_is_committed_with_the_dataset() -> None:
    baseline = json.loads(Path(BASELINE_PATH).read_text(encoding="utf-8"))
    pairs = load_pairs()
    ids = {pair.id for pair in pairs}

    assert baseline["version"] == "golden-v2"
    assert int(baseline["reference_year"]) >= 2026
    assert int(baseline["dataset_pairs"]) == len(pairs)
    assert set(baseline["metrics"]) == set(METRIC_NAMES)
    assert set(baseline["scores"]) == ids
    assert set(baseline["recorded"]["fingerprint_sha256"]) == ids
    assert set(baseline["labels_v1_sha256"]) == ids
    assert baseline["decision"]["label_corrections"]
    assert "decision" in baseline["note"].lower()


def test_every_pair_is_a_pair_of_documents_and_nothing_else() -> None:
    for pair in load_pairs():
        assert isinstance(pair, Pair)
        assert pair.cv_text.strip() and pair.jd_text.strip()
        assert pair.cv_artifact.endswith(".txt") and pair.jd_artifact.endswith(".txt")


# --- T-069: the two fixture sets ---------------------------------------------------------------


def test_every_scan_fixture_is_the_scan_of_its_own_documents() -> None:
    """The recorded scan is the scan's own output: a catalogue change must re-record it."""
    rows = build_catalog()
    canonicaliser = Canonicaliser(rows)
    for pair in load_pairs():
        fresh = scan_fixture(
            pair.cv_text,
            pair.jd_text,
            cv_artifact=pair.cv_artifact,
            jd_artifact=pair.jd_artifact,
            canonicaliser=canonicaliser,
            catalogue_rows=rows,
        )

        assert fresh.profile == pair.profile, pair.id
        assert fresh.requirements == pair.requirements, pair.id
        assert fresh.level == pair.scan_level, pair.id
        assert scan_payload(fresh, pair.cv_text, pair.jd_text) == pair.raw["scan"], pair.id


def test_the_recorded_chain_fixtures_are_still_the_contract() -> None:
    """The chains' recorded output is replayed through the same code, byte for byte."""
    baseline = json.loads(Path(BASELINE_PATH).read_text(encoding="utf-8"))
    expected = baseline["recorded"]["fingerprint_sha256"]
    rows = build_catalog()
    pairs = [pair.as_recorded() for pair in load_pairs()]

    outcomes, stable = evaluate_pairs(
        pairs,
        canonicaliser=Canonicaliser(rows),
        catalogue_rows=rows,
        reference_year=int(baseline["reference_year"]),
    )
    actual = {
        outcome.pair_id: hashlib.sha256(outcome.fingerprint.encode("utf-8")).hexdigest()
        for outcome in outcomes
    }

    assert actual == expected
    assert all(stable)


def test_the_hand_labels_did_not_move_except_where_the_decision_names_it() -> None:
    """T-069's amended label rule: a correction is allowed only when it is written down."""
    baseline = json.loads(Path(BASELINE_PATH).read_text(encoding="utf-8"))
    recorded = baseline["labels_v1_sha256"]
    corrected = {entry["pair"] for entry in baseline["decision"]["label_corrections"]}
    pairs = load_pairs()

    assert set(recorded) == {pair.id for pair in pairs}
    for pair in pairs:
        digest = label_digest(pair.labels)
        if pair.id in corrected:
            assert digest != recorded[pair.id], pair.id
        else:
            assert digest == recorded[pair.id], pair.id


# --- T-047: the two naming edges the dataset already carries -----------------------------------


def test_the_alias_pair_matches_and_the_row_names_the_alias() -> None:
    """A CV that writes `Postgres` where the JD says `PostgreSQL`: matched, and the row says why.

    The recorded fixture is the one that carries the alias spelling (`postgres`); the scan names the
    skill by its canonical, so the alias evidence lives in the contract set (T-069).
    """
    from app.matching.canonicalise import Canonicaliser
    from app.matching.matcher import build_match_table

    pair = next(p for p in load_pairs() if p.id == "pair-08-alias-only").as_recorded()
    table = build_match_table(
        profile=pair.profile,
        requirements=pair.requirements,
        canonicaliser=Canonicaliser(build_catalog()),
    )
    row = next(row for row in table.matched if row.canonical == "postgresql")

    assert row.status == "matched"
    assert row.profile_skill == "postgres"
    assert row.profile_matched_by == "alias"
    assert row.profile_alias == "postgres"


def test_a_skill_the_catalogue_cannot_name_is_unmapped_never_a_gap_or_excess() -> None:
    """The matcher's fourth bucket: a question, not a gap — and never smuggled into `excess`."""
    from app.matching.canonicalise import Canonicaliser
    from app.matching.matcher import build_match_table

    pair = next(p for p in load_pairs() if p.id == "pair-22-profile-unmapped").as_recorded()
    table = build_match_table(
        profile=pair.profile,
        requirements=pair.requirements,
        canonicaliser=Canonicaliser(build_catalog()),
    )

    assert [row.text for row in table.unmapped if row.side == "profile"] == ["Underwater Origami"]
    accounted = {row.canonical for row in table.missing} | {row.canonical for row in table.excess}
    assert not any("underwater" in canonical for canonical in accounted)


def test_the_payload_carries_the_unmapped_pair_as_a_question() -> None:
    """T-048: the same pair, through the report builder — it is in `unmapped`, with its span.

    The scan cannot see the phrase (T-069's known limit), so this is the recorded contract's job.
    """
    pair = next(p for p in load_pairs() if p.id == "pair-22-profile-unmapped").as_recorded()
    rows = build_catalog()
    outcomes, _ = evaluate_pairs([pair], canonicaliser=Canonicaliser(rows), catalogue_rows=rows)
    outcome = outcomes[0]

    [entry] = [row for row in outcome.report["unmapped"] if row["side"] == "profile"]
    assert entry["text"] == "Underwater Origami"
    assert entry["evidence"]
    assert all(row["skill"] != "underwater-origami" for row in outcome.report["excess"])
    assert all(row["skill"] != "underwater-origami" for row in outcome.report["missing"])
