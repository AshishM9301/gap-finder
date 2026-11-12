"""The real job pipeline: upload → parse → profile → requirements → artefacts → report.

Called by the worker handler. The rows hold pointers; `data/artifacts/{job_id}/` holds the content.
The chains record their own `llm_calls` rows — this module never records a model call twice.
"""

import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any

from langchain_core.documents import Document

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
from app.chains.profile import extract_profile
from app.chains.requirements import extract_requirements
from app.core.config import get_settings
from app.db.models import Task
from app.db.models import TaskReport as TaskReportRow
from app.llm.registry import model_for
from app.parsers import (
    DOCX_MIME,
    PDF_MIME,
    ParserError,
    parse_document,
)
from app.queue.models import Job
from app.services.artifacts import ArtifactWriter

TEXT_MIME = "text/plain"
MARKDOWN_MIME = "text/markdown"


class PipelineError(RuntimeError):
    """A user-safe failure. The message never contains the document or the JD text."""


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
) -> None:
    settings = get_settings()
    root = Path(data_dir or settings.data_dir)
    job: Job = context.job
    writer = ArtifactWriter(root / "artifacts")
    attempt = max(1, job.attempt)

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

    await context.emit(
        step="extract_profile",
        status="started",
        message="Extracting the candidate profile.",
        payload={},
    )
    await _progress(context, step="extract_profile", percent=35)
    profile = await extract_profile(
        context.db,
        job_id=job.id,
        documents=parsed.documents,
        model=profile_model,
    )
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
        message="Profile extracted.",
        payload={"skills": len(profile.skills), "roles": len(profile.roles)},
    )

    await context.emit(
        step="extract_requirements",
        status="started",
        message="Extracting the job requirements.",
        payload={},
    )
    await _progress(context, step="extract_requirements", percent=65)
    requirements = await extract_requirements(
        context.db,
        job_id=job.id,
        documents=jd_documents,
        model=requirements_model,
    )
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
        message="Requirements extracted.",
        payload={"skills": len(requirements.skills)},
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
        for item in (parsed_artifact, profile_artifact, requirements_artifact)
    ]
    report = TaskReport(
        status="done",
        summary="Profile and requirements extracted.",
        findings=[
            f"pages: {parsed.quality.page_count}",
            f"profile skills: {len(profile.skills)}",
            f"required skills: {sum(1 for skill in requirements.skills if skill.required)}",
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
                "Every claim has evidence.",
            ],
            allowed_tools=[],
            budget=BriefBudget(),
        ).model_dump(by_alias=True),
        acceptance=[
            "The parsed text, profile and requirements artefacts exist and hash-verify.",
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

    worker_model = getattr(model_for("worker"), "model_name", "")
    manager_model = getattr(model_for("manager"), "model_name", "")
    job.model_worker = str(worker_model)
    job.model_manager = str(manager_model)
    job.prompt_versions = {
        **(job.prompt_versions or {}),
        **profile.prompt_versions,
        **requirements.prompt_versions,
    }
    job.step = "report"
    job.progress_pct = 90
    await context.db.commit()
    await context.db.refresh(task)

    verification = await verify_task(context.db, task=task, report=report)
    await apply_decision(context.db, task=task, verification=verification)

    await context.emit(
        step="report",
        status="ok",
        message="Report ready.",
        payload={"artifacts": len(artifacts)},
    )
