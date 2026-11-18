"""Dispatch on the sniffed MIME type from the `documents` row — never on the filename."""

from pathlib import Path

from app.parsers.base import (
    BaseParser,
    Boilerplate,
    DamagedDocument,
    DocumentTooLarge,
    DocumentTooManyPages,
    ParserError,
    ParseResult,
    ParserLimits,
    ProtectedDocument,
    QualityFlags,
    UnsupportedDocumentType,
    strip_boilerplate,
)
from app.parsers.docx import DocxParser
from app.parsers.pdf import PdfParser
from app.parsers.plain import PlainTextParser

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TEXT_MIMES = frozenset({"text/plain", "text/markdown"})

__all__ = [
    "BaseParser",
    "Boilerplate",
    "DamagedDocument",
    "DocumentTooLarge",
    "DocumentTooManyPages",
    "ParseResult",
    "ParserError",
    "ParserLimits",
    "ProtectedDocument",
    "QualityFlags",
    "UnsupportedDocumentType",
    "parse_document",
    "strip_boilerplate",
]


def parse_document(
    path: str | Path,
    mime: str,
    *,
    source: str | None = None,
    limits: ParserLimits | None = None,
) -> ParseResult:
    """Parse a stored file. `mime` is the sniffed type from the database, not the extension."""
    limits = limits or ParserLimits.from_settings()
    stored = Path(path)

    normalized = (mime or "").split(";")[0].strip().lower()

    try:
        size = stored.stat().st_size
    except OSError:
        raise DamagedDocument("The document could not be read.") from None

    if size > limits.max_bytes:
        megabytes = limits.max_bytes // (1024 * 1024)
        raise DocumentTooLarge(f"The document is larger than {megabytes} MB.")

    if normalized == PDF_MIME:
        parser = PdfParser(stored, mime=normalized, source=source, limits=limits)
    elif normalized == DOCX_MIME:
        parser = DocxParser(stored, mime=normalized, source=source, limits=limits)
    elif normalized in TEXT_MIMES:
        parser = PlainTextParser(stored, mime=normalized, source=source, limits=limits)
    else:
        raise UnsupportedDocumentType(f"Unsupported document type: {normalized or 'unknown'}.")

    return parser.parse()
