"""Build the report payload in exactly the shape `docs/API.md` §4 fixes.

Everything numeric is copied from T-032's `ScoreResult` — the builder never recomputes a score,
a band or a factor. Every row carries the evidence the chains resolved, as the literal text of the
span, because a gap without evidence fails the gate (T-035).
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from app.analysis.certs import CertificationReport
from app.analysis.narrative import Narrative
from app.analysis.plan import LearningPlan, ordered_courses
from app.matching.models import MatchTable, split_flag_overrides
from app.matching.models import RequirementRow as MatchRow
from app.scoring.models import ScoreResult

#: T-080: the one sentence for an input the analysis could not read. It travels in the payload so
#: the page and the Markdown download quote the same words, not two paraphrases of them.
SENIORITY_NOTE = (
    "We could not read your title, so the score does not give you the benefit of the doubt."
)

#: `docs/API.md` §4, the contract. The test asserts the payload has exactly these keys.
REPORT_KEYS = {
    "job_id",
    "score",
    "band",
    "factors",
    "seniority_note",
    "matched",
    "missing",
    "excess",
    "unmapped",
    "certs_required",
    "certs_missing",
    "learning_plan",
    "tips",
    "fit_summary",
    "warnings",
    "judgements",
    "catalogue_rows",
    "low_confidence",
    "failed_checks",
    "models",
    "created_at",
}


def span_text(full_text: str, evidence: Any) -> str:
    """The literal text behind an evidence span (clamped, so a bad offset cannot crash)."""
    start = max(0, min(len(full_text), int(evidence.char_start)))
    end = max(start, min(len(full_text), int(evidence.char_end)))
    return full_text[start:end]


def jd_line(text: str, evidence: Any) -> str:
    """The JD's own line the requirement's span sits on — the basis for its flag (T-067)."""
    start = max(0, min(len(text), int(evidence.char_start)))
    end = max(start, min(len(text), int(evidence.char_end)))
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    return text[line_start:line_end].strip()


def _courses_for(
    skill: str, courses: dict[str, list[dict[str, Any]]], plan: LearningPlan | None = None
) -> list[dict[str, Any]]:
    chosen = (
        plan.courses.get(skill, []) if plan is not None else ordered_courses(courses.get(skill, []))
    )
    return [
        {
            "name": course["name"],
            "provider": course["provider"],
            "url": course["url"],
            "hours": course["hours"],
            "price_usd": course["price_usd"],
            "free": course["free"],
        }
        for course in chosen
    ]


def _certs_for(skill: str, certs: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [
        {
            "name": cert["name"],
            "issuer": cert["issuer"],
            "required": False,
            "url": cert["url"],
        }
        for cert in certs.get(skill, [])
    ]


def _matched_entry(
    row: MatchRow, cv_text: str, jd_text: str, flag_notes: dict[str, str]
) -> dict[str, Any]:
    return {
        "skill": row.canonical,
        "requirement": row.requirement,
        "required": row.required,
        "jd_evidence": span_text(jd_text, row.jd_evidence),
        "jd_line": jd_line(jd_text, row.jd_evidence),
        "flag_note": flag_notes.get(row.requirement),
        "doc_evidence": (
            span_text(cv_text, row.profile_evidence) if row.profile_evidence else None
        ),
    }


def _missing_entry(
    row: MatchRow,
    *,
    jd_text: str,
    importance: dict[str, float],
    courses: dict[str, list[dict[str, Any]]],
    certs: dict[str, list[dict[str, Any]]],
    flag_notes: dict[str, str],
    plan: LearningPlan | None = None,
) -> dict[str, Any]:
    return {
        "skill": row.canonical,
        "requirement": row.requirement,
        "importance": importance.get(row.canonical, 0.5),
        "required": row.required,
        "jd_evidence": span_text(jd_text, row.jd_evidence),
        "jd_line": jd_line(jd_text, row.jd_evidence),
        "flag_note": flag_notes.get(row.requirement),
        "doc_evidence": None,
        "courses": _courses_for(row.canonical, courses, plan),
        "certs": _certs_for(row.canonical, certs),
    }


def _judgement_entries(table: MatchTable, cv_text: str) -> list[dict[str, Any]]:
    """The verdicts the judgement call reached, for the matched rows that carry one (T-066).

    A matched skill is not just "matched": a span the triage could not read was judged, and the
    report says how strongly the sentence supports it. The row order is the table's, so two builds
    of the same table are byte-identical.
    """
    entries: list[dict[str, Any]] = []
    for row in table.matched:
        evidence = row.profile_evidence
        if evidence is None or evidence.judgement is None:
            continue
        entries.append(
            {
                "skill": row.canonical,
                "strength": evidence.judgement.strength,
                "trigger": evidence.judgement.trigger,
                "doc_evidence": span_text(cv_text, evidence),
            }
        )
    return entries


def _unmapped_entries(table: MatchTable, cv_text: str, jd_text: str) -> list[dict[str, Any]]:
    """Free text with no catalogue entry, from **both** sides (T-048).

    A skill the catalogue cannot name is a question about our catalogue, not a gap for the
    candidate and not an "extra" they chose. `side` says whose text it is; `evidence` is the
    document's own span, so the user can see what we could not place.
    """
    entries: list[dict[str, Any]] = []
    for row in table.unmapped:
        document = cv_text if row.side == "profile" else jd_text
        entries.append(
            {
                "side": row.side,
                "text": row.text,
                "evidence": span_text(document, row.evidence),
            }
        )
    return entries


def build_report(
    *,
    job_id: Any,
    table: MatchTable,
    score: ScoreResult,
    certification: CertificationReport,
    narrative: Narrative,
    catalogue_rows: list[dict[str, Any]],
    cv_text: str,
    jd_text: str,
    models: dict[str, str],
    plan: LearningPlan | None = None,
    created_at: datetime | None = None,
    warnings: Sequence[str] = (),
) -> dict[str, Any]:
    """The payload. `score`, `band` and `factors` come from the scorer untouched."""
    # T-067: the chain's per-requirement flag notes travel in `warnings`; the entry they name gets
    # the note, and the prefix never reaches the page's warning list.
    flag_notes, warnings = split_flag_overrides(warnings)

    importance = {row["skill"]: float(row["importance"]) for row in catalogue_rows}
    courses = {row["skill"]: list(row.get("courses") or []) for row in catalogue_rows}
    certs = {row["skill"]: list(row.get("certs") or []) for row in catalogue_rows}

    matched = [_matched_entry(row, cv_text, jd_text, flag_notes) for row in table.matched]

    missing = [
        _missing_entry(
            row,
            jd_text=jd_text,
            importance=importance,
            courses=courses,
            certs=certs,
            flag_notes=flag_notes,
            plan=plan,
        )
        for row in table.missing
    ]
    # Most important first; ties by canonical name so the order is deterministic.
    missing.sort(key=lambda entry: (-entry["importance"], entry["skill"]))

    factors = score.factors.model_dump()
    if score.seniority_unread:
        # The late narrative pass reads only the payload's factors (T-071): give it the fact that
        # the +1 is a default, not a reading. `ScoreFactors` itself is untouched — the golden
        # contract pins its fingerprint (T-069). The page reads `seniority_note` below instead.
        factors["seniority_unread"] = True

    return {
        "job_id": str(job_id),
        "score": score.score,
        "band": score.band,
        "factors": factors,
        "seniority_note": SENIORITY_NOTE if score.seniority_unread else None,
        "matched": matched,
        "missing": missing,
        "excess": [{"skill": row.canonical} for row in table.excess],
        "unmapped": [*_unmapped_entries(table, cv_text, jd_text), *certification.unmapped],
        "certs_required": certification.entries,
        "certs_missing": certification.missing,
        "learning_plan": list(plan.steps) if plan is not None else [],
        "tips": narrative.tips,
        "fit_summary": narrative.fit_summary,
        "warnings": [*warnings, *certification.warnings],
        "judgements": _judgement_entries(table, cv_text),
        "catalogue_rows": len(catalogue_rows),
        "low_confidence": False,
        "failed_checks": [],
        "models": models,
        "created_at": (created_at or datetime.now(UTC)).isoformat(),
    }
