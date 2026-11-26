"""The browser-facing jobs API: a relay to the ai service (AD-006d)."""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import suppress
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response, StreamingResponse
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import current_session
from app.core.errors import AppError
from app.db.models import Document
from app.db.models import Session as SessionRow
from app.db.session import get_session
from app.schemas.job import JobAccepted, JobCreateRequest, JobState, JobSummary
from app.services.job_dispatch import (
    AiConflict,
    AiNotFound,
    AiUnavailable,
    JobDispatch,
    get_dispatch,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])

_KEEPALIVE = "event: keepalive\ndata: {}\n\n"


def get_redis_factory() -> Callable[[], Redis]:
    """Overridable in tests; the SSE relay uses Redis pub/sub when available."""
    url = get_settings().redis_url
    return lambda: Redis.from_url(url, decode_responses=True)


def _frame(event: dict[str, Any]) -> str:
    status = str(event.get("status", ""))
    step = str(event.get("step", ""))
    name = "error" if status == "failed" else "done" if step == "done" else "progress"
    return f"id: {event.get('seq')}\nevent: {name}\ndata: {json.dumps(event)}\n\n"


def _terminal(event: dict[str, Any]) -> bool:
    return event.get("status") == "failed" or event.get("step") == "done"


async def _check_document(db: AsyncSession, session_id: UUID, document_id: UUID) -> None:
    found = await db.scalar(
        select(Document.id).where(Document.id == document_id, Document.session_id == session_id)
    )
    if found is None:
        raise AppError("not_found", "Document not found.", 404)


async def _ensure_job(dispatch: JobDispatch, session: SessionRow, job_id: UUID) -> dict[str, Any]:
    """The session's own summary for this job (404 when it is not in the session)."""
    jobs = await dispatch.session_jobs(session.id)
    for job in jobs:
        if str(job.get("id")) == str(job_id):
            return job
    raise AppError("not_found", "Job not found.", 404)


async def _stream(
    job_id: UUID,
    after: int,
    *,
    dispatch: JobDispatch,
    redis_factory: Callable[[], Redis],
    keepalive: float = 15.0,
    poll: float = 2.0,
) -> AsyncIterator[str]:
    last = after

    try:
        initial = await dispatch.events(job_id, after=last)
    except Exception:
        initial = []
    for event in initial:
        last = int(event.get("seq", last))
        yield _frame(event)
        if _terminal(event):
            return

    pubsub = None
    redis = None
    try:
        redis = redis_factory()
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"gapfinder:jobs:{job_id}")
    except Exception:
        pubsub = None

    if pubsub is not None:
        try:
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=keepalive
                )
                if message is None:
                    yield _KEEPALIVE
                    continue
                try:
                    event = json.loads(message["data"])
                except (TypeError, ValueError):
                    continue
                seq = int(event.get("seq", 0))
                if seq <= last:
                    continue
                last = seq
                yield _frame(event)
                if _terminal(event):
                    return
        finally:
            with suppress(Exception):
                await pubsub.aclose()
            if redis is not None:
                with suppress(Exception):
                    await redis.aclose()
        return

    # Pub/sub is unavailable: poll the durable events, in order.
    while True:
        try:
            events = await dispatch.events(job_id, after=last)
        except Exception:
            events = []
        for event in events:
            last = int(event.get("seq", last))
            yield _frame(event)
            if _terminal(event):
                return
        yield _KEEPALIVE
        await asyncio.sleep(poll)


@router.post("", status_code=202, response_model=JobAccepted)
async def create_job(
    request: JobCreateRequest,
    session: SessionRow = Depends(current_session),
    db: AsyncSession = Depends(get_session),
    dispatch: JobDispatch = Depends(get_dispatch),
) -> JobAccepted:
    if (request.jd_text is None) == (request.jd_document_id is None):
        raise AppError(
            "validation_error",
            "Exactly one of jd_text or jd_document_id is required.",
            422,
        )
    if request.jd_text is not None and len(request.jd_text) > 20_000:
        raise AppError("payload_too_large", "The job description is too long.", 413)

    await _check_document(db, session.id, request.document_id)
    if request.jd_document_id is not None:
        await _check_document(db, session.id, request.jd_document_id)

    payload: dict[str, Any] = {
        "session_id": str(session.id),
        "document_id": str(request.document_id),
    }
    if request.jd_text is not None:
        payload["jd_text"] = request.jd_text
    if request.jd_document_id is not None:
        payload["jd_document_id"] = str(request.jd_document_id)

    try:
        created = await dispatch.create(payload)
    except AiUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error

    return JobAccepted(id=UUID(str(created["id"])), status="queued")


@router.get("", response_model=list[JobSummary])
async def list_jobs(
    session: SessionRow = Depends(current_session),
    dispatch: JobDispatch = Depends(get_dispatch),
) -> list[JobSummary]:
    try:
        jobs = await dispatch.session_jobs(session.id)
    except AiUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error
    return [
        JobSummary(
            id=UUID(str(job["id"])),
            status=job["status"],
            step=job["step"],
            progress_pct=job["progress_pct"],
            score=job.get("score"),
            band=job.get("band"),
            error=job.get("error"),
            created_at=job["created_at"],
        )
        for job in jobs
    ]


@router.get("/{job_id}", response_model=JobState)
async def job_status(
    job_id: UUID,
    session: SessionRow = Depends(current_session),
    dispatch: JobDispatch = Depends(get_dispatch),
) -> JobState:
    summary = await _ensure_job(dispatch, session, job_id)
    try:
        state = await dispatch.status(job_id)
    except AiNotFound as error:
        raise AppError("not_found", str(error), 404) from error
    except AiUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error
    # The ai's status payload knows the job, not the resume it was created from — the session's
    # list does, and "New JD" needs it (T-046).
    payload = dict(state)
    if payload.get("document_id") is None:
        payload["document_id"] = summary.get("document_id")
    return JobState(**payload)


@router.get("/{job_id}/result")
async def job_result(
    job_id: UUID,
    session: SessionRow = Depends(current_session),
    dispatch: JobDispatch = Depends(get_dispatch),
) -> dict[str, Any]:
    await _ensure_job(dispatch, session, job_id)
    try:
        return await dispatch.result(job_id)
    except AiConflict as error:
        raise AppError("conflict", "The job is not finished.", 409) from error
    except AiNotFound as error:
        raise AppError("not_found", str(error), 404) from error
    except AiUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error


@router.get("/{job_id}/events")
async def job_events(
    job_id: UUID,
    request: Request,
    session: SessionRow = Depends(current_session),
    dispatch: JobDispatch = Depends(get_dispatch),
    redis_factory: Callable[[], Redis] = Depends(get_redis_factory),
) -> StreamingResponse:
    await _ensure_job(dispatch, session, job_id)

    header = request.headers.get("last-event-id")
    query_after = request.query_params.get("after")
    after = 0
    for value in (query_after, header):
        if value:
            with suppress(ValueError):
                after = max(after, int(value))

    return StreamingResponse(
        _stream(job_id, after, dispatch=dispatch, redis_factory=redis_factory),
        media_type="text/event-stream",
        headers={"cache-control": "no-cache", "x-accel-buffering": "no"},
    )


@router.post("/{job_id}/cancel", status_code=202)
async def cancel_job(
    job_id: UUID,
    session: SessionRow = Depends(current_session),
    dispatch: JobDispatch = Depends(get_dispatch),
) -> dict[str, Any]:
    await _ensure_job(dispatch, session, job_id)
    try:
        return await dispatch.cancel(job_id)
    except AiConflict as error:
        raise AppError("conflict", "The job is already finished.", 409) from error
    except AiNotFound as error:
        raise AppError("conflict", "The job cannot be cancelled.", 409) from error
    except AiUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error


def _to_markdown(report: dict[str, Any]) -> str:
    """The whole report, rendered — the file says what the page says, including the doubt."""
    lines: list[str] = ["# gap-finder report", ""]

    score = report.get("score")
    band = report.get("band")
    lines.append(f"**Score:** {score if score is not None else '-'} / 100 — {band or '-'}")
    if report.get("created_at"):
        lines.append(f"**Created:** {report['created_at']}")
    models = report.get("models") or {}
    if models:
        lines.append("**Models:** " + ", ".join(f"{role}: {name}" for role, name in models.items()))

    # T-080: the same sentence the page shows, carried in the payload so the file cannot drift.
    note = report.get("seniority_note")
    if note:
        lines.extend(["", f"> {note}"])

    if report.get("low_confidence"):
        checks = ", ".join(report.get("failed_checks") or []) or "unnamed"
        lines.extend(
            [
                "",
                f"> **Low confidence** — the self-check failed: {checks}. The numbers are still "
                "the computed ones.",
            ]
        )

    factors = report.get("factors") or {}
    if factors:
        lines.extend(["", "## Factors", ""])
        # `seniority_unread` is the machine flag behind the sentence above — never print it raw.
        # When the level was not read, the +1 is a conservative default, not a reading of the
        # candidate: the file says "not read", exactly like the page's factor row (T-080).
        for key, value in factors.items():
            if key == "seniority_unread":
                continue
            if key == "seniority_delta" and note:
                value = "not read"
            lines.append(f"- {key.replace('_', ' ')}: {value}")

    matched = report.get("matched") or []
    lines.extend(["", f"## Matched ({len(matched)})", ""])
    for entry in matched:
        lines.extend(
            [
                f"- **{entry.get('skill', '')}**",
                f"  - the job says: \u201c{entry.get('jd_evidence', '')}\u201d",
                f"  - your document says: \u201c{entry.get('doc_evidence') or '-'}\u201d",
            ]
        )

    # T-073: "matched" is not "proven". A judged match carries the verdict and the document's own
    # span, so the file reads like the page. A negated claim is a denial, not a match: it is named
    # with its trigger in "Claims we could not support" below, and is not repeated here.
    judgements = report.get("judgements") or []
    supported = [entry for entry in judgements if entry.get("strength") != "negated"]
    if supported:
        lines.extend(["", "## How strongly matches are supported", ""])
        for entry in supported:
            verb = "Evidenced" if entry.get("strength") == "evidenced" else "Mentioned"
            lines.append(
                f"- **{entry.get('skill', '')}** — {verb}: your document says "
                f"\u201c{entry.get('doc_evidence', '')}\u201d ({entry.get('trigger', '')})"
            )

    missing = report.get("missing") or []
    lines.extend(["", f"## Gaps ({len(missing)})", ""])
    for entry in missing:
        requirement = "required" if entry.get("required") else "nice to have"
        lines.append(
            f"- **{entry.get('skill', '')}** ({requirement}, importance "
            f"{entry.get('importance', '-')})"
        )
        lines.append(f"  - the job says: \u201c{entry.get('jd_evidence', '')}\u201d")
        courses = entry.get("courses") or []
        if courses:
            lines.append("  - courses:")
            for course in courses:
                price = "free" if course.get("free") else f"${course.get('price_usd', 0)}"
                lines.append(
                    f"    - {course.get('name')} — {course.get('provider')}, "
                    f"{course.get('hours')} h, {price} — {course.get('url')}"
                )
        else:
            lines.append("  - courses: none in the catalogue yet")
        certs = entry.get("certs") or []
        if certs:
            lines.append(
                "  - certifications: " + ", ".join(str(cert.get("name")) for cert in certs)
            )

    excess = report.get("excess") or []
    if excess:
        lines.extend(
            [
                "",
                f"## Excess ({len(excess)})",
                "",
                *[f"- {entry.get('skill', '')}" for entry in excess],
            ]
        )

    unmapped = report.get("unmapped") or []
    if unmapped:
        # T-048: the items our catalogue could not name — never a gap, never an "extra".
        lines.extend(["", f"## Outside the catalogue ({len(unmapped)})", ""])
        for entry in unmapped:
            side = "your document" if entry.get("side") == "profile" else "the job description"
            lines.append(
                f"- **{entry.get('text', '')}** ({side}) \u2014 "
                f"\u201c{entry.get('evidence', '')}\u201d"
            )

    warnings = report.get("warnings") or []
    if warnings:
        lines.extend(["", "## Claims we could not support", ""])
        lines.extend(f"- {warning}" for warning in warnings)

    certifications = report.get("certs_required") or []
    if certifications:
        lines.extend(["", "## Certifications", ""])
        for cert in certifications:
            requirement = "required" if cert.get("required") else "preferred"
            held = "held" if cert.get("held") else "missing"
            lines.append(
                f"- **{cert.get('name')}** — {requirement}, {held}; issuer: "
                f"{cert.get('issuer') or 'unknown'}"
            )
            lines.append(f"  - the job says: \u201c{cert.get('evidence', '')}\u201d")
            if cert.get("held"):
                lines.append(f"  - your CV says: \u201c{cert.get('held_evidence') or '-'}\u201d")

    plan = report.get("learning_plan") or []
    lines.extend(["", "## Learning plan", ""])
    if plan:
        for step in plan:
            prereqs = ", ".join(step.get("prereqs") or []) or "none"
            cost = "free" if step.get("free") else "paid"
            lines.append(
                f"{step.get('step')}. **{step.get('skill')}** — {step.get('est_hours')} h, "
                f"{cost}; prerequisites: {prereqs}"
            )
    else:
        lines.append("No gaps — nothing to plan.")

    tips = report.get("tips") or []
    lines.extend(["", "## Resume tips", ""])
    lines.extend([f"- {tip}" for tip in tips] or ["- none"])

    lines.extend(["", "## Fit summary", "", str(report.get("fit_summary") or "")])
    return "\n".join(lines) + "\n"


@router.get("/{job_id}/download")
async def download_job(
    job_id: UUID,
    format: Literal["md", "json"] = Query("md"),
    session: SessionRow = Depends(current_session),
    dispatch: JobDispatch = Depends(get_dispatch),
) -> Response:
    await _ensure_job(dispatch, session, job_id)
    try:
        report = await dispatch.result(job_id)
    except AiConflict as error:
        raise AppError("conflict", "The job is not finished.", 409) from error
    except AiNotFound as error:
        raise AppError("not_found", str(error), 404) from error
    except AiUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error

    if format == "json":
        body = json.dumps(report)
        media = "application/json"
    else:
        body = _to_markdown(report)
        media = "text/markdown; charset=utf-8"

    return Response(
        content=body,
        media_type=media,
        headers={"content-disposition": f'attachment; filename="report.{format}"'},
    )
