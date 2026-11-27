# T-084 · Years check conservative, report ships

- status: ready
- quest: Q7
- depends: T-083
- owner: s-20261127-1500
- updated: 2026-11-27 15:00
- files:
  - apps/ai/app/services/pipeline.py
  - apps/ai/app/matching/canonicalise.py
  - apps/ai/tests/queue/test_late_offload.py
  - docs/tasks/README.md

## Goal
Make the `extract_profile` years check conservative: when the resume contains no readable total‑experience phrase, the pipeline should not kill the job. Instead it should set `experience_fit` and `experience_delta` to their worst‑case values, emit a deterministic narrative sentence, and ship a full report — consistent with the T‑079/T‑080 precedent for an absent seniority level.

## Context you need
- `profile_from_scan` in `apps/ai/app/matching/canonicalise.py` raises `ScanError` when `result.years is None`.
- `_scan_inputs` in `apps/ai/app/services/pipeline.py` converts that `ScanError` into a `PipelineError` which is in the "safe" list, causing `_finish_job(status="failed")`.
- T‑079 already rules that an absent seniority input is worst‑case `+1`, never guessed; T‑080 mirrors this for `experience_fit`/`experience_delta`.
- The report page already shows a conservative sentence when a factor is unread (T‑080/ T‑081).

## Done when
- [ ] `pytest -q` (ai suite) passes with no new failures; `golden-v2` still passes (`score_stability` 1.000).
- [ ] The years check still raises `ScanError`, but the pipeline catches it and sets `experience_fit = 1.0` (worst case) and `experience_delta` to the worst‑case delta, emits the deterministic sentence `"We could not read a total years of experience in your resume, so the experience factor is scored conservatively."`, and continues to `match`, `score`, `report`.
- [ ] `ruff check .` and `ruff format --check .` are clean on the changed files.
- [ ] `check-drift.ps1` reports no drift.

## Files you may touch
- `apps/ai/app/services/pipeline.py` — add a `try/except ScanError` around the years check that routes to the conservative narrative instead of raising `PipelineError`.
- `apps/ai/app/matching/canonicalise.py` — optionally add a flag or return `None` for years with a gentle sentinel; no change to the regex itself is required.
- `apps/ai/tests/queue/test_late_offload.py` — add a minimal test that a job with no years statement finishes `done` and produces a report (the test may reuse the existing `_SlowNarrative` pattern).
- `docs/tasks/README.md` — board row (already done).

## Do not touch
- Any model / provider code (manager, worker, judge). The years decision is purely deterministic.
- The `profile_max_chars` or document‑window budget.
- The `late_checks` / late‑polish path (T‑082).
- The `scan_diagnostics` table or its schema.

## Notes / gotchas
- The change must be **minimal**: only the except‑branch that currently raises `PipelineError` should be redirected to set conservative factor values and let the pipeline continue.
- The deterministic narrative sentence must match what the report page already expects (T‑080/ T‑081) so the UI does not need further adjustments.
- `golden-v2` must remain green; the two experience‑related buckets shift conservative, but all other score components stay identical, so `score_stability` stays 1.000.
- If the resume actually contains a years phrase, the existing behaviour (correct years extraction) is unchanged.

## Research notes
- T‑079 ruling: absent seniority → worst case `+1`, never guessed.
- T‑080 ruling: absent experience_fit/experience_delta → worst case, named in narrative, never inflated.
- The `_YEARS_STATEMENT` regex and `_number_value` function are pure Python; no model involvement.

## Work log
- 2026-11-27 s-20261127-1500: created task, read code, drafted except‑branch, will implement after board acceptance.

## Report
### 2026-11-27 · worker s-20261127-1500
- created: task file, board row, branch.
- verified: no code written yet; next step is the except‑branch in `pipeline.py`.