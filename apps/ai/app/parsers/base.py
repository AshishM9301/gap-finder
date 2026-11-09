"""Parser contract: one text-bearing `Document` per page, plus quality flags.

The metadata is the document's map: `source`, `mime`, `page` (1-based) and the character offsets
(`char_start` inclusive, `char_end` exclusive) in the assembled text. The assembled text joins page
texts with a blank line (`"\\n\\n"`); offsets refer to that string. `ParseResult.text` is exactly
that string, so a claim's offsets point at real characters.
"""

from dataclasses import dataclass
from pathlib import Path

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

from app.core.config import get_settings


class ParserError(Exception):
    """Base for user-safe parser failures. Messages never contain document text."""


class UnsupportedDocumentType(ParserError):
    pass


class DocumentTooLarge(ParserError):
    pass


class DocumentTooManyPages(ParserError):
    pass


class ProtectedDocument(ParserError):
    pass


class DamagedDocument(ParserError):
    pass


@dataclass(frozen=True)
class ParserLimits:
    max_bytes: int
    max_pages: int
    ocr_max_pages: int
    ocr_dpi: int
    ocr_language: str
    ocr_enabled: bool = True

    @classmethod
    def from_settings(cls) -> "ParserLimits":
        settings = get_settings()
        return cls(
            max_bytes=settings.parser_max_bytes,
            max_pages=settings.parser_max_pages,
            ocr_max_pages=settings.parser_ocr_max_pages,
            ocr_dpi=settings.parser_ocr_dpi,
            ocr_language=settings.parser_ocr_language,
        )


@dataclass(frozen=True)
class QualityFlags:
    has_text_layer: bool
    page_count: int
    char_count: int
    is_empty: bool
    ocr_used: bool
    warnings: tuple[str, ...] = ()


def check_magic(path: Path, prefix: bytes, expected: str) -> None:
    """Refuse a file whose bytes do not match the type it is being parsed as.

    The MIME in the `documents` row was sniffed at upload time, so this cannot fire in the normal
    flow — but the parser must not *trust* a database column. Without it, a DOCX claimed as a PDF
    parses "successfully": PyMuPDF opens a ZIP as a comic-book archive and hands back the DOCX's
    own XML text, silently. The wrong document in an analysis is worse than a refusal.
    """
    try:
        with path.open("rb") as handle:
            lead = handle.read(max(len(prefix), 5))
    except OSError:
        raise DamagedDocument("The document could not be read.") from None
    if not lead.startswith(prefix):
        raise DamagedDocument(f"The document is not {expected}.")


@dataclass(frozen=True)
class ParseResult:
    documents: list[Document]
    text: str
    quality: QualityFlags
    mime: str


class BaseParser(BaseLoader):
    """The LangChain loader contract (`load()` -> `list[Document]`) plus `parse()` for the flags."""

    def __init__(
        self,
        path: str | Path,
        *,
        mime: str,
        source: str | None = None,
        limits: ParserLimits | None = None,
    ) -> None:
        self.path = Path(path)
        self.mime = mime
        self.source = source or self.path.name
        self.limits = limits or ParserLimits.from_settings()

    def parse(self) -> ParseResult:
        raise NotImplementedError

    def load(self) -> list[Document]:
        return self.parse().documents


def page_documents(
    page_texts: list[str],
    *,
    source: str,
    mime: str,
) -> tuple[list[Document], str]:
    """Build one Document per page and the assembled text (pages joined by a blank line)."""
    documents: list[Document] = []
    parts: list[str] = []
    cursor = 0

    for index, page_text in enumerate(page_texts):
        if index:
            parts.append("\n\n")
            cursor += 2
        start = cursor
        parts.append(page_text)
        cursor += len(page_text)
        documents.append(
            Document(
                page_content=page_text,
                metadata={
                    "source": source,
                    "mime": mime,
                    "page": index + 1,
                    "char_start": start,
                    "char_end": cursor,
                },
            )
        )

    return documents, "".join(parts)
