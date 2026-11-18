"""DOCX parsing with python-docx (paragraphs in document order)."""

import docx
from langchain_core.documents import Document

from app.parsers.base import (
    BaseParser,
    DamagedDocument,
    ParseResult,
    QualityFlags,
    check_magic,
    strip_boilerplate,
)


class DocxParser(BaseParser):
    def parse(self) -> ParseResult:
        check_magic(self.path, b"PK\x03\x04", "a DOCX")
        try:
            document = docx.Document(str(self.path))
        except Exception:
            raise DamagedDocument("The DOCX could not be opened.") from None

        paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        text = "\n".join(paragraphs)

        # python-docx hands paragraph text only: a Word header/footer is already out. A page number
        # *typed* into the body ("Page 1 of 3") still goes, through the same deterministic pass.
        page_texts, boilerplate = strip_boilerplate(
            [text],
            header_lines=self.limits.boilerplate_header_lines,
            footer_lines=self.limits.boilerplate_footer_lines,
        )
        text = page_texts[0]
        is_empty = not text.strip()

        documents = [
            Document(
                page_content=text,
                metadata={
                    "source": self.source,
                    "mime": self.mime,
                    "page": 1,
                    "char_start": 0,
                    "char_end": len(text),
                },
            )
        ]
        quality = QualityFlags(
            has_text_layer=bool(text.strip()),
            page_count=1,
            char_count=len(text),
            is_empty=is_empty,
            ocr_used=False,
            warnings=("document_is_empty",) if is_empty else (),
            boilerplate_lines=boilerplate.lines,
            boilerplate_kinds=boilerplate.kinds,
        )
        return ParseResult(documents=documents, text=text, quality=quality, mime=self.mime)
