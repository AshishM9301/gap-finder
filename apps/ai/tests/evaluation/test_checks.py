"""T-035: the six checks — each caught on its own, the corrupted report, the stable names."""

import json

from app.evaluation import CHECK_NAMES, GateContext, evaluate
from app.scoring import recompute_score

CATALOGUE = [
    {
        "skill": "kubernetes",
        "display_name": "Kubernetes",
        "importance": 0.9,
        "prereqs": [],
        "certs": [
            {
                "name": "CKA",
                "issuer": "CNCF",
                "url": "https://example.test/cka",
                "validity_months": 36,
            }
        ],
        "courses": [
            {
                "name": "Kubernetes Basics",
                "provider": "Coursera",
                "url": "https://example.test/k8s",
                "hours": 10,
                "price_usd": 0,
                "free": True,
                "level": "beginner",
            }
        ],
    }
]

FACTORS = {
    "required_coverage": 0.5,
    "nice_to_have": 1.0,
    "experience_fit": 1.0,
    "cert_gate": 1.0,
    "experience_delta": 0.0,
    "seniority_delta": 0,
}


def _clean() -> dict:
    score = recompute_score(FACTORS)
    return {
        "job_id": "job-1",
        "score": score,
        "band": "moderate",
        "factors": dict(FACTORS),
        "matched": [],
        "missing": [
            {
                "skill": "kubernetes",
                "requirement": "Kubernetes",
                "importance": 0.9,
                "required": True,
                "jd_evidence": "Kubernetes is required.",
                "doc_evidence": None,
                "courses": [
                    {
                        "name": "Kubernetes Basics",
                        "provider": "Coursera",
                        "url": "https://example.test/k8s",
                        "hours": 10,
                        "price_usd": 0,
                        "free": True,
                    }
                ],
                "certs": [],
            }
        ],
        "excess": [],
        "certs_required": [
            {
                "name": "CKA",
                "issuer": "CNCF",
                "required": True,
                "held": True,
                "evidence": "CKA is required.",
                "held_evidence": "CKA certified in 2024.",
            }
        ],
        "certs_missing": [],
        "learning_plan": [
            {"step": 1, "skill": "kubernetes", "prereqs": [], "est_hours": 10, "free": True}
        ],
        "tips": ["Learn Kubernetes."],
        "fit_summary": "A moderate read.",
        "low_confidence": False,
        "failed_checks": [],
        "models": {"manager": "m", "worker": "w"},
        "created_at": "2026-01-01T00:00:00+00:00",
    }


def _context(now_year: int = 2026) -> GateContext:
    return GateContext(catalogue_rows=CATALOGUE, now_year=now_year)


def test_a_clean_report_passes_all_six() -> None:
    assert evaluate(_clean(), _context()) == []


def test_the_check_names_are_stable() -> None:
    assert CHECK_NAMES == (
        "schema",
        "evidence",
        "coverage",
        "arithmetic",
        "catalogue",
        "freshness",
    )


def test_the_schema_check() -> None:
    report = _clean()
    del report["job_id"]

    assert evaluate(report, _context()) == ["schema"]


def test_the_schema_check_rejects_a_wrong_type() -> None:
    report = _clean()
    report["band"] = "excellent"

    assert evaluate(report, _context()) == ["schema"]


def test_the_evidence_check() -> None:
    report = _clean()
    report["missing"][0]["jd_evidence"] = ""

    assert evaluate(report, _context()) == ["evidence"]


def test_the_evidence_check_rejects_a_span_that_does_not_contain_the_claim() -> None:
    report = _clean()
    report["missing"][0]["jd_evidence"] = "We value teamwork."

    assert evaluate(report, _context()) == ["evidence"]


def test_the_coverage_check() -> None:
    report = _clean()
    report["matched"] = [
        {
            "skill": "kubernetes",
            "requirement": "Kubernetes",
            "jd_evidence": "Kubernetes is required.",
            "doc_evidence": "Kubernetes engineer.",
        }
    ]

    assert evaluate(report, _context()) == ["coverage"]


def test_the_arithmetic_check() -> None:
    report = _clean()
    report["score"] = round(report["score"] + 0.1, 1)

    assert evaluate(report, _context()) == ["arithmetic"]


def test_the_catalogue_check() -> None:
    report = _clean()
    report["missing"][0]["courses"][0]["name"] = "A Course Nobody Sells"

    assert evaluate(report, _context()) == ["catalogue"]


def test_the_catalogue_check_rejects_an_unknown_certification() -> None:
    report = _clean()
    report["certs_required"][0]["name"] = "PMP"

    assert evaluate(report, _context()) == ["catalogue"]


def test_the_freshness_check_rejects_an_undated_certification() -> None:
    report = _clean()
    report["certs_required"][0]["held_evidence"] = "CKA certified."

    assert evaluate(report, _context()) == ["freshness"]


def test_the_freshness_check_rejects_a_stale_certification() -> None:
    report = _clean()
    report["certs_required"][0]["held_evidence"] = "CKA certified in 2019."

    # 36 months of validity puts a 2019 certificate out of date by 2026.
    assert evaluate(report, _context()) == ["freshness"]


def test_a_corrupted_report_is_caught_by_two_checks() -> None:
    report = _clean()
    report["missing"][0]["jd_evidence"] = ""
    report["score"] = 99.0

    assert evaluate(report, _context()) == ["evidence", "arithmetic"]


def test_a_corrupted_report_never_leaks_its_content() -> None:
    marker = "SECRET-REPORT-MARKER"
    report = _clean()
    report["missing"][0]["jd_evidence"] = ""
    report["fit_summary"] = marker

    failed = evaluate(report, _context())

    assert failed == ["evidence"]
    assert marker not in json.dumps(failed)


def test_coverage_against_the_match_table() -> None:
    from app.matching.models import MatchTable, RequirementRow, UnmappedText
    from app.schemas.profile import Evidence

    evidence = Evidence(artifact="jd", span="chars 0-1", char_start=0, char_end=1, page=1)
    table = MatchTable(
        missing=[
            RequirementRow(
                requirement="Kubernetes",
                status="missing",
                canonical="kubernetes",
                display_name="Kubernetes",
                required=True,
                matched_by="exact",
                jd_evidence=evidence,
            )
        ],
        unmapped=[UnmappedText(side="requirement", text="Quantum", evidence=evidence)],
    )

    assert evaluate(_clean(), GateContext(catalogue_rows=CATALOGUE, table=table)) == []
