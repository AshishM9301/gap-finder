# T-063 · The span budget: no more silent truncation

- status: ready
- quest: Q6
- depends: none
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/chains/support.py, apps/ai/app/chains/profile.py, apps/ai/app/chains/requirements.py, apps/ai/app/core/config.py, apps/ai/app/analysis/report.py, apps/ai/tests/chains/test_profile.py, apps/ai/tests/chains/test_requirements.py, apps/ai/tests/analysis/test_report.py

## Goal

`profile_max_chars = 12000` and `requirements_max_chars = 12000` cut the input with `truncate_to`,
which stops at the last paragraph break before the limit. **The tail of a long CV is never extracted
at all** — the skills in it are invisible, so the matcher reports them as gaps, and the report tells
the user to learn skills they already have. The only hint is a `document_truncated:<n>` warning.

"Good" means: a document is read **whole** (or in labelled spans that are never cut mid-sentence),
the budget is expressed in a unit that cannot cut a claim in half, and the report says plainly how
much was not read.

## Context you need

- `apps/ai/app/chains/support.py` — `truncate_to` and `pages_from_documents`.
- `apps/ai/app/core/config.py` — `profile_max_chars`, `requirements_max_chars`, `chunk_max_chars`.
- `apps/ai/app/chains/profile.py`, `requirements.py` — where the truncation happens and where the
  `document_truncated` warning is raised.
- `apps/ai/app/analysis/report.py` — `REPORT_KEYS` and the `warnings` channel.

## Done when

- [ ] `docker compose exec ai pytest -q tests/chains tests/analysis` → all pass, plus the new cases
- [ ] A **30 000-character** fixture CV is read **whole**: every skill in the last 1 000 characters is
      present in the extracted profile. Today it is not — a test asserts the new behaviour and would
      fail on the old code
- [ ] The budget can no longer cut **mid-claim**: the cut happens between labelled spans (or between
      sections), never inside a sentence that carries a skill
- [ ] When something still cannot be read, the report says **how much** and **what kind of thing** was
      dropped — the warning keeps the `document_truncated` shape so the page's existing copy still
      renders, and it names the drop count
- [ ] A document under the budget is **unchanged**: the extracted profile is byte-identical to the
      old behaviour for the existing fixtures
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/chains/support.py`, `profile.py`, `requirements.py`
- `apps/ai/app/core/config.py` (the two `*_max_chars` settings and any new one)
- `apps/ai/app/analysis/report.py` (only the `warnings` copy)
- `apps/ai/tests/chains/test_profile.py`, `tests/chains/test_requirements.py`,
  `apps/ai/tests/analysis/test_report.py`
- new fixtures under `apps/ai/tests/chains/fixtures/`

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**` — the score and its factors do not change
- `apps/ai/app/services/pipeline.py` — the pipeline's call order is unchanged
- `apps/web/**` — the page renders the warning already; no copy change is in scope

## Notes / gotchas

- **Do not simply raise the number and call it done.** The limit exists for a reason (prompt size,
  and the model's attention over a very long flat blob). Raising it without changing the *unit* of
  the cut re-creates the same bug at a higher number: a cut inside a bullet that carries a skill.
- `truncate_to` prefers a paragraph break, then `". "`, then `" "`. It **never** cuts inside a word
  today — keep that property.
- The warning's **shape** matters: `docs/API.md` §4 and the report page's coverage note render
  `warnings` as free text, and the golden dataset's labels may reference a `document_truncated` entry.
  Change the wording, not the key.
- The JD side (`requirements_max_chars`) matters less — a job description is 2–5 000 characters — but
  the same rule applies: never cut a requirement in half.

## Research notes

- The measured per-step latency (T-060) is what tells you how much prompt the budget can afford.
  Coordinate with the manager if this task's budget depends on it.
- `docs/research/06-the-splitter-and-rag-recall.md` — the token arithmetic that makes the prompt a
  small share of a call. **Do not re-derive it.**

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
