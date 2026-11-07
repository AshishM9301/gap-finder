import hashlib
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from app.db.models import Document, SessionAudit
from app.db.models import Session as SessionRow
from app.db.session import async_session_factory
from app.janitor.sweep import sweep_once
from app.main import app
from app.storage import get_storage
from app.storage.local import LocalStorage

PDF = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture
def storage_root(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
async def client(storage_root: Path) -> AsyncIterator[httpx.AsyncClient]:
    app.dependency_overrides[get_storage] = lambda: LocalStorage(storage_root)
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_storage, None)


@pytest.fixture
async def created_sessions() -> AsyncIterator[list[uuid.UUID]]:
    ids: list[uuid.UUID] = []
    yield ids

    async with async_session_factory() as db:
        for session_id in ids:
            row = await db.get(SessionRow, session_id)
            if row is not None:
                await db.delete(row)
            audit = await db.get(SessionAudit, _digest(session_id))
            if audit is not None:
                await db.delete(audit)
        await db.commit()


def _digest(session_id: uuid.UUID) -> str:
    return hashlib.sha256(str(session_id).encode("utf-8")).hexdigest()


async def _new_session(client: httpx.AsyncClient, created_sessions: list[uuid.UUID]) -> uuid.UUID:
    response = await client.post("/api/v1/session")
    session_id = uuid.UUID(response.json()["id"])
    created_sessions.append(session_id)
    return session_id


async def _upload(client: httpx.AsyncClient, filename: str = "resume.pdf") -> dict[str, object]:
    response = await client.post(
        "/api/v1/documents",
        files={"file": (filename, PDF, "application/pdf")},
        data={"kind": "resume"},
    )
    assert response.status_code == 201
    return response.json()


async def _audit(session_id: uuid.UUID) -> SessionAudit | None:
    async with async_session_factory() as db:
        return await db.get(SessionAudit, _digest(session_id))


async def _session_row(session_id: uuid.UUID) -> SessionRow | None:
    async with async_session_factory() as db:
        return await db.get(SessionRow, session_id)


async def _document_rows(session_id: uuid.UUID) -> int:
    async with async_session_factory() as db:
        count = await db.scalar(
            select(func.count()).select_from(Document).where(Document.session_id == session_id)
        )
    return int(count or 0)


async def _set_session(session_id: uuid.UUID, **values: object) -> None:
    async with async_session_factory() as db:
        row = await db.get(SessionRow, session_id)
        assert row is not None
        for key, value in values.items():
            setattr(row, key, value)
        await db.commit()


def _files(storage_root: Path, session_id: uuid.UUID) -> list[Path]:
    folder = storage_root / "uploads" / str(session_id)
    if not folder.exists():
        return []
    return sorted(path for path in folder.rglob("*") if path.is_file())


async def test_delete_purges_rows_files_and_writes_a_pii_free_audit_row(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    session_id = await _new_session(client, created_sessions)
    document = await _upload(client)
    assert _files(storage_root, session_id)

    response = await client.delete("/api/v1/session")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "documents_deleted": 1}

    assert _files(storage_root, session_id) == []
    assert await _session_row(session_id) is None
    assert await _document_rows(session_id) == 0

    audit = await _audit(session_id)
    assert audit is not None
    assert audit.session_id_hash == _digest(session_id)
    assert audit.document_count == 1
    assert audit.total_bytes == len(PDF)
    assert audit.deleted_at is not None

    # No PII: no plaintext session id, no filename, no document text.
    row_text = " ".join(value for value in vars(audit).values() if isinstance(value, str))
    assert str(session_id) not in row_text
    assert "resume.pdf" not in row_text
    assert document["sha256"] not in row_text


async def test_delete_twice_does_not_double_count_the_audit_row(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    session_id = await _new_session(client, created_sessions)
    await _upload(client)

    first = await client.delete("/api/v1/session")
    second = await client.delete("/api/v1/session")

    assert first.json() == {"deleted": True, "documents_deleted": 1}
    assert second.json() == {"deleted": True, "documents_deleted": 0}

    async with async_session_factory() as db:
        audit_count = await db.scalar(
            select(func.count())
            .select_from(SessionAudit)
            .where(SessionAudit.session_id_hash == _digest(session_id))
        )
    assert int(audit_count or 0) == 1


async def test_orphan_sweep(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    session_id = await _new_session(client, created_sessions)
    await _upload(client)
    await _set_session(session_id, delete_after=datetime.now(UTC) - timedelta(seconds=5))

    swept = await sweep_once(storage=LocalStorage(storage_root))

    assert swept >= 1
    assert await _session_row(session_id) is None
    assert await _document_rows(session_id) == 0
    assert _files(storage_root, session_id) == []
    assert await _audit(session_id) is not None


async def test_crash_midway_is_finished_by_the_sweep(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    session_id = await _new_session(client, created_sessions)
    await _upload(client)

    # Simulate a purge that crashed right after the resumable marker.
    await _set_session(session_id, status="deleting")

    await sweep_once(storage=LocalStorage(storage_root))

    assert await _session_row(session_id) is None
    assert await _document_rows(session_id) == 0
    assert _files(storage_root, session_id) == []
    assert await _audit(session_id) is not None


async def test_deleting_one_session_never_touches_another(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    film_session = await _new_session(client, created_sessions)
    await _upload(client, "first.pdf")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as other:
        other_session = await _new_session(other, created_sessions)
        other_document = await _upload(other, "second.pdf")

        response = await client.delete("/api/v1/session")

        assert response.json()["documents_deleted"] == 1
        assert _files(storage_root, film_session) == []
        assert len(_files(storage_root, other_session)) == 1
        assert await _session_row(other_session) is not None
        assert await _document_rows(other_session) == 1

        still_there = await other.get(f"/api/v1/documents/{other_document['id']}")
        assert still_there.status_code == 200


async def test_janitor_endpoint_reports_the_last_sweep(client: httpx.AsyncClient) -> None:
    before = await client.get("/api/v1/admin/janitor")

    assert before.status_code == 200
    assert set(before.json()) == {
        "last_swept_at",
        "rows_swept",
        "failures",
        "running",
        "interval_seconds",
    }

    await sweep_once()
    after = await client.get("/api/v1/admin/janitor")

    assert after.status_code == 200
    assert after.json()["last_swept_at"] is not None


async def test_beacon_without_cookie_deletes_nothing(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post("/api/v1/session/end")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "documents_deleted": 0}


async def test_beacon_with_cookie_purges(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    session_id = await _new_session(client, created_sessions)
    await _upload(client)

    # A sendBeacon-style POST: no body, no content type.
    response = await client.post("/api/v1/session/end")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "documents_deleted": 1}
    assert _files(storage_root, session_id) == []
    assert await _session_row(session_id) is None


async def test_admin_purge_by_id(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    session_id = await _new_session(client, created_sessions)
    await _upload(client)

    response = await client.post(f"/api/v1/admin/sessions/{session_id}/purge")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "documents_deleted": 1}
    assert await _session_row(session_id) is None
    assert _files(storage_root, session_id) == []
