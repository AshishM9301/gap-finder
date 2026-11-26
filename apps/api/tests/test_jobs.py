import logging
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.api.v1.jobs import get_redis_factory
from app.main import app
from app.services.job_dispatch import (
    AiConflict,
    AiNotFound,
    HttpJobDispatch,
    JobDispatch,
    get_dispatch,
)
from app.storage import get_storage
from app.storage.local import LocalStorage

JD_MARKER = "JD-CONTENT-MARKER"


class FakeDispatch(JobDispatch):
    def __init__(self) -> None:
        self.created: dict[str, Any] | None = None
        self.jobs: dict[str, dict[str, Any]] = {}
        self.event_log: dict[str, list[dict[str, Any]]] = {}
        self.event_batches: dict[str, list[list[dict[str, Any]]]] = {}
        self.results: dict[str, dict[str, Any]] = {}
        self.sessions: dict[str, uuid.UUID] = {}
        self.document_ids: dict[str, uuid.UUID] = {}
        self.event_calls: list[tuple[str, int]] = []

    def add_job(
        self,
        *,
        session_id: uuid.UUID,
        status: str = "running",
        events: list[dict[str, Any]] | None = None,
        result: dict[str, Any] | None = None,
        score: float | None = None,
        band: str | None = None,
        document_id: uuid.UUID | None = None,
        error: str | None = None,
    ) -> uuid.UUID:
        job_id = uuid.uuid4()
        self.jobs[str(job_id)] = {
            "id": str(job_id),
            "status": status,
            "step": "extract_profile",
            "progress_pct": 50,
            "error": error,
            "score": score,
            "band": band,
            "created_at": datetime.now(UTC),
            "finished_at": None,
        }
        self.sessions[str(job_id)] = session_id
        # The resume id lives on the session's summary only — the ai's job-status payload has no
        # document_id, exactly like the real contract (the api injects it; T-046).
        self.document_ids[str(job_id)] = document_id or uuid.uuid4()
        if events is not None:
            self.event_log[str(job_id)] = events
        if result is not None:
            self.results[str(job_id)] = result
        return job_id

    async def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.created = payload
        job_id = uuid.uuid4()
        self.jobs[str(job_id)] = {
            "id": str(job_id),
            "status": "queued",
            "step": "queued",
            "progress_pct": 0,
            "error": None,
            "created_at": datetime.now(UTC),
            "finished_at": None,
        }
        self.sessions[str(job_id)] = uuid.UUID(payload["session_id"])
        self.document_ids[str(job_id)] = uuid.UUID(payload["document_id"])
        return {"id": str(job_id), "status": "queued"}

    async def status(self, job_id: uuid.UUID) -> dict[str, Any]:
        return self.jobs[str(job_id)]

    async def result(self, job_id: uuid.UUID) -> dict[str, Any]:
        job = self.jobs.get(str(job_id))
        if job is None:
            raise AiNotFound
        if job["status"] != "done":
            raise AiConflict
        return self.results.get(str(job_id), {})

    async def events(self, job_id: uuid.UUID, *, after: int) -> list[dict[str, Any]]:
        self.event_calls.append((str(job_id), after))
        batches = self.event_batches.get(str(job_id))
        if batches:
            return batches.pop(0)
        return [event for event in self.event_log.get(str(job_id), []) if event["seq"] > after]

    async def cancel(self, job_id: uuid.UUID) -> dict[str, Any]:
        job = self.jobs.get(str(job_id))
        if job is None:
            raise AiNotFound
        if job["status"] in {"done", "failed", "cancelled"}:
            raise AiConflict
        job["status"] = "cancelled"
        return {"id": str(job_id), "status": "cancelled"}

    async def session_jobs(self, session_id: uuid.UUID) -> list[dict[str, Any]]:
        return [
            {
                "id": job["id"],
                "document_id": str(self.document_ids[job_id]),
                "status": job["status"],
                "step": job["step"],
                "progress_pct": job["progress_pct"],
                "score": job.get("score"),
                "band": job.get("band"),
                "error": job.get("error"),
                "created_at": job["created_at"],
            }
            for job_id, job in self.jobs.items()
            if self.sessions.get(job_id) == session_id
        ]


@pytest.fixture
def dispatch() -> FakeDispatch:
    return FakeDispatch()


@pytest.fixture
async def client(dispatch: FakeDispatch, tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    def _no_redis():
        raise RuntimeError("redis pub/sub is unavailable")

    app.dependency_overrides[get_dispatch] = lambda: dispatch
    app.dependency_overrides[get_redis_factory] = lambda: _no_redis
    app.dependency_overrides[get_storage] = lambda: LocalStorage(tmp_path)
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_dispatch, None)
        app.dependency_overrides.pop(get_redis_factory, None)
        app.dependency_overrides.pop(get_storage, None)


async def _session_with_document(client: httpx.AsyncClient) -> tuple[uuid.UUID, uuid.UUID]:
    session = (await client.post("/api/v1/session")).json()
    uploaded = await client.post(
        "/api/v1/documents",
        files={"file": ("cv.txt", b"Python and PostgreSQL", "text/plain")},
        data={"kind": "resume"},
    )
    return uuid.UUID(session["id"]), uuid.UUID(uploaded.json()["id"])


async def test_create_job_queues_it(client: httpx.AsyncClient, dispatch: FakeDispatch) -> None:
    session_id, document_id = await _session_with_document(client)

    response = await client.post(
        "/api/v1/jobs",
        json={"document_id": str(document_id), "jd_text": f"We need Python. {JD_MARKER}"},
    )

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert dispatch.created is not None
    assert dispatch.created["session_id"] == str(session_id)
    assert dispatch.created["document_id"] == str(document_id)
    assert dispatch.created["jd_text"] == f"We need Python. {JD_MARKER}"


async def test_exactly_one_jd_source(client: httpx.AsyncClient) -> None:
    _, document_id = await _session_with_document(client)

    neither = await client.post("/api/v1/jobs", json={"document_id": str(document_id)})
    both = await client.post(
        "/api/v1/jobs",
        json={
            "document_id": str(document_id),
            "jd_text": "x",
            "jd_document_id": str(uuid.uuid4()),
        },
    )

    assert neither.status_code == 422
    assert both.status_code == 422
    assert neither.json()["error"]["code"] == "validation_error"


async def test_a_too_long_jd_is_413(client: httpx.AsyncClient) -> None:
    _, document_id = await _session_with_document(client)

    response = await client.post(
        "/api/v1/jobs",
        json={"document_id": str(document_id), "jd_text": "x" * 20_001},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


async def test_a_document_from_another_session_is_404(
    client: httpx.AsyncClient,
) -> None:
    await _session_with_document(client)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as other:
        await other.post("/api/v1/session")
        other_document = await other.post(
            "/api/v1/documents",
            files={"file": ("other.txt", b"other", "text/plain")},
        )

    response = await client.post(
        "/api/v1/jobs",
        json={
            "document_id": other_document.json()["id"],
            "jd_text": "We need Python.",
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_an_unknown_document_is_404(client: httpx.AsyncClient) -> None:
    await _session_with_document(client)

    response = await client.post(
        "/api/v1/jobs",
        json={"document_id": str(uuid.uuid4()), "jd_text": "We need Python."},
    )

    assert response.status_code == 404


async def test_job_status_is_scoped_to_the_session(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(session_id=session_id, status="running")

    response = await client.get(f"/api/v1/jobs/{job_id}")

    assert response.status_code == 200
    body = response.json()
    assert set(body) >= {
        "id",
        "status",
        "step",
        "progress_pct",
        "created_at",
        "finished_at",
    }
    assert body["status"] == "running"

    foreign = dispatch.add_job(session_id=uuid.uuid4(), status="running")
    hidden = await client.get(f"/api/v1/jobs/{foreign}")
    assert hidden.status_code == 404


async def test_result_is_409_until_done(client: httpx.AsyncClient, dispatch: FakeDispatch) -> None:
    session_id, _ = await _session_with_document(client)
    running = dispatch.add_job(session_id=session_id, status="running")
    done = dispatch.add_job(
        session_id=session_id,
        status="done",
        result={"score": 87, "band": "strong", "missing": ["Kafka"]},
    )

    assert (await client.get(f"/api/v1/jobs/{running}/result")).status_code == 409
    response = await client.get(f"/api/v1/jobs/{done}/result")
    assert response.status_code == 200
    assert response.json()["score"] == 87


async def test_the_sse_stream_resumes_and_closes(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(
        session_id=session_id,
        status="done",
        events=[
            {"seq": 1, "step": "extract_profile", "status": "ok", "message": "Profile extracted."},
            {"seq": 2, "step": "done", "status": "ok", "message": "Analysis complete."},
        ],
    )

    async with client.stream(
        "GET", f"/api/v1/jobs/{job_id}/events", headers={"Last-Event-ID": "1"}
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        body = "".join([chunk async for chunk in response.aiter_text()])

    assert "id: 2" in body
    assert "event: done" in body
    assert "id: 1\n" not in body
    assert dispatch.event_calls[-1] == (str(job_id), 1)


async def test_the_sse_stream_falls_back_to_polling(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(
        session_id=session_id,
        status="running",
        events=[
            {"seq": 1, "step": "extract_profile", "status": "ok", "message": "Profile extracted."},
        ],
    )
    # The catch-up returns only the first event; the first polling call returns the terminal one.
    dispatch.event_batches[str(job_id)] = [
        [
            {
                "seq": 1,
                "step": "extract_profile",
                "status": "ok",
                "message": "Profile extracted.",
            }
        ],
        [{"seq": 2, "step": "done", "status": "ok", "message": "Analysis complete."}],
    ]

    async with client.stream("GET", f"/api/v1/jobs/{job_id}/events") as response:
        body = "".join([chunk async for chunk in response.aiter_text()])

    assert "id: 1" in body
    assert "id: 2" in body
    assert body.count("event: done") == 1
    # The relay polled at least twice (catch-up + the poll that returned the terminal event).
    assert len([call for call in dispatch.event_calls if call[0] == str(job_id)]) >= 2


async def test_cancel_and_download(client: httpx.AsyncClient, dispatch: FakeDispatch) -> None:
    session_id, _ = await _session_with_document(client)
    running = dispatch.add_job(session_id=session_id, status="running")
    done = dispatch.add_job(
        session_id=session_id,
        status="done",
        result={
            "score": 80,
            "band": "strong",
            "missing": [
                {
                    "skill": "Kafka",
                    "importance": 0.7,
                    "required": True,
                    "jd_evidence": "Kafka is required.",
                }
            ],
        },
    )

    cancel = await client.post(f"/api/v1/jobs/{running}/cancel")
    assert cancel.status_code == 202
    assert cancel.json()["status"] == "cancelled"

    finished = await client.post(f"/api/v1/jobs/{done}/cancel")
    assert finished.status_code == 409

    markdown = await client.get(f"/api/v1/jobs/{done}/download?format=md")
    assert markdown.status_code == 200
    assert "text/markdown" in markdown.headers["content-type"]
    assert "Kafka" in markdown.text
    assert 'filename="report.md"' in markdown.headers["content-disposition"]

    as_json = await client.get(f"/api/v1/jobs/{done}/download?format=json")
    assert as_json.status_code == 200
    assert as_json.json()["score"] == 80

    assert (await client.get(f"/api/v1/jobs/{running}/download")).status_code == 409


FULL_REPORT = {
    "job_id": "job-1",
    "score": 72.5,
    "band": "moderate",
    "factors": {
        "required_coverage": 0.5,
        "nice_to_have": 1.0,
        "experience_fit": 0.5,
        "cert_gate": 1.0,
        "experience_delta": 1.0,
        "seniority_delta": 0,
    },
    "matched": [
        {
            "skill": "python",
            "requirement": "Python",
            "jd_evidence": "Python is required.",
            "doc_evidence": "Python engineer with five years.",
        }
    ],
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
                    "provider": "Linux Foundation (edX)",
                    "url": "https://example.test/k8s",
                    "hours": 40,
                    "price_usd": 0,
                    "free": True,
                }
            ],
            "certs": [{"name": "CKA", "issuer": "CNCF", "required": False, "url": "https://x"}],
        }
    ],
    "excess": [{"skill": "redis"}],
    "unmapped": [
        {
            "side": "profile",
            "text": "Underwater Origami",
            "evidence": "practised Underwater Origami at weekends",
        },
        {
            "side": "requirement",
            "text": "Quantum Basket Weaving",
            "evidence": "Experience with Quantum Basket Weaving is required.",
        },
    ],
    "warnings": [
        "Excluded 'Application Developer' from skills: its claim is not supported by the quote "
        "it cited."
    ],
    "catalogue_rows": 350,
    "certs_required": [
        {
            "name": "AWS Certified Solutions Architect",
            "issuer": "Amazon Web Services",
            "required": True,
            "held": True,
            "evidence": "AWS Certified Solutions Architect is required.",
            "held_evidence": "AWS Certified Solutions Architect (2024).",
        }
    ],
    "certs_missing": [],
    "learning_plan": [
        {"step": 1, "skill": "kubernetes", "prereqs": ["docker"], "est_hours": 40, "free": True}
    ],
    "tips": ["Close the Kubernetes gap."],
    "fit_summary": "A moderate read.",
    "low_confidence": True,
    "failed_checks": ["freshness"],
    "models": {"manager": "m", "worker": "w"},
    "created_at": "2026-01-01T00:00:00+00:00",
}


async def test_the_downloads_are_the_report(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(session_id=session_id, status="done", result=FULL_REPORT)

    served = await client.get(f"/api/v1/jobs/{job_id}/result")
    as_json = await client.get(f"/api/v1/jobs/{job_id}/download?format=json")
    markdown = await client.get(f"/api/v1/jobs/{job_id}/download?format=md")

    assert as_json.headers["content-type"] == "application/json"
    assert as_json.json() == served.json()
    assert 'filename="report.json"' in as_json.headers["content-disposition"]

    assert "text/markdown" in markdown.headers["content-type"]
    assert 'filename="report.md"' in markdown.headers["content-disposition"]

    body = markdown.text
    # The file is the page: score, band, factors, gaps, plan, certs, tips, fit, and the doubt.
    assert "72.5" in body
    assert "moderate" in body
    assert "required coverage" in body
    assert "python" in body
    assert "Python is required." in body
    assert "Python engineer with five years." in body
    assert "kubernetes" in body
    assert "Kubernetes is required." in body
    assert "Kubernetes Basics" in body
    assert "Linux Foundation (edX)" in body
    assert "CKA" in body
    assert "AWS Certified Solutions Architect" in body
    assert "Amazon Web Services" in body
    assert "AWS Certified Solutions Architect (2024)." in body
    assert "1. **kubernetes**" in body
    assert "docker" in body
    assert "Close the Kubernetes gap." in body
    assert "A moderate read." in body
    assert "Low confidence" in body
    assert "freshness" in body
    # T-048: the file says what the page says — the items outside the catalogue, and the doubt.
    assert "Outside the catalogue (2)" in body
    assert "Underwater Origami" in body
    assert "Quantum Basket Weaving" in body
    assert "Claims we could not support" in body
    assert "Excluded 'Application Developer'" in body
    assert "redis" in body


async def test_the_markdown_download_carries_what_was_not_read(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    """T-072: the file says what the page says — a truncated document is never silent."""
    report = dict(
        FULL_REPORT,
        warnings=[
            "document_truncated:1200",
            "document_unread:the end of the section 'Skills' in your resume was not read",
            "document_unread:1 whole section of the job description was not read (CERTIFICATIONS)",
        ],
    )
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(session_id=session_id, status="done", result=report)

    markdown = await client.get(f"/api/v1/jobs/{job_id}/download?format=md")

    assert markdown.status_code == 200
    assert "Claims we could not support" in markdown.text
    assert "document_truncated:1200" in markdown.text
    assert "the end of the section 'Skills' in your resume was not read" in markdown.text
    assert "1 whole section of the job description was not read (CERTIFICATIONS)" in markdown.text


async def test_the_markdown_carries_the_unread_seniority_note(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    """T-080: the file says what the analysis could not read, in the page's own words."""
    note = "We could not read your title, so the score does not give you the benefit of the doubt."
    report = dict(
        FULL_REPORT,
        seniority_note=note,
        factors={**FULL_REPORT["factors"], "seniority_unread": True},
    )
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(session_id=session_id, status="done", result=report)

    markdown = await client.get(f"/api/v1/jobs/{job_id}/download?format=md")

    assert markdown.status_code == 200
    assert f"> {note}" in markdown.text
    assert "- seniority delta: not read" in markdown.text
    # The machine flag behind the sentence is not printed as a factor.
    assert "seniority unread" not in markdown.text.lower()


async def test_the_markdown_download_carries_the_judgements(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    """T-073: the file says how strongly a match is supported, with the span to check."""
    report = dict(
        FULL_REPORT,
        judgements=[
            {
                "skill": "python",
                "strength": "evidenced",
                "trigger": "employer",
                "doc_evidence": "I built Python services at Acme.",
            },
            {
                "skill": "rust",
                "strength": "mentioned",
                "trigger": "title",
                "doc_evidence": "Rust Conference — attendee.",
            },
            {
                "skill": "go",
                "strength": "negated",
                "trigger": "negation",
                "doc_evidence": "I have never used Go.",
            },
        ],
        warnings=[
            "Excluded 'go' from skills: the sentence around it denies it (negation)."
        ],
    )
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(session_id=session_id, status="done", result=report)

    markdown = await client.get(f"/api/v1/jobs/{job_id}/download?format=md")

    assert markdown.status_code == 200
    assert "How strongly matches are supported" in markdown.text
    assert "**python** — Evidenced: your document says" in markdown.text
    assert "I built Python services at Acme." in markdown.text
    assert "**rust** — Mentioned: your document says" in markdown.text
    assert "Rust Conference — attendee." in markdown.text
    # A denial is not a match: it is named once, with its trigger, in the warnings section.
    assert "**go** —" not in markdown.text
    assert "I have never used Go." not in markdown.text
    assert "Excluded 'go' from skills: the sentence around it denies it (negation)." in markdown.text


async def test_the_report_carries_the_unmapped_items_and_warnings(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    """T-048: the api passes the ai's new payload fields through, unchanged."""
    session_id, _ = await _session_with_document(client)
    job_id = dispatch.add_job(session_id=session_id, status="done", result=FULL_REPORT)

    served = (await client.get(f"/api/v1/jobs/{job_id}/result")).json()
    as_json = (await client.get(f"/api/v1/jobs/{job_id}/download?format=json")).json()

    assert served["unmapped"] == FULL_REPORT["unmapped"]
    assert served["warnings"] == FULL_REPORT["warnings"]
    assert served["catalogue_rows"] == 350
    assert as_json == served
    assert {entry["side"] for entry in served["unmapped"]} == {"profile", "requirement"}


async def test_another_sessions_download_is_404(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    await _session_with_document(client)
    foreign_job = dispatch.add_job(session_id=uuid.uuid4(), status="done", result=FULL_REPORT)

    response = await client.get(f"/api/v1/jobs/{foreign_job}/download?format=md")

    assert response.status_code == 404


async def test_the_job_list_is_the_session_list(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    session_id, _ = await _session_with_document(client)
    dispatch.add_job(session_id=session_id, status="done")
    dispatch.add_job(session_id=uuid.uuid4(), status="done")

    response = await client.get("/api/v1/jobs")

    assert response.status_code == 200
    assert len(response.json()) == 1


async def test_the_job_list_carries_the_score_and_band(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    session_id, _ = await _session_with_document(client)
    dispatch.add_job(session_id=session_id, status="done", score=72.5, band="moderate")

    response = await client.get("/api/v1/jobs")

    [entry] = response.json()
    assert entry["score"] == 72.5
    assert entry["band"] == "moderate"


async def test_the_job_list_carries_a_failed_analysiss_error(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    """T-046: the list shows why an analysis failed — the fixed sentence, never a stack trace."""
    session_id, _ = await _session_with_document(client)
    dispatch.add_job(
        session_id=session_id,
        status="failed",
        error="The analysis was interrupted twice.",
    )

    [entry] = (await client.get("/api/v1/jobs")).json()

    assert entry["status"] == "failed"
    assert entry["error"] == "The analysis was interrupted twice."


async def test_the_job_state_carries_the_resume_it_used(
    client: httpx.AsyncClient, dispatch: FakeDispatch
) -> None:
    """T-046: "New JD" needs the document id, and the ai's status payload does not carry it.

    The api takes it from the session's job list and adds it to the state — so the report page can
    re-analyse the same resume without a second upload.
    """
    session_id, document_id = await _session_with_document(client)
    job_id = dispatch.add_job(
        session_id=session_id, status="done", score=72.5, band="moderate", document_id=document_id
    )
    # The fake's status() mirrors the ai's payload: no document_id there.
    assert "document_id" not in dispatch.jobs[str(job_id)]

    body = (await client.get(f"/api/v1/jobs/{job_id}")).json()

    assert body["id"] == str(job_id)
    assert body["document_id"] == str(document_id)
    assert body["status"] == "done"


async def test_the_logs_do_not_contain_the_jd(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app.main")
    _, document_id = await _session_with_document(client)

    await client.post(
        "/api/v1/jobs",
        json={"document_id": str(document_id), "jd_text": f"{JD_MARKER} secret job text"},
    )

    assert JD_MARKER not in caplog.text


async def test_the_dispatch_keeps_the_ai_services_message() -> None:
    """The ai service says "No result is available yet." — the api must not say the job is gone.

    Telling the user their job does not exist, when it does and simply has no report yet, is a
    lie they would see on the report page.
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "No result is available yet."})

    dispatch = HttpJobDispatch(base_url="http://ai.test", transport=httpx.MockTransport(handler))
    with pytest.raises(AiNotFound) as caught:
        await dispatch.result(uuid.uuid4())

    assert "No result is available yet." in str(caught.value)


async def test_the_dispatch_falls_back_when_the_upstream_message_is_unsafe() -> None:
    """Only a short, plain message is forwarded — never a page, a stack or a long text."""

    cases = [
        httpx.Response(404, text="<html>500 from the proxy</html>"),
        httpx.Response(404, json={"detail": "line one\nline two"}),
        httpx.Response(404, json={"detail": "x" * 200}),
        httpx.Response(404, json={"detail": {"nested": "object"}}),
    ]

    for response in cases:

        def handler(request: httpx.Request, response=response) -> httpx.Response:
            return response

        dispatch = HttpJobDispatch(
            base_url="http://ai.test", transport=httpx.MockTransport(handler)
        )
        with pytest.raises(AiNotFound) as caught:
            await dispatch.result(uuid.uuid4())

        assert "does not exist" in str(caught.value), str(caught.value)
