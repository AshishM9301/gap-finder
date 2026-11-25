"""The `/ops` relay: the ai service's usage aggregate and the per-job drill-down.

The browser never talks to the ai service (`AD-006d`); this route is the same-origin path the
operator's page uses. It exposes numbers only — the ledger has no document text, the scan's
diagnostics are counts and ratios (T-070), and the admin run view is pointers and counts. The
relay is a pass-through: the payload's shape belongs to the ai service and is not re-typed here.
"""

from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Query

from app.core.config import get_settings
from app.core.errors import AppError

router = APIRouter(prefix="/ops", tags=["ops"])


class OpsUnavailable(Exception):
    """The ai service could not answer."""


class OpsNotFound(Exception):
    """The ai service does not know the job."""


class OpsDispatch:
    """The relay contract; tests replace it through `get_ops_dispatch`."""

    async def usage(self, *, since: str | None, model: str | None) -> dict[str, Any]: ...

    async def job(self, job_id: UUID) -> dict[str, Any]: ...


class HttpOpsDispatch(OpsDispatch):
    def __init__(self, base_url: str | None = None, timeout: float | None = None) -> None:
        settings = get_settings()
        self._base = (base_url or settings.ai_service_url).rstrip("/")
        self._timeout = timeout or settings.dependency_timeout_seconds

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(f"{self._base}{path}", params=params)
        except Exception as error:
            raise OpsUnavailable("The operations endpoint is unavailable.") from error

        if response.status_code == 404:
            raise OpsNotFound("The job does not exist.")
        if response.status_code >= 400:
            raise OpsUnavailable("The operations endpoint returned an error.")
        return response.json()

    async def usage(self, *, since: str | None, model: str | None) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if since:
            params["since"] = since
        if model:
            params["model"] = model
        return await self._get("/admin/usage", params)

    async def job(self, job_id: UUID) -> dict[str, Any]:
        return await self._get(f"/admin/jobs/{job_id}")


_dispatch = HttpOpsDispatch()


def get_ops_dispatch() -> OpsDispatch:
    return _dispatch


@router.get("/usage")
async def ops_usage(
    since: str | None = Query(default=None),
    model: str | None = Query(default=None),
    dispatch: OpsDispatch = Depends(get_ops_dispatch),
) -> dict[str, Any]:
    try:
        return await dispatch.usage(since=since, model=model)
    except OpsUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error


@router.get("/jobs/{job_id}")
async def ops_job(
    job_id: UUID,
    dispatch: OpsDispatch = Depends(get_ops_dispatch),
) -> dict[str, Any]:
    try:
        return await dispatch.job(job_id)
    except OpsNotFound as error:
        raise AppError("not_found", str(error), 404) from error
    except OpsUnavailable as error:
        raise AppError("service_unavailable", str(error), 503) from error
