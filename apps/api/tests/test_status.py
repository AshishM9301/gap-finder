import time
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.models import Session as SessionRow
from app.db.session import async_session_factory
from app.main import app
from app.services import status as status_service


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


async def _session_count() -> int:
    async with async_session_factory() as db:
        count = await db.scalar(select(func.count()).select_from(SessionRow))
    return int(count or 0)


async def test_status_reports_every_service_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/status")

    assert response.status_code == 200
    assert response.json() == {"api": "ok", "db": "ok", "redis": "ok", "ai": "ok"}


async def test_status_needs_no_session_and_creates_none(client: httpx.AsyncClient) -> None:
    before = await _session_count()

    anonymous = await client.get("/api/v1/status")
    client.cookies.set(get_settings().session_cookie_name, "not-a-real-token")
    invalid = await client.get("/api/v1/status")

    assert anonymous.status_code == 200
    assert invalid.status_code == 200
    assert await _session_count() == before


async def test_status_never_leaks_topology(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/status")
    body = response.text.lower()
    settings = get_settings()

    forbidden = [
        "postgresql",
        "asyncpg",
        "redis://",
        "gapfinder:gapfinder",
        "http://ai",
        ":8001",
        ":5432",
        ":6379",
        "localhost",
        settings.ai_service_url.lower(),
        settings.database_url.lower(),
    ]
    for needle in forbidden:
        assert needle not in body


async def test_status_body_has_only_the_four_states(client: httpx.AsyncClient) -> None:
    body = (await client.get("/api/v1/status")).json()

    assert set(body) == {"api", "db", "redis", "ai"}
    assert all(value in {"ok", "down", "unknown"} for value in body.values())


async def test_status_answers_while_the_database_is_down(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _db_down() -> bool:
        return False

    monkeypatch.setattr(status_service, "ping_db", _db_down)

    response = await client.get("/api/v1/status")

    assert response.status_code == 200
    body = response.json()
    assert body["db"] == "down"
    assert body["api"] == "ok"
    assert body["redis"] == "ok"
    assert body["ai"] == "ok"


async def test_probes_are_independent(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _redis_down() -> str:
        return "down"

    monkeypatch.setattr(status_service, "_redis_state", _redis_down)

    body = (await client.get("/api/v1/status")).json()

    assert body["redis"] == "down"
    assert body["db"] == "ok"
    assert body["ai"] == "ok"


async def test_a_hanging_probe_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _hang() -> bool:
        import asyncio

        await asyncio.sleep(5)
        return True

    monkeypatch.setattr(status_service, "ping_db", _hang)

    started = time.perf_counter()
    result = await status_service.collect_status()
    elapsed = time.perf_counter() - started

    assert elapsed < 1.5
    assert result["db"] == "down"
    assert result["api"] == "ok"
