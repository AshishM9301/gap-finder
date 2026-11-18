# T-060 · The baseline and the coverage gate

- status: ready
- quest: Q6
- depends: none
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/catalog/data.py, apps/ai/tests/catalog/test_coverage.py, apps/ai/tests/catalog/test_catalog.py, scripts/measure_extraction.py, docs/EVAL.md, docs/quests/Q6-exact-and-fast.md

## Goal

Two numbers decide this whole quest, and neither is known today: **how long an analysis really takes,
step by step**, and **how well the catalogue's aliases cover the skills real CVs name**. Measure the
first from the ledger, measure the second from a corpus, and turn the second into a **CI gate** so a
regression is caught before it becomes a false gap. Q6 does not start until this task reports both
numbers and states a go/no-go threshold.

## Context you need

- `docs/research/06-the-splitter-and-rag-recall.md` — the installed packages and the literature.
- `apps/ai/app/observability/usage.py` — the ledger writer. `llm_calls` has `step`, `latency_ms`,
  `input_tokens`, `output_tokens` per model call.
- `apps/ai/app/catalog/data.py` — the catalogue (350 skills, 757 aliases). `apps/ai/app/catalog/seed.py`
  — the validator.
- `apps/ai/tests/catalog/test_coverage.py` — the existing coverage check: ~320 common CV terms, asserts
  ≥90 % resolve.
- `apps/ai/tests/catalog/test_catalog.py` — the catalogue's own invariants.

## Done when

- [ ] `docker compose exec ai pytest -q tests/catalog` → all pass, **and** the coverage test **fails**
      when one term is removed from `data.py` (prove the gate bites; restore the term afterwards)
- [ ] `docker compose exec ai pytest -q tests/catalog/test_coverage.py` → prints the resolved/total
      ratio **and the list of unresolved terms**
- [ ] `python scripts/measure_extraction.py` → a table: per `step`, the mean and p95 `latency_ms` over
      the last N analysed jobs, plus the total wall clock. **No document text, no JD text, no
      filenames in the output** — counts and timings only
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean
- [ ] Both numbers are pasted into `docs/quests/Q6-exact-and-fast.md` under `## Notes`, with the
      **go/no-go threshold** for the catalogue coverage stated explicitly

## Files you may touch

- `apps/ai/app/catalog/data.py` (only to add aliases the coverage corpus shows are missing)
- `apps/ai/tests/catalog/test_coverage.py`
- `apps/ai/tests/catalog/test_catalog.py`
- `scripts/measure_extraction.py` (new)
- `docs/EVAL.md`
- `docs/quests/Q6-exact-and-fast.md` (the Notes section only)

## Do not touch

- `apps/ai/app/catalog/seed.py` — the validator's rules are the contract
- `apps/ai/app/chains/**`, `apps/ai/app/matching/**`, `apps/ai/app/scoring/**` — nothing in this task
  changes the extraction or the score
- `apps/ai/app/services/pipeline.py` — the pipeline is untouched in this task
- `apps/web/**`
- `docs/API.md`, `docs/DATA_MODEL.md` — no contract changes here

## Notes / gotchas

- The measurement script reads the ledger through the **same** SQL the ops page uses; it must not
  open a second connection pool that outlives the script.
- `llm_calls.step` is the join key: `extract_profile`, `extract_requirements`, `narrative`, `critic`,
  `manager_plan`, `manager_verify`. `worker:<brief id>` also appears.
- A job with **no** analysed runs in the ledger is a valid state — say so in the output rather than
  printing an empty table that looks like a failure.
- The corpus for coverage should be **the terms people actually write**, not the catalogue's own
  canonical names — that would be circular. `tests/catalog/test_coverage.py` already has such a list;
  extend it, do not rebuild it.
- If the coverage number is **below ~97 %** on the terms that matter, stop and report it: the manager
  will decide whether the catalogue is fixed before the pipeline changes. That is the whole point of
  this task.

## Research notes

- `docs/research/06-the-splitter-and-rag-recall.md` — the installed-package matrix and the RAG recall
  literature. **Do not re-derive it.**
- `llm_calls` is written by `apps/ai/app/observability/usage.py::record_llm_call` — one row per model
  call, committed immediately so a later failure cannot erase it.

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
