import hashlib
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.models import Session as SessionRow
from app.db.session import async_session_factory
from app.main import app

COOKIE_NAME = get_settings().session_cookie_name


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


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


async def _row(session_id: uuid.UUID) -> SessionRow | None:
    async with async_session_factory() as db:
        return await db.get(SessionRow, session_id)


async def _set_deadline(session_id: uuid.UUID, deadline: datetime) -> None:
    async with async_session_factory() as db:
        row = await db.get(SessionRow, session_id)
        assert row is not None
        row.delete_after = deadline
        await db.commit()


async def _count_sessions() -> int:
    async with async_session_factory() as db:
        total = await db.scalar(select(func.count()).select_from(SessionRow))
    return int(total or 0)


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def test_create_session_sets_a_hardened_cookie(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    response = await client.post("/api/v1/session")

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "created_at", "delete_after"}
    created_sessions.append(uuid.UUID(body["id"]))

    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE_NAME}=")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Path=/" in cookie
    assert client.cookies.get(COOKIE_NAME)


async def test_token_is_hashed(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    response = await client.post("/api/v1/session")
    session_id = uuid.UUID(response.json()["id"])
    created_sessions.append(session_id)

    token = client.cookies.get(COOKIE_NAME)
    assert token is not None

    row = await _row(session_id)
    assert row is not None
    assert row.token_hash == hashlib.sha256(token.encode("utf-8")).hexdigest()
    assert row.token_hash != token
    # The plaintext must not be recoverable from any string column on the row.
    assert token not in row.token_hash
    assert token not in row.status


async def test_get_session_returns_the_state(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    created = (await client.post("/api/v1/session")).json()
    created_sessions.append(uuid.UUID(created["id"]))

    response = await client.get("/api/v1/session")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "id",
        "created_at",
        "last_seen_at",
        "delete_after",
        "hard_expires_at",
        "status",
        "document_count",
    }
    assert body["id"] == created["id"]
    assert body["status"] == "active"
    assert body["document_count"] == 0
    assert _parse(body["last_seen_at"]) >= _parse(body["created_at"])


async def test_extend_slides_the_deadline_forward(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    created = (await client.post("/api/v1/session")).json()
    session_id = uuid.UUID(created["id"])
    created_sessions.append(session_id)

    close_deadline = datetime.now(UTC) + timedelta(seconds=30)
    await _set_deadline(session_id, close_deadline)

    response = await client.post("/api/v1/session/extend")

    assert response.status_code == 200
    moved = _parse(response.json()["delete_after"])
    ttl = get_settings().session_ttl_seconds
    assert moved > close_deadline + timedelta(seconds=ttl - 60)
    assert moved <= datetime.now(UTC) + timedelta(seconds=ttl + 5)


async def test_delete_is_idempotent(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    created = (await client.post("/api/v1/session")).json()
    session_id = uuid.UUID(created["id"])

    first = await client.delete("/api/v1/session")

    assert first.status_code == 200
    assert first.json() == {"deleted": True, "documents_deleted": 0}
    assert await _row(session_id) is None

    second = await client.delete("/api/v1/session")

    assert second.status_code == 200
    assert second.json() == {"deleted": True, "documents_deleted": 0}


async def test_get_without_cookie_is_a_404_envelope_and_creates_nothing(
    client: httpx.AsyncClient,
) -> None:
    before = await _count_sessions()

    response = await client.get("/api/v1/session")

    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "invalid_session"
    assert isinstance(body["error"]["message"], str)
    assert await _count_sessions() == before


async def test_unknown_cookie_is_a_404_envelope(client: httpx.AsyncClient) -> None:
    client.cookies.set(COOKIE_NAME, "not-a-real-token")

    response = await client.get("/api/v1/session")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "invalid_session"


async def test_expired_session_is_a_404_envelope(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    created = (await client.post("/api/v1/session")).json()
    session_id = uuid.UUID(created["id"])
    created_sessions.append(session_id)
    await _set_deadline(session_id, datetime.now(UTC) - timedelta(seconds=1))

    response = await client.get("/api/v1/session")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "invalid_session"


async def test_docs_page_still_works(client: httpx.AsyncClient) -> None:
    response = await client.get("/docs")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
