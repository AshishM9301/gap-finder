import uuid

import pytest
from langchain_core.documents import Document
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.retrieval.chunking import ChunkSettings, chunk_documents
from app.retrieval.models import Chunk
from app.retrieval.store import (
    EmbeddingsNotConfigured,
    search_chunks,
    store_chunks,
    vector_search,
)

TEXT = (
    "SUMMARY\n\n"
    "Python engineer with eight years of experience.\n\n"
    "SKILLS\n\n"
    "PostgreSQL, Redis, FastAPI."
)


def _chunks():
    document = Document(
        page_content=TEXT,
        metadata={
            "source": "cv.pdf",
            "mime": "application/pdf",
            "page": 1,
            "char_start": 0,
            "char_end": len(TEXT),
        },
    )
    return chunk_documents(
        [document],
        settings=ChunkSettings(max_chars=40, overlap_chars=0),
    )


async def test_store_writes_ordered_chunks_and_never_embeds(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    chunks = _chunks()
    document_id = uuid.uuid4()

    written = await store_chunks(db, job_id=job_id, document_id=document_id, chunks=chunks)

    assert written == len(chunks)
    rows = list(
        await db.scalars(select(Chunk).where(Chunk.job_id == job_id).order_by(Chunk.ordinal))
    )
    assert [row.ordinal for row in rows] == list(range(len(chunks)))
    assert all(row.embedding is None for row in rows)

    embedded = await db.scalar(
        select(func.count())
        .select_from(Chunk)
        .where(Chunk.job_id == job_id, Chunk.embedding.is_not(None))
    )
    assert embedded == 0


async def test_keyword_search_reads_back_with_metadata(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    chunks = _chunks()
    await store_chunks(db, job_id=job_id, document_id=uuid.uuid4(), chunks=chunks)

    results = await search_chunks(db, job_id=job_id, query="PostgreSQL")

    assert results
    assert "PostgreSQL" in results[0].page_content
    metadata = results[0].metadata
    assert metadata["source"] == "cv.pdf"
    assert metadata["page"] == 1
    assert "section" in metadata
    assert "chunk_id" in metadata
    assert isinstance(metadata["ordinal"], int)


async def test_search_is_scoped_to_the_job(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    await store_chunks(db, job_id=job_id, document_id=uuid.uuid4(), chunks=_chunks())

    other_job = uuid.uuid4()
    assert await search_chunks(db, job_id=other_job, query="PostgreSQL") == []


async def test_vector_search_refuses_while_embeddings_are_off(
    db: AsyncSession, job_id: uuid.UUID, migrated_schema: None
) -> None:
    with pytest.raises(EmbeddingsNotConfigured):
        await vector_search(db, job_id=job_id, embedding=[0.1] * 1536)


async def test_the_table_matches_the_data_model_and_has_no_hnsw_index(
    db: AsyncSession, migrated_schema: None
) -> None:
    columns = await db.execute(
        text(
            "select column_name, is_nullable from information_schema.columns "
            "where table_name = 'chunks'"
        )
    )
    found = {row.column_name: row.is_nullable for row in columns}
    assert set(found) == {
        "id",
        "job_id",
        "document_id",
        "ordinal",
        "content",
        "meta",
        "embedding",
    }
    assert found["embedding"] == "YES"

    hnsw = await db.scalar(
        text(
            "select count(*) from pg_indexes where tablename = 'chunks' and indexdef ilike '%hnsw%'"
        )
    )
    assert hnsw == 0
