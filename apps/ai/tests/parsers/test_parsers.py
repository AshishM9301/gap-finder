import hashlib
import shutil
from dataclasses import asdict
from pathlib import Path

import docx
import pymupdf
import pytest
from langchain_core.documents import Document

from app.parsers import (
    DOCX_MIME,
    PDF_MIME,
    DamagedDocument,
    DocumentTooLarge,
    DocumentTooManyPages,
    ParserLimits,
    ProtectedDocument,
    UnsupportedDocumentType,
    parse_document,
    strip_boilerplate,
)
from app.parsers.base import detect_sections, looks_like_heading
from app.parsers.pdf import PdfParser

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

LIMITS = ParserLimits(
    max_bytes=20 * 1024 * 1024,
    max_pages=100,
    ocr_max_pages=20,
    ocr_dpi=150,
    ocr_language="eng",
)

#: The parsed text of the committed fixtures **before** T-061's boilerplate pass. The pass must be a
#: no-op on a document that has no boilerplate; these hashes are the proof, taken from the parser at
#: commit e6d5aa8 (2026-11-18).
PRE_BOILERPLATE_SHA256 = {
    (
        "sample_text.pdf",
        PDF_MIME,
    ): "a33e0a6155847a33ebb81dad4b4b634477f6b3c4eb5cc7559e2ed4856cd2dc67",
    ("sample.docx", DOCX_MIME): "5ddb52c09e810e12cee2a85c094d2396f091f238b7b6ff74a899a6e4cb6fce3d",
    (
        "sample.txt",
        "text/plain",
    ): "fccb22b1bae66bcc34bf88e840b192c3afec440b311f109d5763177f5b689b58",
}


def _blank_pdf(path: Path, pages: int = 1, text: str | None = None) -> None:
    document = pymupdf.open()
    for index in range(pages):
        page = document.new_page()
        if text:
            page.insert_text((72, 100 + index * 20), text, fontsize=12)
    document.save(path)
    document.close()


def _paged_pdf(
    path: Path,
    *,
    header: list[str],
    pages: list[list[str]],
    footer: list[str],
) -> None:
    """A PDF whose pages carry the same header and footer — the shape a resume export has.

    `{page}` in a footer line is replaced by the 1-based page number, the way "Page N of M" varies.
    """
    document = pymupdf.open()
    for index, body in enumerate(pages):
        page = document.new_page()
        y = 50
        for line in header:
            page.insert_text((72, y), line, fontsize=11)
            y += 16
        y += 12
        for line in body:
            page.insert_text((72, y), line, fontsize=11)
            y += 16
        y = 760
        for line in footer:
            page.insert_text((72, y), line.format(page=index + 1), fontsize=9)
            y += 12
    document.save(path)
    document.close()


def test_a_pdf_returns_documents_with_honest_metadata() -> None:
    result = parse_document(FIXTURES / "sample_text.pdf", PDF_MIME, limits=LIMITS)

    assert result.quality.page_count == 2
    assert result.quality.has_text_layer is True
    assert result.quality.ocr_used is False
    assert result.quality.char_count == len(result.text)
    assert result.quality.is_empty is False
    assert "EXPERIENCE" in result.text
    assert "Python backend engineer" in result.text
    assert result.text.index("EXPERIENCE") < result.text.index("SKILLS")

    for document in result.documents:
        assert isinstance(document, Document)
        assert {"source", "mime", "page", "char_start", "char_end"} <= set(document.metadata)
        start = document.metadata["char_start"]
        end = document.metadata["char_end"]
        assert result.text[start:end] == document.page_content

    assert [document.metadata["page"] for document in result.documents] == [1, 2]


def test_the_parser_implements_the_base_loader_shape() -> None:
    documents = PdfParser(FIXTURES / "sample_text.pdf", mime=PDF_MIME, limits=LIMITS).load()

    assert isinstance(documents, list)
    assert documents
    assert all(isinstance(document, Document) for document in documents)


def test_a_docx_parses_its_paragraphs() -> None:
    result = parse_document(FIXTURES / "sample.docx", DOCX_MIME, limits=LIMITS)

    assert result.quality.has_text_layer is True
    assert "SUMMARY" in result.text
    assert "Data engineer with eight years of experience." in result.text
    assert result.text.index("SUMMARY") < result.text.index("SKILLS")
    assert result.documents[0].metadata["page"] == 1


def test_a_txt_parses_to_its_text() -> None:
    result = parse_document(FIXTURES / "sample.txt", "text/plain", limits=LIMITS)

    assert "Plain text resume" in result.text
    assert result.quality.is_empty is False


def test_a_file_whose_bytes_contradict_the_claimed_type_is_refused() -> None:
    """The parser must not trust the MIME column.

    The row's MIME was sniffed at upload, so this cannot happen in the normal flow — but without
    the check a DOCX claimed as a PDF parses "successfully": PyMuPDF opens a ZIP as a comic-book
    archive and hands back the DOCX's own XML text. The wrong document in an analysis is worse
    than a refusal.
    """
    with pytest.raises(DamagedDocument):
        parse_document(FIXTURES / "sample.docx", PDF_MIME, limits=LIMITS)

    with pytest.raises(DamagedDocument):
        parse_document(FIXTURES / "sample_text.pdf", DOCX_MIME, limits=LIMITS)


def test_dispatch_uses_the_mime_not_the_extension(tmp_path: Path) -> None:
    renamed = tmp_path / "resume.docx"  # a PDF with a misleading name
    shutil.copyfile(FIXTURES / "sample_text.pdf", renamed)

    result = parse_document(renamed, PDF_MIME, limits=LIMITS)
    assert "EXPERIENCE" in result.text

    with pytest.raises(DamagedDocument):
        parse_document(renamed, DOCX_MIME, limits=LIMITS)


def test_an_unknown_type_is_refused_with_a_clear_message() -> None:
    with pytest.raises(UnsupportedDocumentType) as caught:
        parse_document(FIXTURES / "sample_text.pdf", "image/png", limits=LIMITS)

    assert "Unsupported document type: image/png." in str(caught.value)


def test_a_scanned_pdf_is_detected_and_ocrd() -> None:
    result = parse_document(FIXTURES / "sample_scanned.pdf", PDF_MIME, limits=LIMITS)

    # The original PDF has no text layer; the text comes from OCR.
    assert result.quality.has_text_layer is False
    assert result.quality.ocr_used is True
    assert "no_text_layer" in result.quality.warnings
    assert result.quality.is_empty is False
    assert "SCANNED" in result.text.upper()
    assert "SCANNED SAMPLE" in result.text.upper()
    # A scanned page has no line structure to repeat, so the boilerplate pass changes nothing.
    assert result.quality.boilerplate_lines == 0
    assert result.quality.boilerplate_kinds == ()


def test_a_text_bearing_pdf_is_not_ocrd() -> None:
    result = parse_document(FIXTURES / "sample_text.pdf", PDF_MIME, limits=LIMITS)

    assert result.quality.ocr_used is False
    assert "no_text_layer" not in result.quality.warnings


def test_the_quality_flags_are_complete() -> None:
    quality = parse_document(FIXTURES / "sample_text.pdf", PDF_MIME, limits=LIMITS).quality

    assert {
        "has_text_layer",
        "page_count",
        "char_count",
        "is_empty",
        "ocr_used",
        "warnings",
        "boilerplate_lines",
        "boilerplate_kinds",
    } <= set(vars(quality))


def test_a_document_over_the_page_limit_is_refused(tmp_path: Path) -> None:
    pdf = tmp_path / "three.pdf"
    _blank_pdf(pdf, pages=3, text="hello")

    with pytest.raises(DocumentTooManyPages):
        parse_document(pdf, PDF_MIME, limits=ParserLimits(20 * 1024 * 1024, 2, 1, 150, "eng"))


def test_a_document_over_the_size_limit_is_refused() -> None:
    with pytest.raises(DocumentTooLarge):
        parse_document(
            FIXTURES / "sample_text.pdf", PDF_MIME, limits=ParserLimits(10, 100, 1, 150, "eng")
        )


def test_a_password_protected_pdf_is_refused(tmp_path: Path) -> None:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 100), "hidden", fontsize=12)
    protected = tmp_path / "protected.pdf"
    document.save(protected, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret")
    document.close()

    with pytest.raises(ProtectedDocument):
        parse_document(protected, PDF_MIME, limits=LIMITS)


def test_a_damaged_pdf_never_leaks_its_content(tmp_path: Path) -> None:
    damaged = tmp_path / "damaged.pdf"
    damaged.write_bytes(b"%PDF-1.7 distinctive-secret-marker")

    with pytest.raises(DamagedDocument) as caught:
        parse_document(damaged, PDF_MIME, limits=LIMITS)

    assert "distinctive-secret-marker" not in str(caught.value)
    assert str(caught.value) == "The PDF could not be opened."


def test_an_empty_pdf_is_flagged_not_treated_as_text(tmp_path: Path) -> None:
    pdf = tmp_path / "empty.pdf"
    _blank_pdf(pdf, pages=1)

    result = parse_document(pdf, PDF_MIME, limits=LIMITS)

    assert result.quality.is_empty is True
    assert result.quality.has_text_layer is False
    assert result.quality.ocr_used is False
    assert "document_is_empty" in result.quality.warnings


# --- T-061: boilerplate is removed before the offsets exist ------------------------------------


def test_a_repeating_header_and_a_page_footer_are_removed(tmp_path: Path) -> None:
    """The shape of a real resume export: name and title on every page, a URL and "Page N of M"."""
    pdf = tmp_path / "paged.pdf"
    _paged_pdf(
        pdf,
        header=["Alex Example", "Senior Backend Engineer"],
        pages=[
            ["SUMMARY", "Backend engineer with eight years of experience.", "Built ingestion."],
            ["EXPERIENCE", "Designed the warehouse layer.", "Mentored two engineers."],
            ["SKILLS", "Python, SQL, Kubernetes.", "EDUCATION", "BSc Computer Science."],
        ],
        footer=["alex.example.dev", "Page {page} of 3"],
    )

    result = parse_document(pdf, PDF_MIME, limits=LIMITS)

    # The boilerplate is gone from the text the model would see...
    for line in ("Alex Example", "Senior Backend Engineer", "alex.example.dev", "Page 1 of 3"):
        assert line not in result.text, line
    # ...and the content survived, including the section labels at the top of pages 2 and 3.
    for line in (
        "SUMMARY",
        "Built ingestion.",
        "EXPERIENCE",
        "Designed the warehouse layer.",
        "SKILLS",
        "BSc Computer Science.",
    ):
        assert line in result.text, line

    # The page count and the length describe the real document, not the original bytes.
    assert result.quality.page_count == 3
    assert result.quality.char_count == len(result.text)
    assert result.quality.is_empty is False
    assert len(result.documents) == 3

    # The offsets still describe exactly what was handed downstream.
    for document in result.documents:
        start = document.metadata["char_start"]
        end = document.metadata["char_end"]
        assert result.text[start:end] == document.page_content

    # The removal is recorded: how many lines, and why.
    assert result.quality.boilerplate_lines == 12  # 2 header + 2 footer lines on each of 3 pages
    assert result.quality.boilerplate_kinds == (
        "page_number",
        "repeated_footer",
        "repeated_header",
    )
    # ...and it reaches the parsed-text artefact, which serialises the flags with `asdict`.
    recorded = asdict(result.quality)
    assert recorded["boilerplate_lines"] == 12
    assert recorded["boilerplate_kinds"] == (
        "page_number",
        "repeated_footer",
        "repeated_header",
    )


def test_a_section_heading_repeated_across_pages_survives(tmp_path: Path) -> None:
    """A heading that survives a page break is content — removing it poisons section detection."""
    pdf = tmp_path / "headings.pdf"
    _paged_pdf(
        pdf,
        header=["SKILLS"],
        pages=[
            ["Python, SQL, Redis.", "EXPERIENCE", "Built services."],
            ["Kubernetes, Terraform.", "EDUCATION", "BSc Computer Science."],
        ],
        footer=["Page {page} of 2"],
    )

    result = parse_document(pdf, PDF_MIME, limits=LIMITS)

    assert "SKILLS" in result.text
    assert result.quality.boilerplate_lines == 2  # the two page numbers only
    assert result.quality.boilerplate_kinds == ("page_number",)


def test_a_page_number_typed_into_a_docx_is_removed(tmp_path: Path) -> None:
    path = tmp_path / "typed.docx"
    created = docx.Document()
    for line in (
        "SUMMARY",
        "Data engineer with eight years of experience.",
        "Page 1 of 2",
    ):
        created.add_paragraph(line)
    created.save(str(path))

    result = parse_document(path, DOCX_MIME, limits=LIMITS)

    assert "Page 1 of 2" not in result.text
    assert result.text == "SUMMARY\nData engineer with eight years of experience."
    assert result.quality.boilerplate_lines == 1
    assert result.quality.boilerplate_kinds == ("page_number",)


def test_a_document_without_boilerplate_parses_exactly_as_before() -> None:
    """The pass is a no-op when nothing qualifies: same bytes, same offsets, same flags."""
    for (name, mime), expected in PRE_BOILERPLATE_SHA256.items():
        result = parse_document(FIXTURES / name, mime, limits=LIMITS)

        digest = hashlib.sha256(result.text.encode()).hexdigest()
        assert digest == expected, f"{name} no longer parses byte-identically"
        assert result.quality.boilerplate_lines == 0, name
        assert result.quality.boilerplate_kinds == (), name


def test_strip_boilerplate_removes_the_zones_and_keeps_the_headings() -> None:
    pages = [
        "Alex Example\nSenior Backend Engineer\nSUMMARY\nBody one\nPage 1 of 2",
        "Alex Example\nSenior Backend Engineer\nSKILLS\nBody two\nPage 2 of 2",
    ]

    cleaned, report = strip_boilerplate(pages)

    assert "Alex Example" not in cleaned[0]
    assert "Senior Backend Engineer" not in cleaned[1]
    assert "Page 2 of 2" not in cleaned[1]
    assert "SUMMARY" in cleaned[0]
    assert "SKILLS" in cleaned[1]
    assert "Body one" in cleaned[0]
    assert report.lines == 6  # two header lines and one page number on each page
    assert report.kinds == ("page_number", "repeated_header")


def test_strip_boilerplate_touches_no_body_line_that_repeats() -> None:
    """Repetition is only evidence inside the zones; a repeated body line is content."""
    first = ["Title one", "a", "b", "c", "Backend engineer", "d", "e", "f", "g", "h"]
    second = ["Title two", "i", "j", "k", "Backend engineer", "l", "m", "n", "o", "p"]

    cleaned, report = strip_boilerplate(["\n".join(first), "\n".join(second)])

    assert cleaned == ["\n".join(first), "\n".join(second)]
    assert report.lines == 0
    assert report.kinds == ()


def test_strip_boilerplate_is_a_no_op_without_boilerplate() -> None:
    pages = ["Alpha\nBeta", "Gamma\nDelta"]

    cleaned, report = strip_boilerplate(pages)

    assert cleaned == pages
    assert report.lines == 0


def test_strip_boilerplate_does_not_read_a_year_range_as_a_page_number() -> None:
    cleaned, report = strip_boilerplate(["2019/2020\nbody\nmore\nlast\nPage 1 of 1"])

    assert "2019/2020" in cleaned[0]
    assert "Page 1 of 1" not in cleaned[0]
    assert report.kinds == ("page_number",)


def test_strip_boilerplate_with_zero_zones_changes_nothing() -> None:
    pages = ["Alex\nPage 1 of 2\nbody"]

    cleaned, report = strip_boilerplate(pages, header_lines=0, footer_lines=0)

    assert cleaned == pages
    assert report.lines == 0
    assert report.kinds == ()


# --- T-062: sections are detected on the page map ----------------------------------------------


def test_each_page_carries_the_section_it_opens_in() -> None:
    result = parse_document(FIXTURES / "sample_text.pdf", PDF_MIME, limits=LIMITS)

    sections = [document.metadata["section"] for document in result.documents]
    assert sections == ["EXPERIENCE", "SKILLS"]


def test_a_heading_is_a_short_line_in_heading_case() -> None:
    assert looks_like_heading("EXPERIENCE")
    assert looks_like_heading("Experience")
    assert looks_like_heading("Work Experience")
    assert looks_like_heading("Education & Training")
    assert looks_like_heading("Skills:")

    # Not headings: a sentence, a list, a comma list, a date, a contact line, a long line.
    assert not looks_like_heading("Built services in Python.")
    assert not looks_like_heading("- a bullet")
    assert not looks_like_heading("Python, SQL, Kubernetes")
    assert not looks_like_heading("Jan 2021 - Present")
    assert not looks_like_heading("alex@example.dev")
    assert not looks_like_heading("x" * 80)


def test_a_wrapped_line_is_not_a_heading() -> None:
    """A PDF wraps a sentence: the word at the start of the next line is not a heading."""
    text = "Designed the platform and worked\nKubernetes and Terraform in production."

    assert detect_sections(text) == []


def test_two_heading_like_lines_are_a_heading_and_its_content() -> None:
    """`EXPERIENCE` then a job title: the title is content, not a second section (T-047's trap)."""
    labels = [section.label for section in detect_sections("EXPERIENCE\nSenior Backend Engineer")]

    assert labels == ["EXPERIENCE"]


def test_the_first_line_of_a_resume_is_not_a_section() -> None:
    text = "Alex Example\nBackend Engineer\n\nSummary\n\nEight years of experience."

    assert [section.label for section in detect_sections(text)] == ["Summary"]
