from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class DocumentMetadata(BaseModel):
    id: UUID
    kind: Literal["resume", "jd", "doc"]
    filename: str
    mime: str
    size_bytes: int
    sha256: str


class DocumentDeleted(BaseModel):
    deleted: bool
