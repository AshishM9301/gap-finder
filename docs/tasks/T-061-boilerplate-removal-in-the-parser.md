# T-061 · Boilerplate removal in the parser

- status: ready
- quest: Q6
- depends: none
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/parsers/base.py, apps/ai/app/parsers/pdf.py, apps/ai/app/parsers/docx.py, apps/ai/app/parsers/plain.py, apps/ai/app/parsers/__init__.py, apps/ai/tests/parsers/test_parsers.py, apps/ai/app/core/config.py

## Goal

A resume PDF carries a lot of text that is not the resume: *"Page 1 of 3"*, a repeating header with
the candidate's name and job title on every page, a footer with a URL, a scanned watermark. That text
wastes tokens, can be mistaken for content, and — worst — **a repeating header line looks exactly
like a heading to a section detector**, so it poisons `T-062` before that task starts.

"Good" means: the parser strips the boilerplate **before** it assigns character offsets, so the
document handed downstream is clean, the offsets stay correct, and the quality flags record that
something was removed.

## Context you need

- `apps/ai/app/parsers/base.py` — `page_documents`, `QualityFlags`, `ParseResult`, `check_magic`.
- `apps/ai/app/parsers/pdf.py` — the PDF text layer and the OCR fallback.
- `apps/ai/app/core/config.py` — where the settings live (`parser_max_bytes`, `parser_max_pages`,
  `parser_ocr_max_pages`, `parser_ocr_dpi`).
- `docs/quests/Q6-exact-and-fast.md` — why this quest exists.

## Done when

- [ ] `docker compose exec ai pytest -q tests/parsers` → all pass, plus the new cases
- [ ] A fixture PDF/DOCX with a repeating header and a "Page N of M" footer parses **without** those
      lines in `ParseResult.text`, and the page count and `char_count` still reflect the real pages
- [ ] The removal is **recorded**: `QualityFlags` gains a field naming what was stripped and how many
      lines, and the parsed-text artefact carries it
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean
- [ ] A document with **no** boilerplate parses **byte-identically** to before this change (a
      regression test asserts it)

## Files you may touch

- `apps/ai/app/parsers/base.py`, `pdf.py`, `docx.py`, `plain.py`, `__init__.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/tests/parsers/test_parsers.py`
- new fixtures under `apps/ai/tests/parsers/fixtures/`

## Do not touch

- `apps/ai/app/chains/**` — the offsets the parser produces are consumed there; **do not change their
  meaning**
- `apps/ai/app/retrieval/chunking.py` — it reads `char_start`/`char_end` from the parser
- `apps/ai/app/services/pipeline.py`
- `apps/api/**`, `apps/web/**`

## Notes / gotchas

- **Strip before the offsets are assigned.** If the boilerplate is removed after `page_documents`
  computes `char_start`/`char_end`, every offset in the document shifts and the evidence system breaks
  silently. The offsets must describe the text that was actually handed to the model.
- The removal must be **deterministic and explainable**: a line is boilerplate if it repeats across
  pages (or is a page-number/footer pattern), not because it "looks unimportant".
- A **repeating header** is the interesting case and it is also the dangerous one: the header contains
  the candidate's name and title, so it is both the noisiest line and the one that looks most like a
  heading.
- **Never remove a line that carries content.** A one-line CV section (a lone "Skills" heading, a
  lone "Education") must survive. Prefer "this exact line repeats on ≥2 pages" over heuristics about
  length or punctuation.
- Keep the **OCR path** working: a scanned page has no repeating header, and the OCR fallback must not
  be broken by the new code path.

## Research notes

- The parser's `QualityFlags` already records `has_text_layer`, `ocr_used`, `is_empty` and `warnings`
  — the new field belongs there, not in a new structure.
- `docs/research/06-the-splitter-and-rag-recall.md` — why the repo's own parser is kept and not
  replaced by a community loader. **Do not re-derive it.**

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
