from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class SessionCreated(BaseModel):
    id: UUID
    created_at: datetime
    delete_after: datetime


class SessionState(BaseModel):
    id: UUID
    created_at: datetime
    last_seen_at: datetime
    delete_after: datetime
    status: Literal["active", "deleting", "deleted"]
    document_count: int


class SessionDeleted(BaseModel):
    deleted: bool
    documents_deleted: int
