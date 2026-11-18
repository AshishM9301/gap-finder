"""Parser contract: one text-bearing `Document` per page, plus quality flags.

The metadata is the document's map: `source`, `mime`, `page` (1-based) and the character offsets
(`char_start` inclusive, `char_end` exclusive) in the assembled text. The assembled text joins page
texts with a blank line (`"\\n\\n"`); offsets refer to that string. `ParseResult.text` is exactly
that string, so a claim's offsets point at real characters.

Boilerplate (a repeating header, a "Page 3 of 7" footer) is removed **per page, before** the
offsets exist, so the map always describes the text that was actually handed to the model.
"""

import re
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
    #: How many non-empty lines at the top and bottom of each page are checked for boilerplate.
    #: 0 on both disables boilerplate removal entirely — the pre-T-061 behaviour, byte for byte.
    boilerplate_header_lines: int = 3
    boilerplate_footer_lines: int = 3

    @classmethod
    def from_settings(cls) -> "ParserLimits":
        settings = get_settings()
        return cls(
            max_bytes=settings.parser_max_bytes,
            max_pages=settings.parser_max_pages,
            ocr_max_pages=settings.parser_ocr_max_pages,
            ocr_dpi=settings.parser_ocr_dpi,
            ocr_language=settings.parser_ocr_language,
            boilerplate_header_lines=settings.parser_boilerplate_header_lines,
            boilerplate_footer_lines=settings.parser_boilerplate_footer_lines,
        )


@dataclass(frozen=True)
class QualityFlags:
    has_text_layer: bool
    page_count: int
    char_count: int
    is_empty: bool
    ocr_used: bool
    warnings: tuple[str, ...] = ()
    #: T-061: what the parser removed as boilerplate, and how many lines. `0` / `()` means nothing
    #: was removed — the common case, and the one a regression test pins.
    boilerplate_lines: int = 0
    boilerplate_kinds: tuple[str, ...] = ()


@dataclass(frozen=True)
class Boilerplate:
    """The record of one `strip_boilerplate` pass: how many lines went, and of what kind."""

    lines: int = 0
    kinds: tuple[str, ...] = ()


#: A page number in any of the shapes a footer or a header actually uses. Narrow on purpose: the
#: numbers are **one to three digits**, so a year range (`2019/2020`) is never mistaken for a page
#: count, and the whole line must be the number — never a line that merely contains one.
_PAGE_NUMBER_PATTERNS = (
    re.compile(r"^page\s+\d{1,3}(\s*(?:of|/)\s*\d{1,3})?$", re.IGNORECASE),
    re.compile(r"^p\.?\s*\d{1,3}(\s*(?:of|/)\s*\d{1,3})?$", re.IGNORECASE),
    re.compile(r"^\d{1,3}\s*(?:of|/)\s*\d{1,3}$"),
    re.compile(r"^[-–—]\s*\d{1,3}\s*[-–—]$"),
)

#: Section labels, normalised. A repeated line that **is** one of these is never boilerplate: a
#: heading that survives a page break is content, and removing it would poison section detection
#: (T-062). The list is the vocabulary the section detector will use, kept small and explicit.
_SECTION_LABELS = frozenset(
    {
        "about",
        "about me",
        "achievements",
        "awards",
        "certificates",
        "certifications",
        "contact",
        "contact details",
        "core skills",
        "courses",
        "education",
        "employment",
        "employment history",
        "experience",
        "honors",
        "honours",
        "interests",
        "languages",
        "licenses",
        "licences",
        "personal projects",
        "profile",
        "professional experience",
        "professional summary",
        "projects",
        "publications",
        "references",
        "skills",
        "summary",
        "technical skills",
        "technologies",
        "training",
        "work experience",
    }
)

_TRAILING_LABEL_PUNCTUATION = " \t:.-—–"


def _normalise_line(line: str) -> str:
    """Whitespace-collapsed, case-folded — the key two occurrences of the same line share."""
    return " ".join(line.split()).casefold()


def _is_page_number(line: str) -> bool:
    text = _normalise_line(line)
    return any(pattern.match(text) for pattern in _PAGE_NUMBER_PATTERNS)


def _is_section_label(line: str) -> bool:
    return _normalise_line(line).strip(_TRAILING_LABEL_PUNCTUATION) in _SECTION_LABELS


def strip_boilerplate(
    page_texts: list[str],
    *,
    header_lines: int = 3,
    footer_lines: int = 3,
) -> tuple[list[str], Boilerplate]:
    """Remove a page's header and footer boilerplate, **in place per page, before offsets exist**.

    Two rules, both deterministic and narrow:

    1. **a page-number line** (`Page 3 of 7`, `3/7`, `- 3 -`, `p. 3`) in the top or bottom zone;
    2. **a line that repeats across pages in the same zone** — the same normalised text in the
       header zone of at least two pages (or the footer zone). That is the candidate's name and
       title on every page.

    Only the first `header_lines` and last `footer_lines` **non-empty** lines of a page are
    considered. A line in the body is never touched, and a repeated line that is a **section
    label** (`SKILLS`, `EDUCATION`) is kept even in a zone: a heading that survives a page break is
    content, not boilerplate. When nothing qualifies, the text is returned unchanged — the caller's
    bytes and offsets are identical to the pre-T-061 parser.
    """
    if header_lines <= 0 and footer_lines <= 0:
        return list(page_texts), Boilerplate()

    zones: list[tuple[set[int], set[int]]] = []
    header_pages: dict[str, set[int]] = {}
    footer_pages: dict[str, set[int]] = {}

    for page_index, text in enumerate(page_texts):
        lines = text.split("\n")
        non_empty = [index for index, line in enumerate(lines) if line.strip()]
        header = set(non_empty[:header_lines]) if header_lines > 0 else set()
        footer = set(non_empty[-footer_lines:]) if footer_lines > 0 else set()
        zones.append((header, footer))
        for index in header:
            header_pages.setdefault(_normalise_line(lines[index]), set()).add(page_index)
        for index in footer:
            footer_pages.setdefault(_normalise_line(lines[index]), set()).add(page_index)

    removed = 0
    kinds: set[str] = set()
    cleaned: list[str] = []

    for page_index, text in enumerate(page_texts):
        lines = text.split("\n")
        header, footer = zones[page_index]
        drop: set[int] = set()
        for index in header | footer:
            line = lines[index]
            key = _normalise_line(line)
            if not key:
                continue
            if _is_page_number(line):
                drop.add(index)
                kinds.add("page_number")
                continue
            if _is_section_label(line):
                continue
            if index in header and len(header_pages.get(key, ())) >= 2:
                drop.add(index)
                kinds.add("repeated_header")
            elif index in footer and len(footer_pages.get(key, ())) >= 2:
                drop.add(index)
                kinds.add("repeated_footer")
        if not drop:
            cleaned.append(text)
            continue
        removed += len(drop)
        cleaned.append("\n".join(line for index, line in enumerate(lines) if index not in drop))

    return cleaned, Boilerplate(lines=removed, kinds=tuple(sorted(kinds)))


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
