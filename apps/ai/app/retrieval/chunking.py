"""Chunk parsed LangChain Documents without losing or duplicating a character.

Chunks are contiguous slices of each page's text, preferring paragraph breaks, then sentence
breaks, then spaces. With `overlap=0` (the v1 default) joining the chunk contents reproduces the
parsed text exactly. The metadata keeps the document map honest: source, mime, page, section and
the **global** character offsets in the parsed text.
"""

from dataclasses import dataclass

from langchain_core.documents import Document

from app.core.config import get_settings


@dataclass(frozen=True)
class ChunkSettings:
    max_chars: int
    overlap_chars: int

    @classmethod
    def from_settings(cls) -> "ChunkSettings":
        settings = get_settings()
        return cls(
            max_chars=max(1, settings.chunk_max_chars),
            overlap_chars=max(0, settings.chunk_overlap_chars),
        )


def _looks_like_heading(line: str) -> bool:
    candidate = line.strip()
    if not (2 <= len(candidate) <= 80):
        return False
    if candidate[-1] in ".,;:":
        return False
    letters = [char for char in candidate if char.isalpha()]
    if not letters:
        return False
    uppercase = sum(1 for char in letters if char.isupper())
    return uppercase / len(letters) >= 0.8


def _section_for(text: str, position: int) -> str:
    """The nearest preceding heading-looking line, or ""."""
    for line in reversed(text[:position].splitlines()):
        if _looks_like_heading(line):
            return line.strip()
    return ""


def _boundary(text: str, start: int, end: int, max_chars: int) -> int | None:
    """Choose a break point inside (start, end], preferring paragraph boundaries."""
    floor = start + int(max_chars * 0.5)

    index = text.rfind("\n\n", floor, end)
    if index != -1:
        return index + 2

    for token in (". ", "!\n", "?\n"):
        index = text.rfind(token, floor, end)
        if index != -1:
            return index + len(token)

    index = text.rfind(" ", floor, end)
    if index != -1:
        return index + 1
    return None


def _spans(text: str, *, max_chars: int, overlap: int) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    length = len(text)
    start = 0

    while start < length:
        end = min(start + max_chars, length)
        if end < length:
            boundary = _boundary(text, start, end, max_chars)
            if boundary is not None and boundary > start:
                end = boundary

        spans.append((start, end))
        if end >= length:
            break

        next_start = max(end - overlap, start + 1) if overlap else end
        start = next_start

    return spans


def chunk_documents(
    documents: list[Document],
    *,
    settings: ChunkSettings | None = None,
) -> list[Document]:
    """Split per-page Documents into smaller Documents, keeping the page/bookkeeping metadata."""
    chunk_settings = settings or ChunkSettings.from_settings()
    chunks: list[Document] = []

    for document in documents:
        text = document.page_content
        if not text.strip():
            continue

        base_offset = int(document.metadata.get("char_start", 0) or 0)

        for start, end in _spans(
            text,
            max_chars=chunk_settings.max_chars,
            overlap=chunk_settings.overlap_chars,
        ):
            content = text[start:end]
            if not content.strip():
                # Whitespace-only slices are not useful chunks; the reconstruction test is
                # "modulo whitespace" for exactly this reason.
                continue

            metadata = {
                **document.metadata,
                "section": _section_for(text, start),
                "char_start": base_offset + start,
                "char_end": base_offset + end,
            }
            chunks.append(Document(page_content=content, metadata=metadata))

    return chunks
