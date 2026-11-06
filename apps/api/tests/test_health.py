from collections.abc import AsyncIterator

import httpx
import pytest

from app.main import app

USING_ERROR_ENVELOPE = {"error"}


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


def _assert_envelope(body: dict[str, object], code: str) -> None:
    assert set(body) == USING_ERROR_ENVELOPE
    error = body["error"]
    assert isinstance(error, dict)
    assert error["code"] == code
    assert isinstance(error["message"], str)
    assert error["message"]


async def test_health_checks_postgres_and_redis(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok", "redis": "ok"}
    assert response.headers.get("x-request-id")


async def test_ready_checks_postgres_and_redis(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "db": "ok", "redis": "ok"}


async def test_unknown_route_uses_the_error_envelope(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/nope")

    assert response.status_code == 404
    _assert_envelope(response.json(), "not_found")


async def test_wrong_method_uses_the_error_envelope(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/v1/health")

    assert response.status_code == 405
    _assert_envelope(response.json(), "method_not_allowed")
