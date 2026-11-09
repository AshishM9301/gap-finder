from langchain_core.documents import Document

from app.retrieval.chunking import ChunkSettings, chunk_documents

TEXT = (
    "SUMMARY\n\n"
    "Python engineer with eight years of experience.\n\n"
    "SKILLS\n\n"
    "PostgreSQL, Redis, FastAPI."
)


def _document(text: str = TEXT, *, char_start: int = 0) -> Document:
    return Document(
        page_content=text,
        metadata={
            "source": "cv.pdf",
            "mime": "application/pdf",
            "page": 1,
            "char_start": char_start,
            "char_end": char_start + len(text),
        },
    )


def _chunks(max_chars: int = 60, overlap: int = 0):
    return chunk_documents(
        [_document()],
        settings=ChunkSettings(max_chars=max_chars, overlap_chars=overlap),
    )


def test_chunks_are_langchain_documents() -> None:
    chunks = _chunks()

    assert chunks
    assert all(isinstance(chunk, Document) for chunk in chunks)


def test_reconstruction_loses_nothing() -> None:
    chunks = _chunks(max_chars=40)

    assert "".join(chunk.page_content for chunk in chunks) == TEXT


def test_every_chunk_respects_the_size_limit() -> None:
    chunks = _chunks(max_chars=40)

    assert all(len(chunk.page_content) <= 40 for chunk in chunks)


def test_metadata_keeps_the_document_map_honest() -> None:
    chunks = _chunks(max_chars=40)

    for chunk in chunks:
        metadata = chunk.metadata
        assert metadata["source"] == "cv.pdf"
        assert metadata["mime"] == "application/pdf"
        assert metadata["page"] == 1
        assert TEXT[metadata["char_start"] : metadata["char_end"]] == chunk.page_content
        assert "section" in metadata


def test_the_section_is_the_nearest_heading() -> None:
    chunks = _chunks(max_chars=20)

    sections = {chunk.metadata["section"] for chunk in chunks}
    assert "SKILLS" in sections or "SUMMARY" in sections


def test_a_paragraph_boundary_is_preferred() -> None:
    chunks = _chunks(max_chars=60)

    assert len(chunks) > 1
    assert chunks[0].page_content.endswith("\n\n")


def test_chunking_is_deterministic() -> None:
    first = [(c.page_content, dict(c.metadata)) for c in _chunks(max_chars=40)]
    second = [(c.page_content, dict(c.metadata)) for c in _chunks(max_chars=40)]

    assert first == second


def test_overlap_means_the_spans_touch() -> None:
    chunks = _chunks(max_chars=40, overlap=10)

    assert len(chunks) > 1
    assert chunks[1].metadata["char_start"] < chunks[0].metadata["char_end"]


def test_whitespace_only_input_produces_no_chunks() -> None:
    assert chunk_documents([_document("   \n\n \n ")]) == []
    assert chunk_documents([]) == []


def test_offsets_are_global_to_the_parsed_text() -> None:
    chunks = chunk_documents(
        [_document(char_start=100)],
        settings=ChunkSettings(max_chars=40, overlap_chars=0),
    )

    for chunk in chunks:
        metadata = chunk.metadata
        assert metadata["char_start"] >= 100
        assert metadata["char_end"] - metadata["char_start"] == len(chunk.page_content)
