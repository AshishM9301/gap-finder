"""Calls to the ai service's internal jobs API. HTTP only — never imports its code (AD-002)."""

from typing import Any
from uuid import UUID

import httpx

from app.core.config import get_settings


class AiUnavailable(Exception):
    """The ai service could not be reached / answered badly."""


class AiNotFound(Exception):
    """The ai service does not know the job."""


class AiConflict(Exception):
    """The ai service refused (e.g. the job is still running)."""


class JobDispatch:
    """The relay contract; tests replace it through `get_dispatch`."""

    async def create(self, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def status(self, job_id: UUID) -> dict[str, Any]: ...
    async def result(self, job_id: UUID) -> dict[str, Any]: ...
    async def events(self, job_id: UUID, *, after: int) -> list[dict[str, Any]]: ...
    async def cancel(self, job_id: UUID) -> dict[str, Any]: ...
    async def session_jobs(self, session_id: UUID) -> list[dict[str, Any]]: ...


class HttpJobDispatch(JobDispatch):
    def __init__(self, base_url: str | None = None, timeout: float | None = None) -> None:
        settings = get_settings()
        self._base = (base_url or settings.ai_service_url).rstrip("/")
        self._timeout = timeout or settings.dependency_timeout_seconds

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.request(method, f"{self._base}{path}", **kwargs)
        except Exception as error:
            raise AiUnavailable("The ai service is unavailable.") from error

        if response.status_code == 404:
            raise AiNotFound("The job does not exist.")
        if response.status_code == 409:
            raise AiConflict("The job is not ready.")
        if response.status_code >= 400:
            raise AiUnavailable("The ai service returned an error.")
        return response.json()

    async def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/internal/jobs", json=payload)

    async def status(self, job_id: UUID) -> dict[str, Any]:
        return await self._request("GET", f"/internal/jobs/{job_id}")

    async def result(self, job_id: UUID) -> dict[str, Any]:
        return await self._request("GET", f"/internal/jobs/{job_id}/result")

    async def events(self, job_id: UUID, *, after: int) -> list[dict[str, Any]]:
        return await self._request(
            "GET", f"/internal/jobs/{job_id}/events", params={"after": after}
        )

    async def cancel(self, job_id: UUID) -> dict[str, Any]:
        # Forward contract: the worker's cancel endpoint lands with the runtime follow-up.
        return await self._request("POST", f"/internal/jobs/{job_id}/cancel")

    async def session_jobs(self, session_id: UUID) -> list[dict[str, Any]]:
        return await self._request("GET", f"/internal/sessions/{session_id}/jobs")


_dispatch = HttpJobDispatch()


def get_dispatch() -> JobDispatch:
    return _dispatch
