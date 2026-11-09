"""Retrieval machinery. Embeddings are off in v1 (AD-007b): nothing here calls a provider."""

from app.retrieval.chunking import ChunkSettings, chunk_documents
from app.retrieval.store import (
    EmbeddingsNotConfigured,
    search_chunks,
    store_chunks,
    vector_search,
)

__all__ = [
    "ChunkSettings",
    "EmbeddingsNotConfigured",
    "chunk_documents",
    "search_chunks",
    "store_chunks",
    "vector_search",
]
