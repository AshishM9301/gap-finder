"""T-035: the gate — one repair pass, the doubt made visible, the critic advisory."""

import json
import uuid

from sqlalchemy import delete, select

from app.analysis.store import write_analysis
from app.db.models import Analysis
from app.db.session import async_session_factory
from app.evaluation import CriticVerdict, GateContext, repair_catalogue, run_gate
from app.evaluation.gate import apply_critic
from app.scoring import recompute_score

CATALOGUE = [
    {
        "skill": "kubernetes",
        "display_name": "Kubernetes",
        "importance": 0.9,
        "prereqs": [],
        "certs": [],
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


def _report() -> dict:
    return {
        "job_id": "job-1",
        "score": recompute_score(FACTORS),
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
        "certs_required": [],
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


def _broken() -> dict:
    report = _report()
    report["score"] = round(report["score"] + 1.0, 1)
    return report


class _Counter:
    def __init__(self, fixed: dict | None = None) -> None:
        self.calls = 0
        self.fixed = fixed

    def __call__(self, report, failed):
        self.calls += 1
        return self.fixed if self.fixed is not None else report


async def test_a_clean_report_needs_no_repair() -> None:
    repair = _Counter()

    result = await run_gate(_report(), context=GateContext(catalogue_rows=CATALOGUE), repair=repair)

    assert result.repairs == 0
    assert result.failed_checks == []
    assert result.low_confidence is False
    assert repair.calls == 0


async def test_a_failed_check_triggers_exactly_one_repair() -> None:
    repair = _Counter()

    result = await run_gate(_broken(), context=GateContext(catalogue_rows=CATALOGUE), repair=repair)

    assert repair.calls == 1
    assert result.repairs == 1
    assert result.failed_checks == ["arithmetic"]
    assert result.low_confidence is True


async def test_a_repair_that_fixes_it_ships_confident() -> None:
    fixed = _report()

    result = await run_gate(
        _broken(),
        context=GateContext(catalogue_rows=CATALOGUE),
        repair=_Counter(fixed),
    )

    assert result.low_confidence is False
    assert result.failed_checks == []
    assert result.report["score"] == fixed["score"]


async def test_a_permanently_broken_report_still_ships() -> None:
    broken = _report()
    broken["missing"][0]["jd_evidence"] = ""

    result = await run_gate(
        broken, context=GateContext(catalogue_rows=CATALOGUE), repair=_Counter()
    )

    assert result.low_confidence is True
    assert result.failed_checks == ["evidence"]
    assert result.repairs == 1


async def test_the_gate_never_loops() -> None:
    broken = _report()
    broken["missing"][0]["jd_evidence"] = ""

    result = await run_gate(
        broken, context=GateContext(catalogue_rows=CATALOGUE), repair=_Counter()
    )

    assert result.repairs == 1
    assert isinstance(result.failed_checks, list)


async def test_the_catalogue_repair_drops_what_it_cannot_source() -> None:
    report = _report()
    report["missing"][0]["courses"][0]["name"] = "A Course Nobody Sells"

    result = await run_gate(
        report,
        context=GateContext(catalogue_rows=CATALOGUE),
        repair=lambda current, failed: repair_catalogue(current, failed, catalogue_rows=CATALOGUE),
    )

    assert result.failed_checks == []
    assert result.report["missing"][0]["courses"] == []


async def test_the_critic_can_override_an_accept() -> None:
    async def critic(_report: dict) -> CriticVerdict:
        return CriticVerdict(verdict="reject", rationale="The prose overstates the fit.")

    result = await run_gate(_report(), context=GateContext(catalogue_rows=CATALOGUE), critic=critic)

    assert result.low_confidence is True
    assert result.failed_checks == ["critic"]
    assert result.critic is not None
    assert result.critic.rationale


async def test_the_critic_can_accept() -> None:
    async def critic(_report: dict) -> CriticVerdict:
        return CriticVerdict(verdict="accept", rationale="Consistent.")

    result = await run_gate(_report(), context=GateContext(catalogue_rows=CATALOGUE), critic=critic)

    assert result.low_confidence is False
    assert result.failed_checks == []


async def test_a_failed_critic_is_ignored() -> None:
    async def critic(_report: dict) -> CriticVerdict:
        raise RuntimeError("the judge is down")

    result = await run_gate(_report(), context=GateContext(catalogue_rows=CATALOGUE), critic=critic)

    assert result.low_confidence is False


async def test_the_critic_does_not_run_when_a_check_failed() -> None:
    calls = {"n": 0}

    async def critic(_report: dict) -> CriticVerdict:
        calls["n"] += 1
        return CriticVerdict(verdict="accept", rationale="Fine.")

    await run_gate(_broken(), context=GateContext(catalogue_rows=CATALOGUE), critic=critic)

    assert calls["n"] == 0


async def test_the_row_carries_the_doubt(migrated_schema: None) -> None:
    broken = _report()
    broken["missing"][0]["jd_evidence"] = ""
    gate = await run_gate(broken, context=GateContext(catalogue_rows=CATALOGUE), repair=_Counter())
    payload = dict(gate.report)
    payload["low_confidence"] = gate.low_confidence
    payload["failed_checks"] = gate.failed_checks

    job_id = uuid.uuid4()
    async with async_session_factory() as session:
        await write_analysis(session, job_id=job_id, payload=payload)
    async with async_session_factory() as session:
        row = await session.scalar(select(Analysis).where(Analysis.job_id == job_id))
        await session.execute(delete(Analysis).where(Analysis.job_id == job_id))
        await session.commit()

    assert row is not None
    assert row.low_confidence is True
    assert row.failed_checks == ["evidence"]
    assert row.payload["failed_checks"] == ["evidence"]


def test_the_late_critic_only_appends_the_badge() -> None:
    report = _report()
    numbers = json.dumps({key: report[key] for key in ("score", "band", "factors")}, sort_keys=True)
    reject = CriticVerdict(verdict="reject", rationale="The prose overstates the fit.")

    assert apply_critic(report, reject) == ["critic"]
    assert (
        json.dumps({key: report[key] for key in ("score", "band", "factors")}, sort_keys=True)
        == numbers
    )
    assert apply_critic({"failed_checks": ["evidence"]}, reject) == ["evidence", "critic"]
    assert apply_critic({"failed_checks": ["critic"]}, reject) == ["critic"]
    assert (
        apply_critic({"failed_checks": []}, CriticVerdict(verdict="accept", rationale="Fine."))
        == []
    )


async def test_the_gate_does_not_leak_report_content() -> None:
    marker = "DO-NOT-ECHO-THIS-MARKER"
    broken = _report()
    broken["fit_summary"] = marker
    broken["missing"][0]["jd_evidence"] = ""

    result = await run_gate(
        broken, context=GateContext(catalogue_rows=CATALOGUE), repair=_Counter()
    )

    assert marker not in json.dumps(result.failed_checks)
    assert marker not in json.dumps(result.critic)
