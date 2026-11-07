import hashlib
import io
import uuid
import zipfile
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from app.db.models import Session as SessionRow
from app.db.session import async_session_factory
from app.main import app
from app.storage import get_storage
from app.storage.local import LocalStorage

PDF = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
EXE = b"MZ\x90\x00\x03\x00\x00\x00payload"


def _docx_bytes() -> bytes:
    buffer = io.BytesIO()
    content_types = (
        '<?xml version="1.0"?>'
        "<Types>"
        '<Override PartName="/word/document.xml" ContentType="application/'
        'vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("word/document.xml", "<w:document/>")
    return buffer.getvalue()


def _plain_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("hello.txt", "hi")
    return buffer.getvalue()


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
        await db.commit()


async def _new_session(client: httpx.AsyncClient, created_sessions: list[uuid.UUID]) -> uuid.UUID:
    response = await client.post("/api/v1/session")
    assert response.status_code == 201
    session_id = uuid.UUID(response.json()["id"])
    created_sessions.append(session_id)
    return session_id


async def _upload(
    client: httpx.AsyncClient,
    content: bytes,
    filename: str,
    *,
    content_type: str = "application/octet-stream",
    kind: str = "resume",
) -> httpx.Response:
    return await client.post(
        "/api/v1/documents",
        files={"file": (filename, content, content_type)},
        data={"kind": kind},
    )


def _files(storage_root: Path) -> list[Path]:
    root = storage_root / "uploads"
    if not root.exists():
        return []
    return sorted(path for path in root.rglob("*") if path.is_file())


async def test_pdf_upload_stores_the_file_and_returns_metadata(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    session_id = await _new_session(client, created_sessions)

    response = await _upload(client, PDF, "resume.pdf", content_type="application/pdf")

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "kind", "filename", "mime", "size_bytes", "sha256"}
    assert body["kind"] == "resume"
    assert body["filename"] == "resume.pdf"
    assert body["mime"] == "application/pdf"
    assert body["size_bytes"] == len(PDF)
    assert body["sha256"] == hashlib.sha256(PDF).hexdigest()

    files = _files(storage_root)
    assert len(files) == 1
    assert files[0].suffix == ".pdf"
    assert str(session_id) in {parent.name for parent in files[0].parents}
    assert hashlib.sha256(files[0].read_bytes()).hexdigest() == body["sha256"]
    assert str(storage_root) not in response.text


async def test_renamed_png_is_rejected_and_leaves_no_file(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)

    response = await _upload(client, PNG, "resume.pdf", content_type="application/pdf")

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_media_type"
    assert _files(storage_root) == []


async def test_oversized_file_is_rejected_and_leaves_no_file(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)
    too_big = b"a" * (11 * 1024 * 1024)

    response = await _upload(client, too_big, "big.txt", content_type="text/plain")

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"
    assert _files(storage_root) == []


async def test_executable_is_rejected(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)

    response = await _upload(client, EXE, "tool.exe")

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_media_type"
    assert _files(storage_root) == []


async def test_empty_file_is_rejected(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)

    response = await _upload(client, b"", "empty.txt", content_type="text/plain")

    assert response.status_code == 415
    assert _files(storage_root) == []


async def test_duplicate_upload_is_deduplicated(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)

    first = await _upload(client, PDF, "resume.pdf")
    second = await _upload(client, PDF, "copy.pdf")

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["sha256"] == second.json()["sha256"]
    assert len(_files(storage_root)) == 1


async def test_get_returns_metadata_never_bytes(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    await _new_session(client, created_sessions)
    document_id = (await _upload(client, PDF, "resume.pdf")).json()["id"]

    response = await client.get(f"/api/v1/documents/{document_id}")

    assert response.status_code == 200
    assert "application/json" in response.headers["content-type"]
    assert set(response.json()) == {"id", "kind", "filename", "mime", "size_bytes", "sha256"}
    assert PDF.decode("latin-1") not in response.text


async def test_document_from_another_session_is_404(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    await _new_session(client, created_sessions)
    document_id = (await _upload(client, PDF, "resume.pdf")).json()["id"]

    await _new_session(client, created_sessions)  # replaces the cookie with a new session

    response = await client.get(f"/api/v1/documents/{document_id}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_upload_without_cookie_creates_a_session_implicitly(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    response = await _upload(
        client, b"plain text resume\n", "resume.txt", content_type="text/plain"
    )

    assert response.status_code == 201
    assert "gapfinder_session=" in response.headers["set-cookie"]

    state = await client.get("/api/v1/session")
    assert state.status_code == 200
    created_sessions.append(uuid.UUID(state.json()["id"]))


async def test_txt_and_markdown_are_accepted(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)

    text_response = await _upload(client, b"hello\nworld\n", "notes.txt", content_type="text/plain")
    markdown_response = await _upload(
        client, b"# Title\n\nbody\n", "notes.md", content_type="text/markdown"
    )

    assert text_response.status_code == 201
    assert text_response.json()["mime"] == "text/plain"
    assert markdown_response.status_code == 201
    assert markdown_response.json()["mime"] == "text/markdown"

    suffixes = sorted(path.suffix for path in _files(storage_root))
    assert suffixes == [".md", ".txt"]


async def test_docx_is_accepted_but_a_plain_zip_is_not(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)

    docx_response = await _upload(client, _docx_bytes(), "resume.docx")
    zip_response = await _upload(client, _plain_zip(), "archive.docx")

    assert docx_response.status_code == 201
    assert docx_response.json()["mime"].endswith("wordprocessingml.document")
    assert zip_response.status_code == 415
    assert len(_files(storage_root)) == 1
    assert _files(storage_root)[0].suffix == ".docx"


async def test_delete_removes_the_row_and_the_file(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID], storage_root: Path
) -> None:
    await _new_session(client, created_sessions)
    document_id = (await _upload(client, PDF, "resume.pdf")).json()["id"]

    response = await client.delete(f"/api/v1/documents/{document_id}")

    assert response.status_code == 200
    assert response.json() == {"deleted": True}
    assert (await client.get(f"/api/v1/documents/{document_id}")).status_code == 404
    assert _files(storage_root) == []
