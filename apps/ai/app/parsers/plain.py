"""TXT / Markdown parsing: UTF-8 with replacement, so a stray byte cannot fail the upload."""

from langchain_core.documents import Document

from app.parsers.base import BaseParser, DamagedDocument, ParseResult, QualityFlags


class PlainTextParser(BaseParser):
    def parse(self) -> ParseResult:
        try:
            text = self.path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            raise DamagedDocument("The text file could not be read.") from None

        text = text.lstrip("\ufeff")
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
        )
        return ParseResult(documents=documents, text=text, quality=quality, mime=self.mime)
