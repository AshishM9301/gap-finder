from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    db: Literal["ok"]
    redis: Literal["ok"]


class ReadyResponse(BaseModel):
    status: Literal["ready"]
    db: Literal["ok"]
    redis: Literal["ok"]
