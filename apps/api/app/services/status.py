"""The status probes: states only, never addresses (docs/API.md §1, Status).

Each probe is bounded by its own short timeout and they run concurrently, so the endpoint answers
while one dependency is broken. The response carries four literals — nothing else.
"""

import asyncio
from typing import Literal

import httpx
from redis.asyncio import Redis

from app.core.config import get_settings
from app.db.session import ping_db

State = Literal["ok", "down", "unknown"]

# Short on purpose: a status page must not hang behind a dead dependency. Docker Desktop keeps a
# stopped container's published port listening, so a broken dependency usually times out rather
# than refusing; an unreachable dependency is reported `down` (it cannot serve). `unknown` is kept
# for an unexpected answer from a dependency that did respond.
_PROBE_TIMEOUT = 0.5


async def _db_state() -> State:
    try:
        ok = await asyncio.wait_for(ping_db(), timeout=_PROBE_TIMEOUT)
    except TimeoutError:
        return "down"
    except Exception:
        return "down"
    return "ok" if ok else "down"


async def _redis_state() -> State:
    client: Redis | None = None
    try:
        client = Redis.from_url(
            get_settings().redis_url,
            socket_connect_timeout=_PROBE_TIMEOUT,
            socket_timeout=_PROBE_TIMEOUT,
        )
        await asyncio.wait_for(client.ping(), timeout=_PROBE_TIMEOUT)
    except TimeoutError:
        return "down"
    except Exception:
        return "down"
    finally:
        if client is not None:
            try:
                await client.aclose()
            except Exception:
                pass
    return "ok"


async def _ai_state() -> State:
    url = f"{get_settings().ai_service_url.rstrip('/')}/health"
    try:
        async with httpx.AsyncClient(timeout=_PROBE_TIMEOUT) as client:
            response = await client.get(url)
    except httpx.TimeoutException:
        return "down"
    except Exception:
        return "down"

    if response.status_code != 200:
        return "unknown"
    try:
        body = response.json()
    except ValueError:
        return "unknown"
    return "ok" if body.get("status") == "ok" else "unknown"


async def collect_status() -> dict[str, State]:
    db, redis, ai = await asyncio.gather(_db_state(), _redis_state(), _ai_state())
    # If this code runs, the api itself is up.
    return {"api": "ok", "db": db, "redis": redis, "ai": ai}
