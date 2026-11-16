"""The six deterministic checks (ARCHITECTURE §7). Cheap, explainable, never a model call.

Each check answers only "did this pass?" — the names are the contract the report shows the user:
`schema`, `evidence`, `coverage`, `arithmetic`, `catalogue`, `freshness`. No check ever puts report
content into a message; a failure is a name.
"""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.evaluation.report_schema import ReportPayload
from app.scoring import recompute_score

CHECK_NAMES: tuple[str, ...] = (
    "schema",
    "evidence",
    "coverage",
    "arithmetic",
    "catalogue",
    "freshness",
)

_PUNCTUATION = re.compile(r"[^a-z0-9]+")
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def _norm(text: Any) -> str:
    return _PUNCTUATION.sub(" ", str(text).casefold()).strip()


@dataclass
class GateContext:
    """What the checks may read besides the report. All optional: a stored payload still checks."""

    catalogue_rows: list[dict[str, Any]] = field(default_factory=list)
    table: Any = None
    now_year: int | None = None


def _schema(report: dict[str, Any], context: GateContext) -> bool:
    try:
        ReportPayload.model_validate(report)
    except Exception:
        return False
    return True


def _evidence(report: dict[str, Any], context: GateContext) -> bool:
    for entry in report.get("missing", []):
        evidence = _norm(entry.get("jd_evidence", ""))
        if not evidence:
            return False
        claim = _norm(entry.get("requirement") or entry.get("skill", ""))
        if claim and claim not in evidence:
            return False
    for entry in report.get("matched", []):
        if not _norm(entry.get("jd_evidence", "")) or not _norm(entry.get("doc_evidence") or ""):
            return False
    return True


def _coverage(report: dict[str, Any], context: GateContext) -> bool:
    matched_rows = report.get("matched", [])
    missing_rows = report.get("missing", [])
    matched = {_norm(row.get("skill")) for row in matched_rows}
    missing = {_norm(row.get("skill")) for row in missing_rows}
    excess = {_norm(row.get("skill")) for row in report.get("excess", [])}

    if not matched.isdisjoint(missing) or not matched.isdisjoint(excess):
        return False
    if not missing.isdisjoint(excess):
        return False

    table = context.table
    if table is None:
        return True

    # The four-bucket partition, against the table the report was built from.
    table_matched = {_norm(row.canonical) for row in table.matched}
    table_missing = {_norm(row.canonical) for row in table.missing}
    if table_matched != matched or table_missing != missing:
        return False

    # **Rows, not sets** (T-043b). A JD that names a requirement twice asked twice — the scorer's
    # denominator counts the JD's own repetition (T-032) — so the report carries one entry per
    # mention. Comparing de-duplicated set sizes against the row count `requirement_count` made a
    # correct report look wrong and put a false `low_confidence` badge on it.
    if len(matched_rows) != len(table.matched) or len(missing_rows) != len(table.missing):
        return False

    unmapped = [row for row in table.unmapped if row.side == "requirement"]
    return len(matched_rows) + len(missing_rows) + len(unmapped) == table.requirement_count


def _arithmetic(report: dict[str, Any], context: GateContext) -> bool:
    try:
        return recompute_score(report["factors"]) == report["score"]
    except Exception:
        return False


def _catalogue(report: dict[str, Any], context: GateContext) -> bool:
    rows = context.catalogue_rows
    known_courses = {
        (row["skill"], _norm(course["name"]))
        for row in rows
        for course in (row.get("courses") or [])
    }
    known_certs = {_norm(cert["name"]) for row in rows for cert in (row.get("certs") or [])}

    for entry in report.get("missing", []):
        for course in entry.get("courses", []):
            if (entry["skill"], _norm(course.get("name"))) not in known_courses:
                return False
            if not str(course.get("url", "")).startswith("https://"):
                return False
        for cert in entry.get("certs", []):
            if not str(cert.get("url", "")).startswith("https://"):
                return False

    for cert in report.get("certs_required", []):
        key = _norm(cert.get("name", ""))
        if not any(name.startswith(key) or key.startswith(name) for name in known_certs):
            return False
    return True


def _freshness(report: dict[str, Any], context: GateContext) -> bool:
    now = context.now_year or datetime.now(UTC).year
    catalogue_certs = {
        _norm(cert["name"]): cert
        for row in context.catalogue_rows
        for cert in (row.get("certs") or [])
    }

    for cert in report.get("certs_required", []):
        if not cert.get("held"):
            continue
        text = str(cert.get("held_evidence") or "")
        years = _YEAR.findall(text)
        if not years:
            # An undated held certification cannot be proven current.
            return False

        acquired = int(years[-1])
        key = _norm(cert.get("name", ""))
        known = next(
            (
                value
                for name, value in catalogue_certs.items()
                if name.startswith(key) or key.startswith(name)
            ),
            None,
        )
        validity = (known or {}).get("validity_months")
        if validity and acquired + int(validity) // 12 < now:
            return False
    return True


_CHECKS = {
    "schema": _schema,
    "evidence": _evidence,
    "coverage": _coverage,
    "arithmetic": _arithmetic,
    "catalogue": _catalogue,
    "freshness": _freshness,
}


def evaluate(report: dict[str, Any], context: GateContext | None = None) -> list[str]:
    """The failed check names, in the contract's order. Empty means the report passed."""
    gate_context = context or GateContext()
    return [name for name in CHECK_NAMES if not _CHECKS[name](report, gate_context)]
