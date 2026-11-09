# T-021 · Parsers: PDF, DOCX, TXT + an OCR fallback + quality flags

- status: ready
- quest: Q2
- depends: T-004
- owner: -
- updated: 2026-11-08
- files: apps/ai/app/parsers/**, apps/ai/tests/parsers/**, apps/ai/Dockerfile

## Goal

Turn an uploaded document into **text plus metadata**: the pages, the characters, and the **quality
flags** that tell the rest of the pipeline how much to trust the text — including the case that
matters most, a **scanned PDF** where there is no text layer at all and OCR is the only way.

## Context you need

- The parsers live in the **ai service** (`apps/ai/app/parsers/`), per
  [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) §4. The API service never parses anything.
- The libraries are pinned: **`pymupdf==1.28.2`** and **`python-docx==1.2.0`**
  ([`docs/research/00-versions.md`](../research/00-versions.md)).
- **Import it as `pymupdf`, not `fitz`** — `fitz` is the deprecated alias and prints a warning on
  1.28.2.
- **The output type is LangChain's `Document`.** `from langchain_core.documents import Document` —
  `langchain-core` is **already pinned** (1.7.6), so this costs **no new dependency**. Return a
  `list[Document]`: the text in `page_content`, and the source, the page and the character offsets
  in `metadata`. Implement the **`BaseLoader` shape** (`load()` → `list[Document]`, from
  `langchain_core.document_loaders`) so the parser drops straight into the chains (T-024/T-025) and
  the chunker (T-022) with no adapter.
- **We do not add `langchain-community`.** Its loaders are thin wrappers around the same libraries
  we already pin; it would add 13 packages (numpy, aiohttp, pyyaml, …); and it does not do the two
  things this task actually needs — the **OCR fallback** and the **quality flags**. We take
  LangChain's *contract* and write the parsing. (Its sibling `langsmith` — a cloud tracer — is
  already in the image via `langchain`; the compose file pins its tracing off.)
- The document arrives as a **file path** (the API stored it under `data/uploads/{session_id}/`), not
  as bytes.
- The type was already decided by the **bytes** at upload time (`mime` on the `documents` row).

## Done when

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] a **PDF** parses to text with a page count and a character count; the text of a real,
      text-bearing PDF comes back with its words in order
- [ ] the parser returns **LangChain `Document` objects** (`langchain_core.documents.Document`) — the
      text in `page_content`, and the source, the page and the character offsets in `metadata`; a
      test asserts the type and the metadata keys
- [ ] the parser implements the **`BaseLoader` shape** — `load()` returns the `list[Document]`; a
      test calls it directly
- [ ] a **DOCX** parses to its paragraphs
- [ ] a **TXT/MD** parses to its text
- [ ] the parser **dispatches on the sniffed `mime`** from the `documents` row — not on the file
      extension, and not on the client's filename
- [ ] an **unknown type** is refused with a clear error (no exception traceback as the message)
- [ ] a **scanned PDF** (an image-only page, no text layer) is detected — the parser says so in its
      quality flags instead of returning an empty string as if it were a normal document
- [ ] the **OCR fallback** runs for a scanned PDF and produces text; a test proves it with a
      **fixture** that has no text layer (commit a small generated PDF/image fixture, or build one
      in the test — do not commit a large binary)
- [ ] **the quality flags** are returned and are meaningful: `has_text_layer`, `page_count`,
      `char_count`, `is_empty`, `ocr_used`, and a `warnings` list
- [ ] a **text-bearing PDF is not OCR'd** — the OCR path is only for documents that need it (a test
      asserts `ocr_used` is false for a normal PDF)
- [ ] the parser **never raises the document's content into an error message** — a parse failure
      reports the reason, not the text
- [ ] the parser is **bounded**: a document that is too large or has too many pages is refused with a
      clear message rather than exhausting memory (pick a sane limit and put it in the config)
- [ ] the fixture PDFs/images live under `apps/ai/tests/fixtures/` and are **small** (< 1 MB total)
- [ ] the image builds with everything the parser needs (including the OCR engine) and
      `docker compose exec ai python -c "import pymupdf; print(pymupdf.__version__)"` works

## Files you may touch

- `apps/ai/app/parsers/**`
- `apps/ai/tests/parsers/**` and `apps/ai/tests/fixtures/**`
- `apps/ai/Dockerfile` (the OCR engine and any system packages the parser needs)
- `apps/ai/app/core/config.py` (the parser limits)

## Do not touch

- `apps/api/**` — the API service never parses. The API stores the file; the ai service reads it.
- `apps/ai/app/llm/**` (T-020), `apps/ai/app/retrieval/**` (T-022).
- The pinned dependency versions — **do not add `langchain-community`** (see the context section),
  and if the OCR engine needs a new system package, **say so in the report** and justify it; a new
  **pip** dependency needs a research note.

## Notes / gotchas

- **OCR must be local.** An external OCR service would ship the user's document to a third party —
  that breaks the privacy promise (`docs/PLAN.md` §8). Use a local engine (Tesseract via the system
  package manager) and say in the report which one and how it is installed.
- **The `Document` metadata is the document's map.** `page_content` is the text and `metadata` says
  where it came from — the source, the page, the character offsets. A claim that points at the
  document points at *this*. Keep the offsets honest: they are the offsets **in the parsed text**,
  and the report says how the parsed text is assembled.
- **A scanned PDF has no text layer.** `pymupdf` returns an empty text for it, which looks exactly
  like an empty document. Detect it (page images present, text empty) and flag it — the pipeline
  needs to know the difference between "empty" and "needs OCR".
- **The PDF may be image-only, damaged, or password-protected.** Each needs its own clear message.
- **Never let the extracted text into a log line, an exception message or a `job_events` row.**
  The counts and the flags are safe; the text is not.
- **`pymupdf` 1.28.2** ships a `cp310-abi3` wheel — it runs on 3.13 and 3.14 without a compiler.
- Keep the parse **streaming or bounded**: a 200-page PDF must not be read entirely into memory
  twice.
- The OCR step is the slowest thing in the pipeline by far — keep it off the happy path.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
