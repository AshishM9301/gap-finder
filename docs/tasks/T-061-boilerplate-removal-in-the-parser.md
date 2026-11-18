# T-061 · Boilerplate removal in the parser

- status: done
- quest: Q6
- depends: none
- owner: -
- updated: 2026-11-18 15:00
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

- [x] `docker compose exec ai pytest -q tests/parsers` → **24 passed** (9 new cases, 15 existing).
- [x] A fixture PDF/DOCX with a repeating header and a "Page N of M" footer parses **without** those
      lines in `ParseResult.text`, and the page count and `char_count` still reflect the real pages →
      `test_a_repeating_header_and_a_page_footer_are_removed`: a generated 3-page PDF with
      "Alex Example" / "Senior Backend Engineer" on every page and a footer of `alex.example.dev` +
      `Page N of 3` parses to **207 chars** with **none of those 12 lines** in the text, the content
      and the section labels intact, `page_count == 3`, `char_count == len(text)`, and every
      document's `text[char_start:char_end] == page_content`. The DOCX side:
      `test_a_page_number_typed_into_a_docx_is_removed` (a typed "Page 1 of 2" goes; the body is
      exactly what is left).
- [x] The removal is **recorded**: `QualityFlags` gains `boilerplate_lines` (how many) and
      `boilerplate_kinds` (`page_number` / `repeated_header` / `repeated_footer`), and the parsed-text
      artefact carries it — the pipeline writes `asdict(parsed.quality)`, and the test asserts the
      serialised payload (`asdict(...)["boilerplate_lines"] == 12`,
      `["boilerplate_kinds"] == (… )`).
- [x] `docker compose exec ai ruff check .` → **All checks passed!**
- [x] `docker compose exec ai ruff format --check .` → **131 files already formatted**
- [x] A document with **no** boilerplate parses **byte-identically** to before this change →
      `test_a_document_without_boilerplate_parses_exactly_as_before` pins the sha256 of the parsed
      text of `sample_text.pdf`, `sample.docx` and `sample.txt` **as taken at commit `e6d5aa8`**
      (`a33e0a61…`, `5ddb52c0…`, `fccb22b1…`) and asserts `boilerplate_lines == 0` for each.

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

- 2026-11-18 s-20261118-1315: claimed. Pinned the pre-change parse hashes; implemented
  `strip_boilerplate` in `base.py` (zones + page-number patterns + a section-label guard), wired the
  three parsers, added the two flags and the settings, wrote 9 new tests (a generated 3-page PDF, a
  repeated heading, a typed DOCX page number, the unit rules, the no-op pins).

## Report

### 2026-11-18 · worker s-20261118-1315

**What "boilerplate" means here, exactly.** Two rules, both deterministic, applied **per page before
`page_documents` assigns any offset**, and only inside the first `parser_boilerplate_header_lines`
and last `parser_boilerplate_footer_lines` **non-empty** lines of a page (3 and 3 by default, `0` on
both disables the pass):

1. **a page-number line** — `Page 3 of 7`, `p. 3`, `3/7`, `- 3 -`. The numbers are one to three
   digits and the whole line must be the number, so a year range (`2019/2020`) is never a page count
   and no line that merely contains a number is touched.
2. **a line that repeats across pages in the same zone** — the same whitespace-collapsed,
   case-folded text in the header zone of at least two pages (or the footer zone). That is the
   name/title header and the URL footer on every page.

A line in the **body** is never examined, so a repeated body line is content by construction. And a
repeated line that **is a section label** (`SKILLS`, `EDUCATION`, `WORK EXPERIENCE`, … 33 labels) is
kept even in a zone: a heading that survives a page break is content, and removing it would poison
the section detector T-062 is about to add.

- **changed**
  - `apps/ai/app/parsers/base.py` — `Boilerplate(lines, kinds)` and
    `strip_boilerplate(page_texts, *, header_lines, footer_lines)`: zone detection, the page-number
    patterns, the shared normalisation, the section-label guard, and the line removal. **When nothing
    qualifies it returns the input strings unchanged** — no rejoin, no whitespace touch, so the
    offsets and the bytes are the pre-T-061 ones. `QualityFlags` gains
    `boilerplate_lines: int = 0` and `boilerplate_kinds: tuple[str, ...] = ()`;
    `ParserLimits` gains `boilerplate_header_lines` / `boilerplate_footer_lines` (defaults 3/3).
  - `apps/ai/app/parsers/pdf.py` — the pass runs on the page texts (text layer **or** OCR output)
    immediately before `page_documents`, and the two counts/kinds go into the flags.
  - `apps/ai/app/parsers/docx.py`, `plain.py` — the same pass on the single page a DOCX/TXT has
    (python-docx already excludes a Word header/footer; a **typed** "Page 1 of 3" now goes too).
  - `apps/ai/app/parsers/__init__.py` — exports `Boilerplate` and `strip_boilerplate`.
  - `apps/ai/app/core/config.py` — `parser_boilerplate_header_lines` and
    `parser_boilerplate_footer_lines` (new settings only), read by `ParserLimits.from_settings`.
  - `apps/ai/tests/parsers/test_parsers.py` — **9 new tests**: the 3-page generated PDF (removal,
    content, labels, page count, char count, offsets, flags, the serialised artefact payload); a
    repeated section heading across pages; a page number typed into a DOCX; the no-op pins for the
    three committed fixtures (pre-change sha256); and five unit tests of the rules (zones, a repeated
    body line, `2019/2020`, zero zones, byte-identity). The existing OCR test now also asserts the
    pass leaves a scanned document alone.
- **verified** (real output)
  - `docker compose exec -T ai pytest -q tests/parsers` → **24 passed**. The 3-page fixture parses to
    **207 characters**, `page_count == 3`, `char_count == len(text)`,
    `boilerplate_lines == 12`, `boilerplate_kinds == ('page_number', 'repeated_footer',
    'repeated_header')`, and each page's `text[char_start:char_end] == page_content`.
  - The cleaned page bodies (structure only): `SUMMARY …`, `EXPERIENCE …`, `SKILLS / EDUCATION …` —
    no header, no URL, no page number.
  - **the no-op pin**: `sample_text.pdf` `a33e0a61…`, `sample.docx` `5ddb52c0…`, `sample.txt`
    `fccb22b1…` — identical to the hashes taken from the parser at `e6d5aa8`, with
    `boilerplate_lines == 0` on all three.
  - `docker compose exec -T ai pytest -q` → **332 passed, 9 skipped** (323 + 9 new); the golden gate
    still `PASS`, all six metrics **1.000** (it replays fixtures, so it is blind to the parser — the
    pipeline tests exercise the new flags); `docker compose exec -T api pytest -q` → **86 passed**;
    `ruff check .` → **All checks passed!**; `ruff format --check .` → **131 files already
    formatted**; `./scripts/check-drift.ps1` → three **MATCH**, *"no drift"*, exit 0.
- **issues**
  - **The PDF fixture is generated in `tmp_path`, not committed** as a binary under
    `tests/parsers/fixtures/`. It is built by `_paged_pdf()` with PyMuPDF (the same way the existing
    tests build their PDFs), so it cannot drift from the library that parses it, and no binary enters
    the repo. If the manager prefers a committed fixture, it is a move, not a rewrite.
  - **A mid-page watermark is not removed.** It has no line structure to repeat and no page-number
    shape; removing it needs span geometry (font, colour, rotation), which is not this task. Stated
    here so it is not mistaken for covered.
  - **A page-1-only header is kept** (only the lines that repeat on ≥2 pages go). That is the rule
    the task asked for ("this exact line repeats on ≥2 pages"), and it means a first page with a
    larger header loses only what it shares with page 2.
  - **Removed lines leave the page's remaining separators alone**: the pass deletes whole lines and
    keeps every other newline, so a blank line that followed the header (if the extraction produced
    one) stays. Offsets and content are correct; collapsing blank runs would be a second
    transformation, and this task deliberately does one thing — "lines out, nothing else".
  - **`char_count` now counts the cleaned text**, which is what the model is given — the flag and the
    text still agree (`char_count == len(text)`), which is the invariant that matters.
- **next**: T-062 (section detection and labels), which depends on T-061 and will consume the
  section-label vocabulary this task introduced.

## Manager review

### 2026-11-18 · manager s-20261118-1500 — T-061 verification — **accepted**

- verdict: **accepted** — every `## Done when` check passes, and the manager exercised the function
  on an adversarial input to confirm it removes the noise and **never the signal**.
- checked: the diff, the parsers tests, the offset-preservation and no-op pins, an independent
  spot-check, the suites, the golden gate and the drift check.

**The design, as the manager reads it.** Boilerplate is removed **per page, before the offsets
exist** — the assembled text is the text the model is actually given, so `char_start`/`char_end`
always point at real characters. Two rules, both narrow: a **page-number** line (one to three
digits, the whole line — so `2019/2020` is never a page count) and a **repeated** line in the same
zone across at least two pages. A body line is never examined; a repeated **section label**
(`SKILLS`, `EDUCATION`, … — a 33-word explicit list) is kept even in a zone, because a heading that
survives a page break is content and removing it would poison T-062's section detection. When
nothing qualifies, the strings are returned unchanged — no rejoin, no whitespace touch — so the
pre-T-061 bytes and offsets are exactly preserved (and `0`/`0` disables the pass outright).

**The tests (24 passed), and the two pins that matter:**

- **the offsets stay honest** — the generated 3-page PDF with a header and a footer parses to
  **207 chars** with **none of the 12 boilerplate lines** in the text, `page_count == 3`,
  `char_count == len(text)`, and **every page's `text[char_start:char_end] == page_content`** — the
  map still describes the text the model is handed;
- **the no-op is byte-identical** — the sha256 of the parsed `sample_text.pdf` / `sample.docx` /
  `sample.txt` are pinned to the values the parser produced **at `e6d5aa8`** (the last commit before
  T-061), with `boilerplate_lines == 0` — so a document with no boilerplate parses exactly as
  before;
- the removal is **recorded** (`boilerplate_lines` / `boilerplate_kinds` on `QualityFlags`, and the
  serialised parsed-text artefact carries them via `asdict`).

**The manager's own spot-check** (a synthetic 3-page set with a name/title header, a "Page 2 of 2"
footer, section labels and a year range):

```
kinds: ('page_number', 'repeated_header')  lines: 7
page 1 → SKILLS / Python, FastAPI / 2019/2020      (the header went, the label and the year stayed)
page 2 → EXPERIENCE / Acme 2021 - now              (the header and the footer went)
page 3 → EDUCATION / BSc 2014 - 2018
header removed: True · all three section labels survive: True · year range survives: True
```

**The suites.** ai **339 passed, 2 skipped** (the live test passed this run) · api **86 passed** ·
ruff clean · the golden gate **PASS** (six metrics **1.000**, baseline untouched) · the drift check
**3x MATCH, no drift** (the worker carries the same code).

**Accepted.** T-061 is done: the parser drops a resume's repeating header and page footer and says
so in the flags, the offsets stay honest, and the common case is byte-identical to before. It is the
first pipeline change of Q6, and it is on the `feature/q6-exact-and-fast` branch.


