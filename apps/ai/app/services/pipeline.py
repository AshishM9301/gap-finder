"""The real job pipeline: upload → parse → profile → requirements → artefacts → report.

Called by the worker handler. The rows hold pointers; `data/artifacts/{job_id}/` holds the content.
The chains record their own `llm_calls` rows — this module never records a model call twice.
"""

import logging
import re
import uuid
from dataclasses import asdict
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.manager import apply_decision, verify_task
from app.agents.schemas import (
    Artifact as ReportArtifact,
)
from app.agents.schemas import (
    Brief,
    BriefBudget,
    BriefOutput,
    Claim,
    EvidenceRef,
    SelfCheck,
    TaskReport,
)
from app.analysis import (
    build_learning_plan,
    build_report,
    catalogue_certs,
    certification_report,
    seniority_delta,
    write_analysis,
)
from app.analysis.certs import catalogue_cert_terms
from app.analysis.narrative import fallback_narrative, polish_narrative
from app.catalog.models import SkillCatalog
from app.chains.requirements import flag_signal
from app.chains.support import (
    Page,
    ambiguous_span,
    judgement_warning,
    pages_from_documents,
    read_window,
)
from app.core.config import get_settings
from app.db.models import Analysis, LLMCall, Task
from app.db.models import TaskReport as TaskReportRow
from app.db.session import async_session_factory
from app.evaluation import GateContext, critique, repair_catalogue, run_gate
from app.evaluation.gate import apply_critic
from app.llm.registry import model_for
from app.matching import Canonicaliser, build_match_table
from app.matching.canonicalise import ScanError, profile_from_scan, scan_document
from app.observability.usage import record_scan_diagnostics
from app.parsers import (
    DOCX_MIME,
    PDF_MIME,
    ParserError,
    parse_document,
)
from app.parsers.base import detect_sections
from app.queue.models import Job
from app.schemas.profile import CandidateProfile, Skill
from app.schemas.requirements import (
    CertificationRequirement,
    MinimumYears,
    Requirements,
    SkillRequirement,
)
from app.scoring import ScoringError, score_match_table
from app.services.artifacts import ArtifactWriter
from app.schemas.profile import CandidateProfile, Evidence, Skill, YearsOfExperience

logger = logging.getLogger(__name__)

TEXT_MIME = "text/plain"
MARKDOWN_MIME = "text/markdown"


class PipelineError(RuntimeError):
    """A user-safe failure. The message never contains the document or the JD text."""


#: A JD with hundreds of requirements is a pathological input, not a big document: each item is
#: deterministic work, so the model-call budget cannot bound it. Refuse it with a fixed sentence.
TOO_MANY_REQUIREMENTS = "This job description lists too many requirements to analyse."

#: A derived total above this is almost certainly a parsing accident (e.g. a list of years).
MAX_PLAUSIBLE_YEARS = 50.0

NO_YEARS_WARNING = (
    "We could not read your years of experience from the resume, "
    "so the experience factor is scored conservatively."
)

_MONTHS = {
    name: index
    for index, name in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1
    )
}
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_DATE_RANGE = re.compile(
    rf"(?:(?P<sm>{_MON})\s+)?(?P<sy>(?:19|20)\d{{2}})"
    rf"\s*(?:-|–|—|to)\s*"
    rf"(?:(?P<em>{_MON})\s+)?(?P<ey>(?:19|20)\d{{2}}|present|current|now|till date)",
    re.IGNORECASE,
)


def _month_index(name: str | None, year: int, *, end: bool) -> int:
    if name:
        month = _MONTHS[name[:3].lower()]
    else:
        month = 12 if end else 1  # a bare year counts as the whole year
    return year * 12 + (month - 1)


def years_from_date_ranges(
    text: str, today: date | None = None
) -> tuple[float, int, int] | None:
    """(years, char_start, char_end of the first range) or None."""
    today = today or date.today()
    now_index = today.year * 12 + today.month - 1
    spans: list[tuple[int, int]] = []
    first: tuple[int, int] | None = None
    for match in _DATE_RANGE.finditer(text):
        start = _month_index(match["sm"], int(match["sy"]), end=False)
        if match["ey"].isdigit():
            end = _month_index(match["em"], int(match["ey"]), end=True)
        else:
            end = now_index
        end = min(end, now_index)
        if end >= start:
            spans.append((start, end + 1))
            if first is None:
                first = (match.start(), match.end())
    if not spans or first is None:
        return None
    spans.sort()
    merged = [list(spans[0])]
    for start, end in spans[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    years = round(sum(end - start for start, end in merged) / 12, 1)
    if years <= 0 or years > MAX_PLAUSIBLE_YEARS:
        return None
    return years, first[0], first[1]

def _mime_for_suffix(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return PDF_MIME
    if suffix == ".docx":
        return DOCX_MIME
    if suffix == ".md":
        return MARKDOWN_MIME
    if suffix in {".txt", ".text"}:
        return TEXT_MIME
    raise PipelineError("The uploaded document type is not supported.")


def _resolve_upload(
    data_dir: Path, session_id: uuid.UUID, document_id: uuid.UUID
) -> tuple[Path, str]:
    folder = data_dir / "uploads" / str(session_id)
    matches = sorted(folder.glob(f"{document_id}.*")) if folder.exists() else []
    if not matches:
        raise PipelineError("The uploaded document could not be found.")
    return matches[0], _mime_for_suffix(matches[0])


def _pasted_jd(text: str) -> list[Document]:
    return [
        Document(
            page_content=text,
            metadata={
                "source": "pasted-jd",
                "mime": TEXT_MIME,
                "page": 1,
                "char_start": 0,
                "char_end": len(text),
            },
        )
    ]


def _triage_scan_skills(skills: list[Skill], full_text: str, warnings: list[str]) -> list[Skill]:
    """T-066's triage on the scan's evidence, with its conservative policy (T-081 R1).

    A scan reads a string, not a sentence: *"I have never used Terraform"* and *"Terraform is my
    employer"* both contain the name. T-066 marks those spans with `ambiguous_span` (and its three
    triggers plus the false friends) and drops a claim that is denied or cannot be judged. Without
    a judgement call on the live path, "unanswered" is the honest verdict: the skill is **not**
    counted as held, and the chain's own warning names it. Nothing changes for an ordinary sentence
    — no ambiguous span, no warning, no dropped row.
    """
    kept: list[Skill] = []
    for skill in skills:
        ambiguous = ambiguous_span(full_text, skill.evidence.char_start, skill.evidence.char_end)
        if ambiguous is not None:
            # A negation word is the document's own denial; the other two triggers mean a rule
            # cannot read the mention as a skill. Both are excluded and named with T-066's words.
            reason = "negated" if ambiguous.trigger == "negation" else "unanswered"
            warnings.append(
                judgement_warning("skills", skill.name, ambiguous.trigger, reason=reason)
            )
            continue
        kept.append(skill)
    return kept


def _build_profile(
    cv_scan: Any, cv_text: str, cv_pages: list[Page], warnings: list[str]
) -> CandidateProfile:
    """Stated years if the scan read them, else an estimate from date ranges, else None."""
    fallback: YearsOfExperience | None = None
    derived = years_from_date_ranges(cv_text)
    if derived is not None:
        value, start, end = derived
        page = next((p.number for p in cv_pages if p.start <= start < p.end), None)
        fallback = YearsOfExperience(
            value=value,
            evidence=Evidence(
                artifact=cv_pages[0].source if cv_pages else "document",
                span=f"chars {start}-{end}",
                char_start=start,
                char_end=end,
                page=page,
            ),
        )

    profile = profile_from_scan(cv_scan, fallback_years=fallback)

    if profile.years is None:
        warnings.append(NO_YEARS_WARNING)
    elif cv_scan.years is None:
        warnings.append(
            "Years of experience were estimated from the dates in your resume "
            f"(about {profile.years.value})."
        )
    return profile

def _scan_inputs(
    *,
    cv_text: str,
    cv_pages: list[Page],
    jd_text: str,
    jd_pages: list[Page],
    canonicaliser: Canonicaliser,
    catalogue_rows: list[dict[str, Any]],
) -> tuple[CandidateProfile, Requirements, int | None, list[str]]:
    """The live path's deterministic profile + requirements, built by the scan (T-081).

    This is the golden gate's verified fixture (`golden_gate.py::_fixture`) with the section budget
    applied: the same `scan_document` / `profile_from_scan` / `flag_signal` calls, the same spans,
    the same wording rules. The CV's level rides separately as a hint to `seniority_delta`, because
    the profile shape deliberately has no level field (T-064/T-079). The scan sees only the window
    the old chains read, and the cut is named in the warnings (T-063).

    A CV with no stated years no longer stops the job: years are estimated from date ranges when
    possible, and otherwise left empty with a warning so the experience factor is scored
    conservatively. Nothing is guessed as a number the document does not support.
    """
    settings = get_settings()
    warnings: list[str] = []
    cv_window = read_window(cv_text, settings.profile_max_chars)
    warnings.extend(cv_window.warnings(document="your resume"))
    jd_window = read_window(jd_text, settings.requirements_max_chars)
    warnings.extend(jd_window.warnings(document="the job description"))

    certificates = catalogue_cert_terms(catalogue_rows)
    cv_scan = scan_document(
        cv_window.text, canonicaliser, pages=cv_pages, certificates=certificates
    )
    jd_scan = scan_document(
        jd_window.text,
        canonicaliser,
        pages=jd_pages,
        certificates=certificates,
        suppress_issuer_skills=True,
    )

    profile = _build_profile(cv_scan, cv_window.text, cv_pages, warnings)

    # The scan cannot read a sentence. Reuse T-066's triage so a denied or unreadable claim is
    # excluded and named instead of inflating the score as a held skill (T-081 R1).
    profile_skills = _triage_scan_skills(profile.skills, cv_text, warnings)
    profile = profile.model_copy(
        update={"skills": profile_skills, "prompt_versions": {"profile": "scan"}}
    )

    sections = detect_sections(jd_window.text)
    requirement_skills: list[SkillRequirement] = []
    for item in jd_scan.skills:
        signal = flag_signal(jd_window.text, item.evidence, sections)
        requirement_skills.append(
            SkillRequirement(
                name=item.term,
                required=signal.required if signal is not None else True,
                evidence=item.evidence,
            )
        )
    certifications: list[CertificationRequirement] = []
    for item in jd_scan.certifications:
        signal = flag_signal(jd_window.text, item.evidence, sections)
        certifications.append(
            CertificationRequirement(
                name=item.name,
                required=signal.required if signal is not None else True,
                evidence=item.evidence,
            )
        )
    requirements = Requirements(
        skills=requirement_skills,
        min_years=(
            MinimumYears(value=jd_scan.years.value, evidence=jd_scan.years.evidence)
            if jd_scan.years is not None
            else None
        ),
        certifications=certifications,
        prompt_versions={"requirements": "scan"},
    )
    return profile, requirements, cv_scan.level, warnings


async def _progress(context: Any, *, step: str, percent: int) -> None:
    context.job.step = step
    context.job.progress_pct = percent
    await context.db.commit()


async def run_analysis_pipeline(
    context: Any,
    *,
    data_dir: str | Path | None = None,
    profile_model=None,
    requirements_model=None,
    narrative_model=None,
    critic_model=None,
) -> None:
    settings = get_settings()
    root = Path(data_dir or settings.data_dir)
    job: Job = context.job
    writer = ArtifactWriter(root / "artifacts")
    attempt = max(1, job.attempt)
    # The worker runs these **after** the report has been served (T-071). Tests inject their own;
    # production leaves them empty and the late pass uses the configured manager_fast/judge.
    context.late_models = {"narrative": narrative_model, "critic": critic_model}

    document_path, document_mime = _resolve_upload(root, job.session_id, job.document_id)

    await context.emit(
        step="parsed-text", status="started", message="Reading the document.", payload={}
    )
    await _progress(context, step="parsing", percent=15)

    try:
        parsed = parse_document(document_path, document_mime)
    except ParserError as error:
        raise PipelineError(str(error)) from None

    parsed_artifact = writer.write(
        job.id,
        kind="parsed-text",
        name="parsed-text",
        attempt=attempt,
        payload={
            "text": parsed.text,
            "quality": asdict(parsed.quality),
            "documents": [
                {"page_content": document.page_content, "metadata": document.metadata}
                for document in parsed.documents
            ],
        },
    )
    await context.emit(
        step="parsed-text",
        status="ok",
        message="Document parsed.",
        payload={"pages": parsed.quality.page_count, "chars": parsed.quality.char_count},
    )

    if job.jd_text:
        jd_documents = _pasted_jd(job.jd_text)
    elif job.jd_document_id is not None:
        jd_path, jd_mime = _resolve_upload(root, job.session_id, job.jd_document_id)
        try:
            jd_parsed = parse_document(jd_path, jd_mime)
        except ParserError as error:
            raise PipelineError(str(error)) from None
        jd_documents = jd_parsed.documents
    else:
        raise PipelineError("The job has no job description.")

    # The catalogue is the scan's vocabulary (T-064): it must be loaded before either document is
    # read. A deployment fault (an unseeded catalogue) must never become a report.
    catalogue_rows = [
        {
            "skill": row.skill,
            "display_name": row.display_name,
            "aliases": list(row.aliases or []),
            "importance": float(row.importance),
            "certs": list(row.certs or []),
            "courses": list(row.courses or []),
            "prereqs": list(row.prereqs or []),
        }
        for row in await context.db.scalars(select(SkillCatalog).order_by(SkillCatalog.skill))
    ]
    if not catalogue_rows:
        raise PipelineError("The skill catalogue is empty; the analysis cannot run.")
    canonicaliser = Canonicaliser(catalogue_rows)
    cv_pages, cv_text = pages_from_documents(parsed.documents)
    jd_pages, jd_text = pages_from_documents(jd_documents)

    # T-081: the live path no longer asks a model to extract. These event names are kept because
    # the loader's six stages (T-049/T-070) and the failure line depend on them — but the work is
    # the deterministic scan the golden gate already verifies.
    await context.emit(
        step="extract_profile",
        status="started",
        message="Reading the candidate's experience.",
        payload={},
    )
    await _progress(context, step="extract_profile", percent=35)
    try:
        profile, requirements, scan_level, scan_warnings = _scan_inputs(
            cv_text=cv_text,
            cv_pages=cv_pages,
            jd_text=jd_text,
            jd_pages=jd_pages,
            canonicaliser=canonicaliser,
            catalogue_rows=catalogue_rows,
        )
    except ValidationError as error:
        # Field paths and messages only: `include_input=False` keeps document text out of logs.
        logger.error(
            "scan_inputs_validation model=%s errors=%s",
            error.title,
            error.errors(include_input=False, include_url=False),
        )
        raise
    profile_artifact = writer.write(
        job.id,
        kind="extracted-profile",
        name="extracted-profile",
        attempt=attempt,
        payload=profile.model_dump(mode="json"),
    )
    await context.emit(
        step="extract_profile",
        status="ok",
        message="Experience read.",
        payload={"skills": len(profile.skills), "roles": len(profile.roles)},
    )

    await context.emit(
        step="extract_requirements",
        status="started",
        message="Reading the job requirements.",
        payload={},
    )
    await _progress(context, step="extract_requirements", percent=65)
    # Deterministic work needs its own cap: a JD with 500 requirements would ask for 500 scans
    # without ever spending a token (T-071).
    if len(requirements.skills) > settings.ai_max_work_items_per_job:
        raise PipelineError(TOO_MANY_REQUIREMENTS)
    requirements_artifact = writer.write(
        job.id,
        kind="extracted-requirements",
        name="extracted-requirements",
        attempt=attempt,
        payload=requirements.model_dump(mode="json"),
    )
    await context.emit(
        step="extract_requirements",
        status="ok",
        message="Requirements read.",
        payload={"skills": len(requirements.skills)},
    )

    # --- match (T-031) -----------------------------------------------------------------
    await context.emit(step="match", status="started", message="Matching the skills.", payload={})
    await _progress(context, step="match", percent=75)

    match_table = build_match_table(
        profile=profile,
        requirements=requirements,
        canonicaliser=canonicaliser,
    )
    match_artifact = writer.write(
        job.id,
        kind="match-table",
        name="match-table",
        attempt=attempt,
        payload=match_table.model_dump(mode="json"),
    )
    await context.emit(
        step="match",
        status="ok",
        message="Skills matched.",
        payload={
            "matched": len(match_table.matched),
            "missing": len(match_table.missing),
            "unmapped": sum(1 for row in match_table.unmapped if row.side == "requirement"),
        },
    )

    # The scan's own quality, as counts (T-070). One row from the **complete** table, written in a
    # single insert — no term, span or sentence. A failure before the table exists leaves no row; a
    # failure after it leaves the scan's complete counts, exactly as the ledger keeps the calls of
    # an attempt, and the purge deletes both with the session.
    await record_scan_diagnostics(context.db, job_id=job.id, table=match_table)

    # --- score (T-032) -----------------------------------------------------------------
    await context.emit(step="score", status="started", message="Scoring the match.", payload={})
    await _progress(context, step="score", percent=85)

    cv_text = pages_from_documents(parsed.documents)[1]
    jd_text = pages_from_documents(jd_documents)[1]

    # The certification report is built **before** the score so the two say the same thing: a
    # credential the catalogue cannot name is never "held" for the score either (T-077). Only the
    # input to the scorer changes; the formula, weights and bands do not (`AD-006`).
    certifications = certification_report(
        requirements=requirements,
        profile=profile,
        catalogue=catalogue_certs(catalogue_rows),
        jd_text=jd_text,
        cv_text=cv_text,
    )
    try:
        scored = score_match_table(
            match_table,
            years_required=requirements.min_years.value if requirements.min_years else None,
            years_evidence=profile.years.value if profile.years is not None else None,
            # T-079/T-081: the scan reads a level word without inventing a role, so pass the hint
            # instead of letting an empty `roles` list degrade to the worst case.
            seniority_delta=seniority_delta(jd_text, profile, level=scan_level),
            required_certifications=[
                cert.name for cert in requirements.certifications if cert.required
            ],
            held_certifications=[
                entry["name"] for entry in certifications.entries if entry["held"]
            ],
        )
    except ScoringError as error:
        # A JD whose requirements all failed to resolve is not a 100 % match.
        raise PipelineError(str(error)) from None

    worker_model = getattr(model_for("worker"), "model_name", "")
    manager_model = getattr(model_for("manager"), "model_name", "")
    # T-071: the report ships the deterministic read. The model's prose is a late polish that runs
    # after the job is done, so no narrative call is on the user's clock.
    narrative = fallback_narrative(
        band=scored.band,
        gaps=[row.display_name for row in match_table.missing if row.required],
        certifications=certifications.entries,
    )
    plan = build_learning_plan(table=match_table, catalogue_rows=catalogue_rows)
    payload = build_report(
        job_id=job.id,
        table=match_table,
        score=scored,
        certification=certifications,
        narrative=narrative,
        catalogue_rows=catalogue_rows,
        cv_text=cv_text,
        jd_text=jd_text,
        models={"manager": str(manager_model), "worker": str(worker_model)},
        plan=plan,
        # The claims the chains could not evidence (T-047/T-050) reach the user here, not only an
        # artefact: a silent drop is the same sin as a silent gap.
        # The scan's section-budget notes travel with the report: a cut is never silent (T-063).
        warnings=[*scan_warnings, *profile.warnings, *requirements.warnings],
    )

    # The self-check gate: six checks, one repair, then the doubt made visible (T-035). The critic
    # is **not** here any more: it is advisory and can only add a badge, so it runs late (T-071).
    gate = await run_gate(
        payload,
        context=GateContext(catalogue_rows=catalogue_rows, table=match_table),
        repair=partial(repair_catalogue, catalogue_rows=catalogue_rows),
        critic=None,
    )
    payload = dict(gate.report)
    payload["low_confidence"] = gate.low_confidence
    payload["failed_checks"] = gate.failed_checks

    await write_analysis(context.db, job_id=job.id, payload=payload)
    await context.emit(
        step="score",
        status="ok",
        message="Score computed.",
        payload={"score": scored.score, "band": scored.band},
    )

    claims = [
        Claim(
            text=skill.name,
            evidence=[EvidenceRef(artifact="extracted-profile.json", span=f"skills[{index}]")],
        )
        for index, skill in enumerate(profile.skills[:20])
    ]
    artifacts = [
        ReportArtifact(kind=item.kind, path=item.path, sha256=item.sha256)
        for item in (
            parsed_artifact,
            profile_artifact,
            requirements_artifact,
            match_artifact,
        )
    ]
    report = TaskReport(
        status="done",
        summary="Profile, requirements, match and score produced.",
        findings=[
            f"pages: {parsed.quality.page_count}",
            f"profile skills: {len(profile.skills)}",
            f"required skills: {sum(1 for skill in requirements.skills if skill.required)}",
            f"score: {scored.score} ({scored.band})",
            f"gaps: {len(match_table.missing)}",
        ],
        claims=claims,
        artifacts=artifacts,
        self_check=[SelfCheck(criterion="artifacts are hashed", passed=True)],
    )

    task = Task(
        id=uuid.uuid4(),
        job_id=job.id,
        seq=attempt,
        title="Analyse the document",
        status="in-progress",
        role="worker",
        objective="Analyse the uploaded document and the job description.",
        brief=Brief(
            id="t01",
            title="Analyse the document",
            objective="Analyse the uploaded document and the job description.",
            inputs=[],
            output=BriefOutput(path="extracted-profile.json", schema_path="profile"),
            acceptance=[
                "The parsed text, profile and requirements artefacts exist and hash-verify.",
                "The match table exists and the report row is written.",
                "Every claim has evidence.",
            ],
            allowed_tools=[],
            budget=BriefBudget(),
        ).model_dump(by_alias=True),
        acceptance=[
            "The parsed text, profile and requirements artefacts exist and hash-verify.",
            "The match table exists and the report row is written.",
            "Every claim has evidence.",
        ],
        allowed_tools=[],
        max_tool_calls=0,
        max_model_calls=0,
        attempt=attempt,
    )
    context.db.add(task)
    context.db.add(
        TaskReportRow(
            id=uuid.uuid4(),
            task_id=task.id,
            status=report.status,
            summary=report.summary,
            findings=report.findings,
            claims=[claim.model_dump() for claim in report.claims],
            artifacts=[artifact.model_dump() for artifact in report.artifacts],
            self_check=[check.model_dump() for check in report.self_check],
        )
    )

    job.model_worker = str(worker_model)
    job.model_manager = str(manager_model)
    job.prompt_versions = {
        **(job.prompt_versions or {}),
        **profile.prompt_versions,
        **requirements.prompt_versions,
    }
    job.step = "report"
    job.progress_pct = 95
    await context.db.commit()
    await context.db.refresh(task)

    verification = await verify_task(context.db, task=task, report=report)
    await apply_decision(context.db, task=task, verification=verification)

    await context.emit(
        step="report",
        status="ok",
        message="Report ready.",
        payload={
            "score": scored.score,
            "band": scored.band,
            "low_confidence": gate.low_confidence,
            "failed_checks": gate.failed_checks,
            "artifacts": len(artifacts),
        },
    )


async def _drop_late_rows(db: AsyncSession, job_id: uuid.UUID) -> None:
    """The session was purged while a late call was in flight: take the late ledger rows with it.

    The purge deletes `llm_calls` in its own transaction; a row inserted after that delete would
    otherwise outlive the document it describes (`AGENTS.md` §2.7). This is the same cleanup,
    scoped to the two steps this late pass owns.
    """
    await db.execute(
        delete(LLMCall).where(LLMCall.job_id == job_id, LLMCall.step.in_(("narrative", "critic")))
    )
    await db.commit()


async def run_late_checks(
    job_id: uuid.UUID,
    *,
    narrative_model: Any = None,
    critic_model: Any = None,
) -> None:
    """The post-response pass (T-071): polish the prose, then record the advisory verdict.

    The worker calls this after the job is `done` and the report has been served, so neither call
    is on the user's clock. It may change `fit_summary`, `tips`, `low_confidence` and
    `failed_checks` — never the score, the band or a factor (`AD-006`). Both calls are optional: a
    missing manager key leaves the fallback prose, and an unconfigured judge leaves the gate's
    verdict as it was.
    """
    settings = get_settings()
    async with async_session_factory() as db:
        job = await db.scalar(select(Job).where(Job.id == job_id))
        if job is None or job.status != "done":
            return
        analysis = await db.scalar(select(Analysis).where(Analysis.job_id == job_id))
        if analysis is None:
            return
        payload = dict(analysis.payload or {})

        if narrative_model is not None or settings.ai_manager_api_key:
            narrative = await polish_narrative(
                db,
                job_id=job_id,
                score=float(payload["score"]),
                band=str(payload["band"]),
                factors=dict(payload["factors"]),
                gaps=[
                    str(entry.get("requirement") or entry.get("skill") or "")
                    for entry in payload.get("missing", [])
                    if entry.get("required")
                ],
                unmapped=[
                    str(entry.get("text") or "")
                    for entry in payload.get("unmapped", [])
                    if entry.get("side") == "requirement"
                ],
                certifications=list(payload.get("certs_required", [])),
                model=narrative_model,
                role="manager_fast",
            )
            if narrative is not None:
                # The report may have been purged while the model answered: never resurrect it.
                current = await db.scalar(select(Analysis).where(Analysis.job_id == job_id))
                if current is None:
                    await _drop_late_rows(db, job_id)
                    return
                if narrative.fit_summary != payload.get("fit_summary") or list(
                    narrative.tips
                ) != list(payload.get("tips") or []):
                    payload["fit_summary"] = narrative.fit_summary
                    payload["tips"] = list(narrative.tips)
                    current.fit_summary = narrative.fit_summary
                    current.tips = list(narrative.tips)
                    current.payload = payload
                    await db.commit()

        # The gate only consults the critic on a clean check list; keep that rule late too.
        if not payload.get("failed_checks") and (
            critic_model is not None or settings.judge_is_configured
        ):
            verdict = await critique(db, job_id=job_id, report=payload, model=critic_model)
            failed = apply_critic(payload, verdict)
            if failed != list(payload.get("failed_checks") or []):
                current = await db.scalar(select(Analysis).where(Analysis.job_id == job_id))
                if current is None:
                    await _drop_late_rows(db, job_id)
                    return
                payload["failed_checks"] = failed
                payload["low_confidence"] = bool(failed)
                current.failed_checks = failed
                current.low_confidence = bool(failed)
                current.payload = payload
                await db.commit()