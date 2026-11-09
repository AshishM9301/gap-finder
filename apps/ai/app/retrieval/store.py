"""Chunk storage + search. Keyword only in v1; the vector path is one function (vector_search)."""

import uuid
from collections.abc import Sequence

from langchain_core.documents import Document
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.retrieval.models import Chunk


class EmbeddingsNotConfigured(RuntimeError):
    """AD-007b: no embedding provider exists in v1 — nothing may be embedded or vector-searched."""


async def store_chunks(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    document_id: uuid.UUID,
    chunks: list[Document],
) -> int:
    """Insert the chunks in order. `embedding` is explicitly NULL; nothing is embedded."""
    for ordinal, chunk in enumerate(chunks):
        db.add(
            Chunk(
                id=uuid.uuid4(),
                job_id=job_id,
                document_id=document_id,
                ordinal=ordinal,
                content=chunk.page_content,
                meta=dict(chunk.metadata),
                embedding=None,
            )
        )

    if chunks:
        await db.commit()
    return len(chunks)


def _to_document(row: Chunk) -> Document:
    metadata = dict(row.meta or {})
    metadata.update({"chunk_id": str(row.id), "ordinal": row.ordinal})
    return Document(page_content=row.content, metadata=metadata)


async def search_chunks(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    query: str,
    limit: int = 5,
) -> list[Document]:
    """Keyword/alias search — the whole retrieval path while embeddings are off."""
    text_query = query.strip()
    if not text_query:
        return []

    escaped = text_query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = await db.scalars(
        select(Chunk)
        .where(
            Chunk.job_id == job_id,
            Chunk.content.ilike(f"%{escaped}%", escape="\\"),
        )
        .order_by(Chunk.ordinal)
        .limit(limit)
    )
    return [_to_document(row) for row in rows]


async def vector_search(
    db: AsyncSession,
    *,
    job_id: uuid.UUID,
    embedding: Sequence[float],
    limit: int = 5,
) -> list[Document]:
    """The vector path. When an embedding provider exists, **this is the only function to change.**

    It already carries the pgvector rules: filter by `job_id`, exclude NULL embeddings, use the
    bare `ORDER BY embedding <=> …` form the planner needs, and set
    `hnsw.iterative_scan = strict_order` because every query is filtered. Today the provider is
    absent, so it refuses (AD-007b) instead of embedding anything.
    """
    if not get_settings().ai_embedding_model:
        raise EmbeddingsNotConfigured("Embeddings are not configured (AD-007b).")
    if not embedding:
        raise ValueError("embedding must not be empty")

    await db.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))

    literal = "[" + ",".join(f"{float(value):.6f}" for value in embedding) + "]"
    rows = await db.execute(
        text(
            "SELECT id, content, meta, ordinal FROM chunks "
            "WHERE job_id = :job_id AND embedding IS NOT NULL "
            "ORDER BY embedding <=> CAST(:embedding AS halfvec) LIMIT :limit"
        ),
        {"job_id": str(job_id), "embedding": literal, "limit": limit},
    )

    documents: list[Document] = []
    for row in rows:
        metadata = dict(row.meta or {})
        metadata.update({"chunk_id": str(row.id), "ordinal": row.ordinal})
        documents.append(Document(page_content=row.content, metadata=metadata))
    return documents
