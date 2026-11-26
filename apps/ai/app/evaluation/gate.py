"""The gate: the checks, **one** repair pass, the critic, and the doubt made visible.

The design is deliberate: a report that still fails ships anyway with `low_confidence: true` and the
failed check names. A low-confidence report is a good outcome; a loop is a hang with a bill.
"""

import copy
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.evaluation.checks import GateContext, evaluate
from app.evaluation.critic import CriticVerdict

Repair = Callable[[dict[str, Any], list[str]], dict[str, Any] | None]
Critic = Callable[[dict[str, Any]], Any]


def _norm(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).casefold()).strip()


def apply_critic(report: dict[str, Any], verdict: CriticVerdict | None) -> list[str]:
    """The critic's only power: append `"critic"` to the failed checks (T-071).

    The late pass calls this **after** the report has shipped. A reject can add the badge and make
    the doubt visible; it can never change a score, a band, a factor or a check name.
    """
    failed = list(report.get("failed_checks") or [])
    if verdict is not None and verdict.verdict == "reject" and "critic" not in failed:
        failed.append("critic")
    return failed


@dataclass
class GateResult:
    report: dict[str, Any]
    failed_checks: list[str]
    low_confidence: bool
    repairs: int = 0
    critic: CriticVerdict | None = None


def repair_catalogue(
    report: dict[str, Any],
    failed: list[str],
    *,
    catalogue_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """The one repair we trust: remove courses/certs the catalogue does not carry.

    It never invents evidence and never changes a number — a wrong score is the user's to see, not
    ours to paper over.
    """
    if "catalogue" not in failed:
        return copy.deepcopy(report)

    repaired = copy.deepcopy(report)
    known_courses = {
        (row["skill"], _norm(course["name"]))
        for row in catalogue_rows
        for course in (row.get("courses") or [])
    }
    known_certs = {
        _norm(cert["name"]) for row in catalogue_rows for cert in (row.get("certs") or [])
    }

    for entry in repaired.get("missing", []):
        entry["courses"] = [
            course
            for course in entry.get("courses", [])
            if (entry["skill"], _norm(course.get("name"))) in known_courses
        ]
        entry["certs"] = [
            cert
            for cert in entry.get("certs", [])
            if any(name.startswith(_norm(cert.get("name"))) for name in known_certs)
        ]

    repaired["certs_required"] = [
        cert
        for cert in repaired.get("certs_required", [])
        if any(name.startswith(_norm(cert.get("name"))) for name in known_certs)
    ]
    return repaired


async def run_gate(
    report: dict[str, Any],
    *,
    context: GateContext | None = None,
    repair: Repair | None = None,
    critic: Critic | None = None,
) -> GateResult:
    """Run the checks, one repair pass if needed, then (only on a pass) the advisory critic."""
    gate_context = context or GateContext()
    failed = evaluate(report, gate_context)
    repairs = 0

    if failed and repair is not None:
        repairs = 1
        repaired = repair(report, list(failed))
        if repaired is not None:
            report = repaired
            failed = evaluate(report, gate_context)

    verdict: CriticVerdict | None = None
    if not failed and critic is not None:
        try:
            result = critic(report)
            verdict = await result if hasattr(result, "__await__") else result
        except Exception:
            verdict = None
        if verdict is not None and getattr(verdict, "verdict", None) == "reject":
            # An advisory override is recorded with its rationale; the check names stay stable
            # and `critic` is the extra, judge-side marker.
            failed = [*failed, "critic"]

    return GateResult(
        report=report,
        failed_checks=failed,
        low_confidence=bool(failed),
        repairs=repairs,
        critic=verdict,
    )
