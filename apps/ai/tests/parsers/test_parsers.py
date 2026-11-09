import shutil
from pathlib import Path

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
)
from app.parsers.pdf import PdfParser

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

LIMITS = ParserLimits(
    max_bytes=20 * 1024 * 1024,
    max_pages=100,
    ocr_max_pages=20,
    ocr_dpi=150,
    ocr_language="eng",
)


def _blank_pdf(path: Path, pages: int = 1, text: str | None = None) -> None:
    document = pymupdf.open()
    for index in range(pages):
        page = document.new_page()
        if text:
            page.insert_text((72, 100 + index * 20), text, fontsize=12)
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
