from pathlib import Path

import pytest
from langchain_core.documents import Document

from app.chains.support import (
    EvidenceError,
    labelled_text,
    pages_from_documents,
    read_window,
    resolve_evidence,
    strip_section_labels,
)
from app.parsers.base import detect_sections, looks_like_heading
from app.prompts.profile import profile_messages
from app.retrieval.chunking import ChunkSettings, chunk_documents

TITLE_CASE_CV = (Path(__file__).parent / "fixtures" / "title_case_cv.txt").read_text(
    encoding="utf-8"
)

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


# --- T-062: sections are detected, carried across pages, and labelled for the model -------------


def test_title_case_headings_are_detected() -> None:
    """The fixture's headings are title case — the shape the pre-T-062 rule could not see."""
    labels = [section.label for section in detect_sections(TITLE_CASE_CV)]

    assert {"Experience", "Education", "Skills", "Projects"} <= set(labels)
    # ...and the header at the top of a resume is not a section, nor is a job-title line.
    assert "Alex Example" not in labels
    assert "Backend Engineer" not in labels


def test_the_old_uppercase_only_rule_missed_every_title_case_heading() -> None:
    def old_looks_like_heading(line: str) -> bool:
        candidate = line.strip()
        if not (2 <= len(candidate) <= 80):
            return False
        if candidate[-1] in ".,;:":
            return False
        letters = [char for char in candidate if char.isalpha()]
        if not letters:
            return False
        return sum(1 for char in letters if char.isupper()) / len(letters) >= 0.8

    for heading in ("Experience", "Education", "Skills", "Projects"):
        assert looks_like_heading(heading) is True
        assert old_looks_like_heading(heading) is False, heading


def test_a_heading_on_page_one_labels_a_chunk_on_page_two() -> None:
    """The section does not stop at a page break: it is the document's, not the page's."""
    first = Document(
        page_content="Experience\n\nSenior engineer at Acme.",
        metadata={
            "source": "cv.pdf",
            "mime": "application/pdf",
            "page": 1,
            "char_start": 0,
            "char_end": 32,
        },
    )
    second_text = "Built services in Python."
    second = Document(
        page_content=second_text,
        metadata={
            "source": "cv.pdf",
            "mime": "application/pdf",
            "page": 2,
            "char_start": 34,
            "char_end": 34 + len(second_text),
        },
    )

    chunks = chunk_documents(
        [first, second], settings=ChunkSettings(max_chars=200, overlap_chars=0)
    )

    page_two = [chunk for chunk in chunks if chunk.metadata["page"] == 2]
    assert page_two
    assert {chunk.metadata["section"] for chunk in page_two} == {"Experience"}


def test_the_model_text_carries_the_labels_and_the_body_stays_verbatim() -> None:
    _, full_text = pages_from_documents([_document(TITLE_CASE_CV)])

    labelled = labelled_text(full_text)

    assert "[[section: Experience]]" in labelled
    assert "[[section: Skills]]" in labelled
    # The body is the document's own words: strip the label lines and you are back at the source.
    assert strip_section_labels(labelled) == full_text
    assert "Built the ingestion service with Python, FastAPI and PostgreSQL." in labelled

    # ...and that is exactly what the prompt would be given.
    prompt = profile_messages(labelled)[1].content
    assert "[[section: Experience]]" in prompt
    assert strip_section_labels(prompt) == full_text


def test_labelling_a_window_never_labels_the_part_that_was_not_read() -> None:
    """T-063's cut comes first: the labels describe what the model is given, not the whole file."""
    _, full_text = pages_from_documents([_document(TITLE_CASE_CV)])
    limit = full_text.index("Education")

    window = read_window(full_text, limit)
    labelled = labelled_text(window.text)

    assert window.text == full_text[:limit]
    assert "[[section: Summary]]" in labelled
    assert "[[section: Experience]]" in labelled
    assert "Education" not in labelled  # it was not read, so it is not claimed
    assert strip_section_labels(labelled) == window.text


def test_the_locator_never_searches_the_labels() -> None:
    pages, full_text = pages_from_documents([_document(TITLE_CASE_CV)])

    # The heading itself is document text and locates...
    heading = resolve_evidence("Experience\n\n", pages, full_text)
    assert full_text[heading.char_start : heading.char_end] == "Experience\n\n"
    # ...but the label syntax is not in the document, so it does not.
    assert "[[section:" not in full_text
    with pytest.raises(EvidenceError):
        resolve_evidence("[[section: Experience]]", pages, full_text)
