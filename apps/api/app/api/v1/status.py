from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.services.status import collect_status

router = APIRouter(tags=["status"])


class StatusResponse(BaseModel):
    api: Literal["ok", "down", "unknown"]
    db: Literal["ok", "down", "unknown"]
    redis: Literal["ok", "down", "unknown"]
    ai: Literal["ok", "down", "unknown"]


@router.get("/status", response_model=StatusResponse)
async def status() -> StatusResponse:
    """The state of every service — public, session-free, and always 200 while the api is up."""
    return StatusResponse(**await collect_status())
