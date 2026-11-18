"""Parser contract: one text-bearing `Document` per page, plus quality flags.

The metadata is the document's map: `source`, `mime`, `page` (1-based) and the character offsets
(`char_start` inclusive, `char_end` exclusive) in the assembled text. The assembled text joins page
texts with a blank line (`"\\n\\n"`); offsets refer to that string. `ParseResult.text` is exactly
that string, so a claim's offsets point at real characters.

Boilerplate (a repeating header, a "Page 3 of 7" footer) is removed **per page, before** the
offsets exist, so the map always describes the text that was actually handed to the model.

The same module finds the document's **sections** (T-062): a heading is a short line in heading case
that does not continue the line above it. The label is attached to each page's metadata, and the
chains render a labelled copy for the model while the quote locator keeps the verbatim text.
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


# --- sections (T-062) --------------------------------------------------------------------------

#: A heading is short. A whole sentence is not a heading, and neither is a paragraph's first line.
_HEADING_MAX_CHARS = 60
_HEADING_MAX_WORDS = 6

#: Words a title-case heading may leave lowercase ("Education and Training", "Skills for Work").
_CONNECTORS = frozenset(
    {"a", "an", "and", "at", "by", "for", "in", "of", "on", "the", "to", "with", "&"}
)

#: A line that starts with one of these is a list item, never a heading.
_LIST_MARKS = "-*•·–—"


@dataclass(frozen=True)
class Section:
    """A detected heading: the line as written (minus a trailing colon) and where it starts."""

    label: str
    start: int


def _is_upper_case(text: str) -> bool:
    letters = [character for character in text if character.isalpha()]
    if not letters:
        return False
    return sum(1 for character in letters if character.isupper()) / len(letters) >= 0.8


def _is_title_case(text: str) -> bool:
    """Every word starts with a capital, except the short connectors a heading keeps lowercase."""
    words = text.split()
    if not words:
        return False
    for word in words:
        core = word.strip("\"'()[]{}")
        if not core:
            continue
        if core.lower() in _CONNECTORS:
            continue
        if not core[0].isalpha():
            return False
        if not core[0].isupper():
            return False
    return True


def looks_like_heading(line: str) -> bool:
    """Is this line shaped like a section heading?

    Structural on purpose — the vocabulary of CV headings is open-ended, so this checks **shape**,
    not words:

    * short (at most `_HEADING_MAX_CHARS` characters and `_HEADING_MAX_WORDS` words);
    * **heading case**: all caps (`EXPERIENCE`) **or title case** (`Experience`). The pre-T-062 rule
      was the first only, which is why a title-case resume produced no sections at all;
    * not a sentence, a list item, a date, a URL, an e-mail or a comma list.

    A false positive costs one misleading label; a missed heading leaves the model inferring, which
    is the failure this exists to stop. The rules lean towards detecting.
    """
    candidate = line.strip()
    if len(candidate) < 2 or len(candidate) > _HEADING_MAX_CHARS:
        return False
    if candidate.endswith((".", ",", ";", "!", "?")):
        return False
    if candidate[0] in _LIST_MARKS:
        return False
    if candidate.endswith(":"):
        candidate = candidate[:-1].rstrip()
    if not candidate or ":" in candidate or "@" in candidate or "://" in candidate:
        return False
    if len(candidate.split()) > _HEADING_MAX_WORDS:
        return False

    upper = _is_upper_case(candidate)
    # A comma list ("Python, SQL, Kubernetes") is a body line; an all-caps one may be a heading
    # ("EDUCATION, CERTIFICATIONS"). A bare year ("Jan 2021 - Present") is a date, not a heading.
    if "," in candidate and not upper:
        return False
    if not upper and re.search(r"\d{4}", candidate):
        return False
    return upper or _is_title_case(candidate)


def _ends_a_thought(line: str) -> bool:
    stripped = line.rstrip()
    return not stripped or stripped[-1] in ".:;!?"


def detect_sections(text: str) -> list[Section]:
    """Every heading in `text`, in order, with the offset its line starts at.

    Two sequence rules make the shape rules usable on a PDF text layer, which wraps sentences
    without a blank line between them:

    * a heading does not **continue** the line above it — the line above is blank or ends a
      thought (`.` `:` `;` `!` `?`), so a wrapped word at the start of a line is not a heading;
    * two heading-like lines in a row are a heading and its **first content line** ("EXPERIENCE"
      then a job title), so only the first is a heading.
    """
    lines = text.split("\n")
    starts: list[int] = []
    cursor = 0
    for line in lines:
        starts.append(cursor)
        cursor += len(line) + 1

    sections: list[Section] = []
    for index, line in enumerate(lines):
        if not looks_like_heading(line):
            continue
        if index == 0 and not (_is_upper_case(line) or len(line.split()) == 1):
            # The first line of a resume is the candidate's name and title, not a section. A real
            # heading there is a single word ("Experience") or all caps.
            continue
        if index and not _ends_a_thought(lines[index - 1]):
            continue
        if index and looks_like_heading(lines[index - 1]):
            continue
        if not any(later.strip() for later in lines[index + 1 :]):
            continue  # a heading needs a body; a trailing label names nothing
        sections.append(Section(label=line.strip().rstrip(":").strip(), start=starts[index]))
    return sections


def section_at(sections: list[Section], position: int) -> str:
    """The label of the last heading at or before `position` — `""` before the first one."""
    label = ""
    for section in sections:
        if section.start > position:
            break
        label = section.label
    return label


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
    """Build one Document per page and the assembled text (pages joined by a blank line).

    Each page's metadata also carries the **section** it opens in (T-062): `""` until the first
    heading, then the heading that precedes the page's first character. A page that starts
    mid-section therefore says which section it is in, and a page that starts on a heading names it.
    """
    documents: list[Document] = []
    parts: list[str] = []
    starts: list[int] = []
    cursor = 0

    for index, page_text in enumerate(page_texts):
        if index:
            parts.append("\n\n")
            cursor += 2
        starts.append(cursor)
        parts.append(page_text)
        cursor += len(page_text)
        documents.append(
            Document(
                page_content=page_text,
                metadata={
                    "source": source,
                    "mime": mime,
                    "page": index + 1,
                    "char_start": starts[-1],
                    "char_end": cursor,
                },
            )
        )

    text = "".join(parts)
    sections = detect_sections(text)
    for document, start in zip(documents, starts, strict=True):
        document.metadata["section"] = section_at(sections, start)

    return documents, text
