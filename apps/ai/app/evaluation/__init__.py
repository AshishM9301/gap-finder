"""The self-check gate: six deterministic checks, one repair pass, an advisory critic (T-035)."""

from app.evaluation.checks import CHECK_NAMES, GateContext, evaluate
from app.evaluation.critic import CriticVerdict, critique, facts_for_critic
from app.evaluation.gate import GateResult, repair_catalogue, run_gate
from app.evaluation.report_schema import ReportPayload

__all__ = [
    "CHECK_NAMES",
    "CriticVerdict",
    "GateContext",
    "GateResult",
    "ReportPayload",
    "critique",
    "evaluate",
    "facts_for_critic",
    "repair_catalogue",
    "run_gate",
]
