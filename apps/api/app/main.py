import asyncio
import logging
import socket
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import error_payload, register_exception_handlers
from app.core.logging import configure_logging, request_id_var
from app.db.session import engine
from app.janitor.sweep import run_janitor

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    stop_janitor = asyncio.Event()
    janitor = asyncio.create_task(run_janitor(stop_janitor, settings.janitor_interval_seconds))
    logger.info(
        "service_started",
        extra={"service": settings.app_name, "version": settings.app_version},
    )
    try:
        yield
    finally:
        stop_janitor.set()
        with suppress(asyncio.CancelledError):
            await janitor
        await engine.dispose()
        logger.info("service_stopped", extra={"service": settings.app_name})


class RequestContextMiddleware:
    """Attach a request id and emit one structured line per request. No user content.

    Pure ASGI on purpose: `BaseHTTPMiddleware` buffers the response body and hangs streaming
    responses (the SSE relay in `api/v1/jobs.py`).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        request_id = (headers.get(b"x-request-id") or b"").decode("latin-1")
        request_id = request_id or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                MutableHeaders(scope=message).append("x-request-id", request_id)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except (DBAPIError, ConnectionError, socket.gaierror):
            # The database is not reachable - postgres is usually still replaying its WAL after a
            # machine restart, or its name does not resolve yet. Answer with the project's error
            # envelope and a 503: a raw 500 looks like a crash and tells the user nothing. (The
            # health endpoint says the same thing with the state names.)
            logger.exception(
                "request_failed",
                extra={
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            response = JSONResponse(
                status_code=503,
                content=error_payload(
                    "service_unavailable", "The database is not ready. Try again in a moment."
                ),
            )
            await response(scope, receive, send)
            return
        except Exception:
            logger.exception(
                "request_failed",
                extra={
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            raise
        else:
            logger.info(
                "request_complete",
                extra={
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
        finally:
            request_id_var.reset(token)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(RequestContextMiddleware)

    register_exception_handlers(application)
    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()
