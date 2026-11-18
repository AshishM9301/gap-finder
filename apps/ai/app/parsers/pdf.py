"""PDF parsing with PyMuPDF and a local Tesseract OCR fallback for image-only documents."""

import pymupdf

from app.parsers.base import (
    BaseParser,
    DamagedDocument,
    DocumentTooManyPages,
    ParseResult,
    ProtectedDocument,
    QualityFlags,
    check_magic,
    page_documents,
    strip_boilerplate,
)


class PdfParser(BaseParser):
    def parse(self) -> ParseResult:
        check_magic(self.path, b"%PDF", "a PDF")
        try:
            document = pymupdf.open(self.path)
        except Exception:
            raise DamagedDocument("The PDF could not be opened.") from None

        try:
            if document.needs_pass or document.is_encrypted:
                raise ProtectedDocument("The PDF is password-protected.")

            page_count = document.page_count
            if page_count > self.limits.max_pages:
                raise DocumentTooManyPages(f"The PDF has more than {self.limits.max_pages} pages.")

            page_texts = [page.get_text("text") for page in document]
            warnings: list[str] = []
            text_layer_present = any(text.strip() for text in page_texts)
            has_text = text_layer_present
            ocr_used = False

            if not has_text and self._looks_scanned(document):
                warnings.append("no_text_layer")
                if self.limits.ocr_enabled:
                    page_texts, ocr_used, ocr_warnings = self._ocr(document)
                    warnings.extend(ocr_warnings)
                    has_text = any(text.strip() for text in page_texts)
            elif not has_text:
                warnings.append("no_text_found")

            # Before the offsets exist: the assembled text must be the text the model is given, so
            # a header or a page number is removed here, not after `page_documents` has measured it.
            page_texts, boilerplate = strip_boilerplate(
                page_texts,
                header_lines=self.limits.boilerplate_header_lines,
                footer_lines=self.limits.boilerplate_footer_lines,
            )

            documents, text = page_documents(page_texts, source=self.source, mime=self.mime)
            is_empty = not text.strip()
            if is_empty and "document_is_empty" not in warnings:
                warnings.append("document_is_empty")

            quality = QualityFlags(
                has_text_layer=text_layer_present,
                page_count=page_count,
                char_count=len(text),
                is_empty=is_empty,
                ocr_used=ocr_used,
                warnings=tuple(dict.fromkeys(warnings)),
                boilerplate_lines=boilerplate.lines,
                boilerplate_kinds=boilerplate.kinds,
            )
            return ParseResult(documents=documents, text=text, quality=quality, mime=self.mime)
        finally:
            document.close()

    @staticmethod
    def _looks_scanned(document: pymupdf.Document) -> bool:
        return any(page.get_images(full=True) for page in document)

    def _ocr(self, document: pymupdf.Document) -> tuple[list[str], bool, list[str]]:
        texts: list[str] = []
        warnings: list[str] = []
        used = False
        failed = False

        for index, page in enumerate(document):
            if index >= self.limits.ocr_max_pages:
                texts.append("")
                warnings.append("ocr_page_limit")
                continue
            try:
                textpage = page.get_textpage_ocr(
                    language=self.limits.ocr_language,
                    dpi=self.limits.ocr_dpi,
                    full=True,
                )
                texts.append(page.get_text("text", textpage=textpage))
                used = True
            except Exception:
                # A missing Tesseract or an unreadable page: flag it, never fail the whole parse.
                texts.append("")
                failed = True

        if failed:
            warnings.append("ocr_failed")
        return texts, used, list(dict.fromkeys(warnings))
