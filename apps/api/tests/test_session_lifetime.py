import hashlib
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.models import Session as SessionRow
from app.db.models import SessionAudit
from app.db.session import async_session_factory
from app.janitor.sweep import sweep_once
from app.main import app
from app.services.session import create_session, find_session_by_token
from app.storage import get_storage
from app.storage.local import LocalStorage


@pytest.fixture(autouse=True)
def _schema(migrated_schema: None) -> None:
    """Every test needs the 0002 migration applied."""


@pytest.fixture(autouse=True)
def no_running_job(monkeypatch: pytest.MonkeyPatch) -> None:
    """Default: the AI service says "no job running" (the endpoint does not exist yet)."""

    async def _false(_: uuid.UUID) -> bool:
        return False

    monkeypatch.setattr("app.janitor.sweep.ai_session_is_running", _false)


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
    assert response.status_code == 201
    session_id = uuid.UUID(response.json()["id"])
    created_sessions.append(session_id)
    return session_id


async def _row(session_id: uuid.UUID) -> SessionRow | None:
    async with async_session_factory() as db:
        return await db.get(SessionRow, session_id)


async def _set_session(session_id: uuid.UUID, **values: object) -> None:
    async with async_session_factory() as db:
        row = await db.get(SessionRow, session_id)
        assert row is not None
        for key, value in values.items():
            setattr(row, key, value)
        await db.commit()


async def _audit_rows(session_id: uuid.UUID) -> int:
    async with async_session_factory() as db:
        count = await db.scalar(
            select(func.count())
            .select_from(SessionAudit)
            .where(SessionAudit.session_id_hash == _digest(session_id))
        )
    return int(count or 0)


async def _session_count() -> int:
    async with async_session_factory() as db:
        count = await db.scalar(select(func.count()).select_from(SessionRow))
    return int(count or 0)


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def test_hard_expires_at_is_not_null(migrated_schema: None) -> None:
    from sqlalchemy import text

    async with async_session_factory() as db:
        result = await db.execute(
            text(
                "select is_nullable from information_schema.columns "
                "where table_name = 'sessions' and column_name = 'hard_expires_at'"
            )
        )
        is_nullable = result.scalar_one_or_none()
    assert is_nullable == "NO"


async def test_new_session_has_two_deadlines(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    session_id = await _new_session(client, created_sessions)
    row = await _row(session_id)
    assert row is not None

    settings = get_settings()
    idle = (row.delete_after - row.created_at).total_seconds()
    ceiling = (row.hard_expires_at - row.created_at).total_seconds()
    assert abs(idle - settings.session_ttl_seconds) <= 1
    assert abs(ceiling - settings.session_max_seconds) <= 1
    assert row.hard_expires_at > row.delete_after


async def test_heartbeat_slides_only_the_idle_deadline(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    session_id = await _new_session(client, created_sessions)
    row = await _row(session_id)
    assert row is not None
    original_ceiling = row.hard_expires_at
    old_idle = datetime.now(UTC) + timedelta(seconds=20)
    await _set_session(
        session_id,
        delete_after=old_idle,
        last_seen_at=datetime.now(UTC) - timedelta(seconds=500),
    )

    response = await client.post("/api/v1/session/heartbeat")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "id",
        "created_at",
        "last_seen_at",
        "delete_after",
        "hard_expires_at",
        "status",
    }
    assert datetime.fromisoformat(body["delete_after"].replace("Z", "+00:00")) > old_idle
    assert _parse(body["hard_expires_at"]) == original_ceiling

    refreshed = await _row(session_id)
    assert refreshed is not None
    assert refreshed.hard_expires_at == original_ceiling
    assert refreshed.delete_after > old_idle


async def test_heartbeat_without_cookie_is_404_and_creates_no_session(
    client: httpx.AsyncClient,
) -> None:
    before = await _session_count()

    response = await client.post("/api/v1/session/heartbeat")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "invalid_session"
    assert await _session_count() == before


async def test_heartbeat_is_cheap(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    session_id = await _new_session(client, created_sessions)
    before = await _audit_rows(session_id)

    body = (await client.post("/api/v1/session/heartbeat")).json()

    assert "document_count" not in body
    assert await _audit_rows(session_id) == before


async def test_get_session_returns_both_deadlines(
    client: httpx.AsyncClient, created_sessions: list[uuid.UUID]
) -> None:
    await _new_session(client, created_sessions)

    response = await client.get("/api/v1/session")

    assert response.status_code == 200
    body = response.json()
    assert "delete_after" in body
    assert "hard_expires_at" in body


async def test_janitor_sweeps_an_idle_expired_session(
    client: httpx.AsyncClient,
    created_sessions: list[uuid.UUID],
    storage_root: Path,
) -> None:
    session_id = await _new_session(client, created_sessions)
    now = datetime.now(UTC)
    await _set_session(
        session_id,
        delete_after=now - timedelta(seconds=5),
        hard_expires_at=now + timedelta(hours=1),
    )

    await sweep_once(storage=LocalStorage(storage_root))

    assert await _row(session_id) is None
    assert await _audit_rows(session_id) == 1


async def test_janitor_sweeps_a_ceiling_expired_session(
    client: httpx.AsyncClient,
    created_sessions: list[uuid.UUID],
    storage_root: Path,
) -> None:
    session_id = await _new_session(client, created_sessions)
    now = datetime.now(UTC)
    await _set_session(
        session_id,
        delete_after=now + timedelta(hours=1),
        hard_expires_at=now - timedelta(seconds=5),
    )

    await sweep_once(storage=LocalStorage(storage_root))

    assert await _row(session_id) is None


async def test_heartbeat_cannot_extend_the_ceiling(
    client: httpx.AsyncClient,
    created_sessions: list[uuid.UUID],
    storage_root: Path,
) -> None:
    session_id = await _new_session(client, created_sessions)
    now = datetime.now(UTC)
    await _set_session(
        session_id,
        delete_after=now + timedelta(hours=1),
        hard_expires_at=now - timedelta(seconds=1),
    )

    response = await client.post("/api/v1/session/heartbeat")
    await sweep_once(storage=LocalStorage(storage_root))

    assert response.status_code == 404
    assert await _row(session_id) is None


async def test_sweep_defers_while_a_job_is_running(
    client: httpx.AsyncClient,
    created_sessions: list[uuid.UUID],
    storage_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session_id = await _new_session(client, created_sessions)
    await _set_session(session_id, delete_after=datetime.now(UTC) - timedelta(seconds=5))

    async def _running(_: uuid.UUID) -> bool:
        return True

    monkeypatch.setattr("app.janitor.sweep.ai_session_is_running", _running)
    await sweep_once(storage=LocalStorage(storage_root))
    assert await _row(session_id) is not None
    assert await _audit_rows(session_id) == 0

    async def _finished(_: uuid.UUID) -> bool:
        return False

    monkeypatch.setattr("app.janitor.sweep.ai_session_is_running", _finished)
    await sweep_once(storage=LocalStorage(storage_root))
    assert await _row(session_id) is None


async def test_deferral_fails_closed_when_the_ai_service_errors(
    client: httpx.AsyncClient,
    created_sessions: list[uuid.UUID],
    storage_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session_id = await _new_session(client, created_sessions)
    await _set_session(session_id, delete_after=datetime.now(UTC) - timedelta(seconds=5))

    async def _boom(_: uuid.UUID) -> bool:
        raise RuntimeError("ai service unreachable")

    monkeypatch.setattr("app.janitor.sweep.ai_session_is_running", _boom)
    await sweep_once(storage=LocalStorage(storage_root))

    assert await _row(session_id) is None


async def test_beacon_is_never_deferred(
    client: httpx.AsyncClient,
    created_sessions: list[uuid.UUID],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session_id = await _new_session(client, created_sessions)

    async def _running(_: uuid.UUID) -> bool:
        return True

    monkeypatch.setattr("app.janitor.sweep.ai_session_is_running", _running)
    response = await client.post("/api/v1/session/end")

    assert response.status_code == 200
    assert response.json()["deleted"] is True
    assert await _row(session_id) is None


async def test_ceiling_smaller_than_idle_still_works(
    created_sessions: list[uuid.UUID],
) -> None:
    async with async_session_factory() as db:
        row, token = await create_session(db, ttl_seconds=100, max_seconds=50)
        session_id = row.id
        created_sessions.append(session_id)

        assert row.hard_expires_at < row.delete_after

        row.hard_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await db.commit()

        assert await find_session_by_token(db, token) is None
