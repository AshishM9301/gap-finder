"""The `chunks` table (DATA_MODEL §2). Embeddings stay NULL until a provider exists (AD-007b).

The `halfvec(1536)` type is declared with a small UserDefinedType instead of the `pgvector` Python
package: the column is always NULL today, and adding a package for it would be a dependency just to
read nothing. The type compiles to the same SQL.
"""

import uuid
from typing import Any

from sqlalchemy import Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from app.db.models import Base

EMBEDDING_DIMENSIONS = 1536


class HalfVector(UserDefinedType):
    """`halfvec(N)` — pgvector's half-precision vector type (0.7+)."""

    cache_ok = True

    def __init__(self, dimensions: int = EMBEDDING_DIMENSIONS) -> None:
        self.dimensions = dimensions

    def get_col_spec(self, **_: object) -> str:
        return f"halfvec({self.dimensions})"


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("job_id", "document_id", "ordinal", name="uq_chunks_job_document_ordinal"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # Always NULL in v1. Never a candidate for a vector search; see retrieval/store.py.
    embedding: Mapped[Any | None] = mapped_column(HalfVector(), nullable=True)
