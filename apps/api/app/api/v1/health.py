"""Liveness (/health) and readiness (/ready), as documented in docs/API.md §1."""

import asyncio
import logging

from fastapi import APIRouter
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import ping_db
from app.schemas.health import HealthResponse, ReadyResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])
_settings = get_settings()


async def _ping_redis() -> bool:
    client: Redis | None = None
    try:
        client = Redis.from_url(
            _settings.redis_url,
            socket_connect_timeout=_settings.dependency_timeout_seconds,
            socket_timeout=_settings.dependency_timeout_seconds,
        )
        await client.ping()
    except Exception:
        return False
    finally:
        if client is not None:
            await client.aclose()
    return True


async def _dependency_states() -> tuple[bool, bool]:
    timeout = _settings.dependency_timeout_seconds
    results = await asyncio.gather(
        asyncio.wait_for(ping_db(), timeout=timeout),
        asyncio.wait_for(_ping_redis(), timeout=timeout),
        return_exceptions=True,
    )
    db_ok = results[0] is True
    redis_ok = results[1] is True
    return db_ok, redis_ok


def _unavailable_message(db_ok: bool, redis_ok: bool) -> str:
    failed = []
    if not db_ok:
        failed.append("database")
    if not redis_ok:
        failed.append("redis")
    return f"Unavailable: {', '.join(failed)}."


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    db_ok, redis_ok = await _dependency_states()
    if not (db_ok and redis_ok):
        # A failing dependency is a 503 with the error envelope, never a 500 or a traceback.
        raise AppError("service_unavailable", _unavailable_message(db_ok, redis_ok), 503)
    return HealthResponse(status="ok", db="ok", redis="ok")


@router.get("/ready", response_model=ReadyResponse)
async def ready() -> ReadyResponse:
    db_ok, redis_ok = await _dependency_states()
    if not (db_ok and redis_ok):
        raise AppError("service_unavailable", _unavailable_message(db_ok, redis_ok), 503)
    return ReadyResponse(status="ready", db="ok", redis="ok")
