# T-062 · Section detection and labels

- status: ready
- quest: Q6
- depends: T-061
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/retrieval/chunking.py, apps/ai/app/chains/support.py, apps/ai/app/parsers/base.py, apps/ai/app/core/config.py, apps/ai/tests/retrieval/test_chunking.py, apps/ai/tests/parsers/test_parsers.py

## Goal

Today the model reads a **flat 12 000-character blob** and has to *infer* where it is: that "Senior
Backend Engineer" is a job title and "Kubernetes" is a skill, that "B.Tech in Mechanical" is a
degree. The T-047 failure — a job title quoted as a skill — is exactly this inference going wrong.

"Good" means: the parser detects the document's **sections** ("Experience", "Education", "Skills") and
labels them, so the code and the model both know which part of the document they are looking at.

## Context you need

- `apps/ai/app/retrieval/chunking.py` — `_looks_like_heading` (the ≥80 % uppercase heuristic that
  misses "Experience") and `_section_for` (which searches only **within the page**).
- `apps/ai/app/chains/support.py` — `pages_from_documents`, which is what builds the text the model
  reads.
- `apps/ai/app/parsers/base.py` — where the page metadata is created.
- `docs/tasks/T-047-the-chain-must-survive-a-real-resume.md` — the failure this fixes.

## Done when

- [ ] `docker compose exec ai pytest -q tests/retrieval tests/parsers` → all pass, plus the new cases
- [ ] A fixture CV whose headings are **title case** ("Experience", "Education", "Skills", "Projects")
      has every heading detected — the current heuristic returns `""` for all of them, and a test
      asserts the improvement
- [ ] The section is **carried across a page break**: a heading on page 1 labels a chunk on page 2
      (today `_section_for` searches only within the page and cannot)
- [ ] The detected section travels with the text the model reads: the model's prompt carries the
      section labels, and a test asserts the label is present and **the body is verbatim**
- [ ] The section label is **never** part of the text the quote locator searches — a test asserts a
      quote containing a section heading's text still locates, and a quote containing the *label
      syntax* does not
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/retrieval/chunking.py`
- `apps/ai/app/chains/support.py`
- `apps/ai/app/parsers/base.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/tests/retrieval/test_chunking.py`, `apps/ai/tests/parsers/test_parsers.py`
- new fixtures under `apps/ai/tests/retrieval/fixtures/`

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**` — the score does not change
- `apps/ai/app/chains/profile.py`, `requirements.py` — the prompts change in a later task
- `apps/web/**` — the report page does not render section labels yet

## Notes / gotchas

- **The existing heuristic is the wrong shape.** "≥80 % uppercase" finds `EXPERIENCE` and misses
  `Experience`. A heading in a resume is more reliably "a short line, alone, with blank lines around
  it" — but that rule must not delete a lone content line (a one-line section body).
- **A false positive label is cheap; a missed heading is expensive.** A wrong label misleads
  slightly; a missing heading leaves the model inferring, which is what this task exists to stop.
- **The label must not be part of the searchable text.** `resolve_evidence` searches `full_text`;
  if the labels are interleaved into that string, the offsets shift and the quotes land in the wrong
  place. **Two artifacts: the verbatim `full_text` for the locator, and the labelled text for the
  model.**
- T-061's boilerplate removal runs first, so a repeating header cannot be mistaken for a heading.
- The section vocabulary is open-ended — do not hard-code a list of CV headings.

## Research notes

- `apps/ai/app/retrieval/chunking.py` already has the shape of the answer (`section` in the
  metadata); the task is to make the heuristic real and to carry the section across pages.
- `docs/research/06-the-splitter-and-rag-recall.md` — why the repo's chunker is kept rather than
  replaced by LangChain's splitter (global offsets, page metadata, exact reconstruction). **Do not
  re-derive it.**

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
