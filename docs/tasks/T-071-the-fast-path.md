# T-071 · The fast path: the narrative, `manager_fast`, the critique

- status: ready
- quest: Q6
- depends: T-068
- owner: -
- updated: 2026-11-18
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

- [ ] `docker compose exec ai pytest -q` → all pass, plus the new cases
- [ ] The report is produced **without** a narrative model call: the fallback prose ships, and the
      payload's `fit_summary` is non-empty and band-aware — asserted
- [ ] The registry builds a **manager_fast** model from `AI_MANAGER_FAST_MODEL`, and `describe()` and
      `repr()` still **never** expose the key — the existing tests for that still pass
- [ ] `manager_fast` is used for the narrative when it is configured, and the registry falls back to
      `manager` when it is not — both asserted
- [ ] The critique's verdict is recorded **after** the response, and the report's `low_confidence` and
      `failed_checks` update **without** the report's numbers changing — a test asserts the score, the
      band and the six factors are byte-identical before and after a rejecting critique
- [ ] The `llm_calls` ledger still records every model call, including the late critique, with its own
      step name — the ops page's numbers still add up
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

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

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:

## Blocker

## Manager diagnosis

## Manager review
