# T-021 · Parsers: PDF, DOCX, TXT + an OCR fallback + quality flags

- status: done
- quest: Q2
- depends: T-004
- owner: s-20261109-0900
- updated: 2026-11-09 22:45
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

- [x] `docker compose exec ai pytest -q` → `33 passed, 2 skipped` (the two live provider tests)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] a PDF parses to text with page and character counts; words come back in order (`EXPERIENCE` before `SKILLS`)
- [x] returns LangChain `Document` objects with `source`, `mime`, `page`, `char_start`, `char_end`; a test asserts the type, the keys and that each offset slice equals `page_content`
- [x] implements the `BaseLoader` shape — `PdfParser(...).load()` returns `list[Document]` (test)
- [x] a DOCX parses to its paragraphs
- [x] TXT/MD parse to their text
- [x] dispatches on the sniffed `mime`: a PDF renamed `.docx` parses as PDF when the mime says PDF, and fails as DOCX when it says DOCX
- [x] an unknown type is refused — `UnsupportedDocumentType: Unsupported document type: image/png.`
- [x] a scanned PDF is detected (`has_text_layer` false, `no_text_layer` warning) instead of looking like an empty document
- [x] OCR runs for the scanned fixture and produces text (`ocr_used` true, "SCANNED SAMPLE" recovered)
- [x] quality flags returned: `has_text_layer`, `page_count`, `char_count`, `is_empty`, `ocr_used`, `warnings`
- [x] a text-bearing PDF is **not** OCR'd (`ocr_used` false)
- [x] parser errors never contain document text (a damaged PDF with a marker returns only "The PDF could not be opened.")
- [x] bounded: page cap, byte cap and OCR page cap are in `config.py`; tests prove the refusals
- [x] fixtures under `apps/ai/tests/fixtures/` total ~58 KB (< 1 MB)
- [x] the image builds with Tesseract and `python -c "import pymupdf; print(pymupdf.__version__)"` → `1.28.2`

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

- **OCR is PyMuPDF's `Page.get_textpage_ocr()` with the system Tesseract** — no new pip
  dependency. The image now installs `tesseract-ocr` + `tesseract-ocr-eng` (Tesseract 5.5.0) via
  `apt-get --no-install-recommends`; `pymupdf 1.28.2` finds the engine directly. Everything stays
  local: no OCR service, no upload (privacy promise).
- **`has_text_layer` means the original text layer**, not "text is present after OCR". A scanned
  PDF keeps `has_text_layer=false` with `ocr_used=true` and a `no_text_layer` warning — the two
  facts the pipeline needs.
- **Offsets rule:** page texts are joined with a blank line (`"\n\n"`); `char_start`/`char_end`
  index into `ParseResult.text` and each `Document.page_content` is exactly
  `text[char_start:char_end]`. The test asserts the slice equality for every page.
- **OCR failure is a warning, not a crash:** a missing engine or an unreadable page yields empty
  text for that page and `ocr_failed`; the document is then flagged `is_empty`/low quality rather
  than failing the whole job. OCR never runs for a document that already has a text layer.
- **Limits** live in `config.py`: `PARSER_MAX_BYTES` (20 MB), `PARSER_MAX_PAGES` (100),
  `PARSER_OCR_MAX_PAGES` (20), `PARSER_OCR_DPI` (200), `PARSER_OCR_LANGUAGE` (`eng`).
- **Fixtures are generated and tiny:** `tests/fixtures/_make_fixtures.py` builds the text PDF, the
  image-only PDF (JPEG, quality 70), the DOCX and the TXT; total ~58 KB. The scanned page is a
  rendered JPEG inside a PDF, so it has no text layer and OCR is genuinely exercised.
- **DOCX covers paragraphs only** (document order); table cells are not included yet — a follow-up
  if the resume corpus needs them. Non-paginated formats report `page_count=1`, `page=1`.
- Errors are static strings (`The PDF could not be opened.`, `The PDF is password-protected.`, …);
  the test plants a marker in a damaged file and proves it never reaches the message.

## Work log

- 2026-11-09 s-20261109-0900: claimed; added the parser package (PDF/DOCX/TXT/MD + OCR), the quality
  flags, dispatch on MIME, limits, the Tesseract image layer and generated fixtures; added 14 tests;
  verified the full suite and the image's PyMuPDF/Tesseract.

## Report

### 2026-11-09 · worker s-20261109-0900

- changed:
  - `apps/ai/app/parsers/base.py` (new) — `BaseParser(BaseLoader)`, `ParseResult`, `QualityFlags`, `ParserLimits`, error types, page/offset assembly.
  - `apps/ai/app/parsers/pdf.py` (new) — text-layer parse, scanned detection, local OCR fallback, bounds.
  - `apps/ai/app/parsers/docx.py`, `plain.py` (new) — DOCX paragraphs, TXT/MD text.
  - `apps/ai/app/parsers/__init__.py` (new) — MIME dispatch + exports.
  - `apps/ai/app/core/config.py` — parser limits.
  - `apps/ai/Dockerfile` — `tesseract-ocr` + `tesseract-ocr-eng`.
  - `apps/ai/tests/parsers/test_parsers.py` (new) — 14 tests.
  - `apps/ai/tests/fixtures/{_make_fixtures.py,sample_text.pdf,sample_scanned.pdf,sample.docx,sample.txt}` (new, ~58 KB total).
- verified:
  - `pytest -q tests/parsers/test_parsers.py` → `14 passed in 0.55s`; full suite → `33 passed, 2 skipped`.
  - `ruff check .` → clean; `ruff format --check .` → `30 files already formatted`.
  - `python -c "import pymupdf; print(pymupdf.__version__)"` → `1.28.2`; `tesseract --version` → `5.5.0`.
  - tests prove: PDF text/order/offsets/metadata; `BaseLoader.load`; DOCX/TXT; MIME dispatch vs filename; unknown type; scanned detection + OCR text; no OCR for text PDFs; flags; page/byte limits; protected PDF; damaged PDF message contains no content; empty PDF flagged.
- issues:
  - DOCX tables are not included (paragraphs only) — noted for a follow-up if needed.
  - OCR adds Tesseract to the image (system package, not pip); it is the only new system dependency.
- next: T-022 (chunking/pgvector) and T-024/T-025 (chains) can consume `parse_document`.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-09 · manager s-20261109-2245
- verdict: **accepted** (with one manager-applied hardening — see below)
- checked: the worker's suite **plus an independent probe** the manager wrote and ran inside the ai
  container (**22 checks, 0 failures** after the hardening).
  - `pytest -q tests/parsers` → `14 passed` (15 with the manager's regression test); the full ai suite
    → `33 passed, 2 skipped` (34 now). `ruff check .` → `All checks passed!`; `ruff format --check .`
    → `30 files already formatted`.
  - **In the image**: `pymupdf 1.28.2` and **`tesseract 5.5.0`** — the OCR engine is there, and it is
    a **system** package, not a pip one.
  - **The LangChain contract** (the amendment the manager made after the user's question): every
    document is a `langchain_core.documents.Document`, the metadata carries
    `source`/`mime`/`page`/`char_start`/`char_end`, the page numbers are 1-based and sequential, and
    the parser **is** a `BaseLoader` whose `load()` returns the list.
  - **The offsets are honest**: `text[char_start:char_end] == page_content` for **every** page (the
    manager checked the slice equality directly), and the pages are joined by a blank line.
  - **The OCR path really runs**: the scanned fixture comes back with `has_text_layer=False`,
    `ocr_used=True`, the `no_text_layer` warning, **42 characters of OCR'd text**, `is_empty=False`.
    A text-bearing PDF comes back with `ocr_used=False` — OCR stays off the happy path.
  - **The dispatch is on the MIME, not the filename**: a PDF named `.txt` parsed with the pdf mime
    comes back with the PDF's text; an unknown mime is refused.
  - **The errors carry no document content**: a damaged file with a marker in it is refused with
    *"The PDF could not be opened."* — the marker never appears.
  - The DOCX and the TXT parse; the **fixtures total 57 882 bytes** (the brief's limit was 1 MB).
- notes:
  - **Manager-applied hardening (one real behaviour the manager found).** The parser trusted the
    MIME column. That column is sniffed at upload, so it cannot be wrong in the normal flow — but
    the manager's probe found that **a DOCX claimed as a PDF parses "successfully"**: PyMuPDF opens a
    ZIP as a comic-book archive and hands back the DOCX's own XML text (88 characters, no error,
    `has_text_layer=True`). *The wrong document in an analysis is worse than a refusal.* The manager
    added a magic-bytes check (`check_magic()` in `parsers/base.py`) to the PDF and DOCX parsers —
    the same rule the upload sniffer uses — and a **regression test**
    (`test_a_file_whose_bytes_contradict_the_claimed_type_is_refused`). The suite is green with it
    and the probe's DOCX-as-PDF case now raises *"The document is not a PDF."*
  - **`has_text_layer` means the ORIGINAL text layer**, not "there is text after OCR" — the two facts
    are kept apart, which is exactly what the pipeline needs to tell "empty" from "needs OCR".
  - **OCR failure is a warning, not a crash**: a missing engine or an unreadable page yields empty
    text for that page and `ocr_failed`; the document is flagged low-quality instead of failing the
    job. Right call — one unreadable page should not kill an analysis.
  - **The OCR is local** (Tesseract via apt in the image) — nothing is uploaded anywhere, which is
    what the privacy promise requires.
  - **Noted, not a defect:** DOCX **tables** are not included (paragraphs only, in document order).
    The worker flagged it; it matters only if the resume corpus has table-formatted content.
- next: **T-022** (the chunker) now unblocks — it consumes the `Document`s this task produces.
  **T-024/T-025** (the chains) are unblocked too, and they were waiting on T-020.
