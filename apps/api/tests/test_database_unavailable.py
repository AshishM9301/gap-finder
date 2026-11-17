"""A database that is not reachable must be a 503 with the error envelope, not a raw 500.

On 2026-11-17 postgres was still replaying its WAL after a machine restart. The first upload
answered `500 Internal server error`, which reads like a crash and tells the user nothing - the
real answer is "the database is not ready yet, try again".

The failure takes more than one shape, and the live proof found both: SQLAlchemy's own
`DBAPIError` when the driver refuses the connection, and a bare `socket.gaierror` when the
database's *name* does not resolve (the container is stopped or still starting).
"""

import socket

import httpx
import pytest
from sqlalchemy.exc import DBAPIError

from app.db.session import get_session
from app.main import app


def _client_for(error: Exception) -> httpx.AsyncClient:
    async def _broken_db():
        raise error

    app.dependency_overrides[get_session] = _broken_db
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture
async def client() -> httpx.AsyncClient:
    async with _client_for(
        DBAPIError("SELECT 1", {}, Exception("connection refused"))
    ) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_session, None)


async def test_a_database_that_is_not_ready_answers_503_with_the_envelope(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/jobs")

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "service_unavailable"
    assert "database" in body["error"]["message"].lower()


async def test_the_503_does_not_leak_the_database_error(client: httpx.AsyncClient) -> None:
    """The envelope's sentence is ours. The driver's message never reaches the user."""
    response = await client.get("/api/v1/jobs")

    assert "connection refused" not in response.text
    assert "SELECT 1" not in response.text


async def test_an_unresolvable_database_host_also_answers_503() -> None:
    """The live proof: with postgres stopped, the driver raised a bare `gaierror`, not a
    `DBAPIError` - and the request answered 500."""
    async with _client_for(socket.gaierror("Name or service not known")) as test_client:
        response = await test_client.get("/api/v1/jobs")
    app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "service_unavailable"
    assert "Name or service not known" not in response.text
