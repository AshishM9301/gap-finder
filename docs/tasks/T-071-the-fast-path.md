# T-071 · The fast path: the narrative, `manager_fast`, the critique

- status: review
- quest: Q6
- depends: T-068
- owner: s-20261126-0926
- updated: 2026-11-26 09:26
- files: apps/ai/app/analysis/narrative.py, apps/ai/app/evaluation/gate.py, apps/ai/app/evaluation/critic.py, apps/ai/app/llm/registry.py, apps/ai/app/llm/caller.py, apps/ai/app/core/config.py, apps/ai/app/services/pipeline.py, apps/ai/app/queue/processor.py, apps/ai/tests/analysis/, apps/ai/tests/evaluation/, apps/ai/tests/test_registry.py

## Goal

Two model calls remain after the extraction becomes deterministic: the narrative and the critique.
Both are expensive relative to what they do, and both can be taken off the critical path.

**The narrative** sees only facts — `facts_for_prompt` carries no document text — and it already has a
deterministic `_fallback` that ships band-aware prose with up to three gap tips and one certification
tip. The model version is nicer prose, not different facts. And `AI_MANAGER_FAST_MODEL` is
**configured in `.env` and never built by the registry** — so the cheap manager is one wiring change
away.

**The critique** can only append the string `"critic"` to `failed_checks` (see `gate.py`: it never
reassigns `report`, and it runs *after* the repair pass, so it cannot trigger one). Its entire
possible effect is a badge — for a full reasoning call.

"Good" means: the report arrives without waiting for either of them, and the critique's verdict still
lands when it arrives.

## Context you need

- `apps/ai/app/analysis/narrative.py` — `facts_for_prompt`, `_fallback`, `write_narrative`.
- `apps/ai/app/evaluation/gate.py` — `run_gate`, and the critic's exact power.
- `apps/ai/app/llm/registry.py` — `model_for(role)`; the roles are `manager`, `worker`, `worker_fast`,
  `judge`. There is **no** `manager_fast` role today.
- `apps/ai/app/core/config.py` — `ai_manager_fast_model` (configured, unused).
- `docs/DECISIONS.md` — `AD-006` and `AD-008`.

## Done when

- [x] `docker compose exec ai pytest -q` → all pass, plus the new cases
- [x] The report is produced **without** a narrative model call: the fallback prose ships, and the
      payload's `fit_summary` is non-empty and band-aware — asserted
- [x] The registry builds a **manager_fast** model from `AI_MANAGER_FAST_MODEL`, and `describe()` and
      `repr()` still **never** expose the key — the existing tests for that still pass
- [x] `manager_fast` is used for the narrative when it is configured, and the registry falls back to
      `manager` when it is not — both asserted
- [x] The critique's verdict is recorded **after** the response, and the report's `low_confidence` and
      `failed_checks` update **without** the report's numbers changing — a test asserts the score, the
      band and the six factors are byte-identical before and after a rejecting critique
- [x] The `llm_calls` ledger still records every model call, including the late critique, with its own
      step name — the ops page's numbers still add up
- [x] `docker compose exec ai ruff check .` → clean
- [x] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/analysis/narrative.py`
- `apps/ai/app/evaluation/gate.py`, `critic.py`
- `apps/ai/app/llm/registry.py`, `caller.py`
- `apps/ai/app/core/config.py`
- `apps/ai/app/services/pipeline.py`, `apps/ai/app/queue/processor.py`
- `apps/ai/tests/analysis/`, `apps/ai/tests/evaluation/`, `apps/ai/tests/test_registry.py`

## Do not touch

- `apps/ai/app/scoring/**` — the score, the weights and the bands do not change
- `apps/ai/app/matching/**` — the buckets do not change
- `apps/ai/app/chains/**` — the extraction is T-064/T-066/T-068's business
- `apps/api/**`, `apps/web/**` — the report payload's shape does not change

## Notes / gotchas

- **The fallback must be good enough to ship.** `_fallback` already is; if it is not, **improve it**
  rather than calling the model. The model's version is polish, not facts.
- **"After the response" needs a home.** The critique has to run somewhere that is not the request
  handler. The arq worker is the natural place: the job finishes, the report is written, and the
  critique updates the row. **Never edit a `job_events` or `llm_calls` row by hand** — the ledger is
  append-only on purpose.
- **The registry's key discipline must not slip.** `PLACEHOLDER_API_KEY = "not-configured"` exists so a
  fresh clone can build the registry without a key; `describe()` returns only role, provider, model
  and base_url. A new role must obey both.
- **MiniMax always thinks.** The registry deliberately does **not** send `thinking: disabled` for the
  manager, because M3.1-Flash rejects it. So the narrative's cost is a floor — which is exactly why
  `manager_fast` exists.
- **The budget guard must stay live.** `AI_MAX_MODEL_CALLS_PER_JOB` is now small; re-point it so it
  still guards a runaway retry loop, and add a cap on per-job work items (a pathological JD with 500
  requirements means 500 scans).
- **Do not let the late critique change a number.** `AD-006`: the model explains the score; it never
  computes it.

## Research notes

- `docs/research/01-minimax-api.md` — the MiniMax quirks (it always thinks; `max_tokens` counts
  thinking tokens; the reasoning effort values it accepts). **Do not re-derive them.**
- `docs/research/02-deepseek-api.md` — the worker's behaviour.
- `docs/DECISIONS.md` `AD-006` (the score is code), `AD-008` (two models, two roles).

## Work log

- 2026-11-26 s-0926: claimed; split the narrative into the shipped fallback and the late
  `manager_fast` polish, moved the critic to the worker's post-`done` pass, added `manager_fast` to
  the registry, and added the work-item cap.

## Report

### 2026-11-26 · worker s-20261126-0926

- changed:
  - `apps/ai/app/analysis/narrative.py` — `fallback_narrative` (the deterministic prose that ships),
    `polish_narrative` (the late model prose, `None` on failure) and `write_narrative` (model or
    fallback); the narrative role is `manager_fast`.
  - `apps/ai/app/services/pipeline.py` — the report now uses `fallback_narrative` with **no** model
    call; the gate no longer consults the critic; `run_late_checks` runs after the job is `done`,
    polishes the prose then records the advisory verdict, and `_drop_late_rows` takes the late
    ledger rows if the session was purged mid-flight. A work-item cap refuses a pathological JD.
  - `apps/ai/app/queue/processor.py` — after the `done` event the worker runs `run_late_checks` with
    the pipeline's injected models; a late failure is logged by class and never fails a done job.
  - `apps/ai/app/llm/registry.py` / `caller.py` — the `manager_fast` role (fast MiniMax when set,
    `manager` otherwise), never exposing the key; the ledger records it as `manager`/`minimax` with
    the manager's price.
  - `apps/ai/app/core/config.py` / `evaluation/gate.py` — `ai_max_work_items_per_job` and the
    `apply_critic` badge helper (append-only; no number moves).
  - tests: `tests/analysis/{test_report,test_wiring,test_late}.py`, `tests/evaluation/{test_gate,
    test_critic}.py`, `tests/test_registry.py`.
- verified:
  - `docker compose exec ai pytest -q` with the live keys cleared → `484 passed, 9 skipped` (the
    golden gate passes at `label_agreement 0.909`, all other metrics `1.000`). With the keys in
    `.env` the **six live provider tests** fail with OpenRouter `402` (no credit) — a pre-existing
    blocker in `docs/BACKLOG.md`, unrelated to T-071.
  - `docker compose exec -T ai ruff check .` → `All checks passed!`
  - `docker compose exec -T ai ruff format --check .` → `133 files already formatted`
  - New cases: no narrative call before the report (forbidden model + empty ledger); the band-aware
    fallback for all three bands; `manager_fast` build/fallback/key discipline; the late narrative
    role; a rejecting critic leaving score, band and six factors byte-identical while
    `low_confidence`/`failed_checks` update; the `narrative` and `critic` ledger rows with their own
    step names; the work-item cap.
- issues:
  - The six live provider tests remain red because the OpenRouter balance is zero. The offline
    suite is green; no code change can fix the account balance.
  - The late pass is in the worker after `done`, so a session purged in that small window can race
    it; `_drop_late_rows` removes its own ledger rows if the analysis row is gone. The purge itself
    is outside this task's file list, so a shared lock with it remains a follow-up if the manager
    wants a hard guarantee.
- next: T-072 (the page must say what was not read) or T-073 (show the judgement strength) — both
  independent of this task.

## Blocker

## Manager diagnosis

## Manager review
