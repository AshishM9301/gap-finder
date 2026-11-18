"""Chunk parsed LangChain Documents without losing or duplicating a character.

Chunks are contiguous slices of each page's text, preferring paragraph breaks, then sentence
breaks, then spaces. With `overlap=0` (the v1 default) joining the chunk contents reproduces the
parsed text exactly. The metadata keeps the document map honest: source, mime, page, section and
the **global** character offsets in the parsed text.

The section (T-062) is a property of the **document**, not of a page: the headings are detected once
over the assembled text, so a heading on page 1 labels a chunk on page 2. The detector itself lives
in `app.parsers.base`, next to the text it analyses.
"""

from dataclasses import dataclass

from langchain_core.documents import Document

from app.core.config import get_settings
from app.parsers.base import detect_sections, section_at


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

    # The headings are found once, over the assembled text: the section a chunk is in does not stop
    # at a page break (`_section_for` used to search only within the page, so page 2 lost it).
    joined: list[str] = []
    offsets: list[int] = []
    cursor = 0
    for document in documents:
        if joined:
            cursor += 2  # the "\n\n" join
        offsets.append(cursor)
        joined.append(document.page_content)
        cursor += len(document.page_content)
    sections = detect_sections("\n\n".join(joined))

    for index, document in enumerate(documents):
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
                "section": section_at(sections, offsets[index] + start),
                "char_start": base_offset + start,
                "char_end": base_offset + end,
            }
            chunks.append(Document(page_content=content, metadata=metadata))

    return chunks
