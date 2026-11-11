import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.api.v1.admin import router as admin_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.sessions_internal import router as sessions_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import engine, ping_db

logger = logging.getLogger(__name__)


async def _ping_redis() -> bool:
    client: Redis | None = None
    try:
        client = Redis.from_url(
            get_settings().redis_url,
            socket_connect_timeout=get_settings().dependency_timeout_seconds,
            socket_timeout=get_settings().dependency_timeout_seconds,
        )
        await client.ping()
    except Exception:
        return False
    finally:
        if client is not None:
            await client.aclose()
    return True


async def _dependency_states() -> tuple[bool, bool]:
    timeout = get_settings().dependency_timeout_seconds
    results = await asyncio.gather(
        asyncio.wait_for(ping_db(), timeout=timeout),
        asyncio.wait_for(_ping_redis(), timeout=timeout),
        return_exceptions=True,
    )
    return results[0] is True, results[1] is True


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    logger.info(
        "service_started",
        extra={"service": settings.app_name, "version": settings.app_version},
    )
    yield
    await engine.dispose()
    logger.info("service_stopped", extra={"service": settings.app_name})


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    application.include_router(jobs_router)
    application.include_router(admin_router)
    application.include_router(sessions_router)

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/ready")
    async def ready() -> JSONResponse:
        db_ok, redis_ok = await _dependency_states()
        if db_ok and redis_ok:
            return JSONResponse({"status": "ready", "db": "ok", "redis": "ok"})
        return JSONResponse(
            {
                "status": "unavailable",
                "db": "ok" if db_ok else "error",
                "redis": "ok" if redis_ok else "error",
            },
            status_code=503,
        )

    return application


app = create_app()
