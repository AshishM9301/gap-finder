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
    def __init__(
        self,
        base_url: str | None = None,
        timeout: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self._base = (base_url or settings.ai_service_url).rstrip("/")
        self._timeout = timeout or settings.dependency_timeout_seconds
        self._transport = transport

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = await client.request(method, f"{self._base}{path}", **kwargs)
        except Exception as error:
            raise AiUnavailable("The ai service is unavailable.") from error

        if response.status_code == 404:
            raise AiNotFound(self._detail(response, "The job does not exist."))
        if response.status_code == 409:
            raise AiConflict(self._detail(response, "The job is not ready."))
        if response.status_code >= 400:
            raise AiUnavailable("The ai service returned an error.")
        return response.json()

    @staticmethod
    def _detail(response: httpx.Response, fallback: str) -> str:
        """Keep the ai service's own message when it is a short, safe sentence.

        The ai service answers a missing report with *"No result is available yet."* — saying
        "The job does not exist." instead would be a lie the user sees. The message is only
        forwarded when it is a plain, short string, so an upstream error page or an internal
        message can never leak through.
        """
        try:
            payload = response.json()
        except ValueError:
            return fallback
        detail = payload.get("detail") if isinstance(payload, dict) else None
        if isinstance(detail, str) and 0 < len(detail) <= 120 and "\n" not in detail:
            return detail
        return fallback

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
