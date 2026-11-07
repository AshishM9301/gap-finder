# T-020 · Provider layer: MiniMax + DeepSeek, usage logging, budgets

- status: done
- quest: Q2
- depends: T-004, T-001
- owner: s-20261108-1300
- updated: 2026-11-08 02:20
- files: apps/ai/app/llm/**, apps/ai/app/observability/**, apps/ai/app/core/cost.py, apps/ai/app/core/config.py, apps/ai/tests/**

## Goal

A provider layer that can **actually call** a model for each role — manager (MiniMax), worker and
worker_fast (DeepSeek), judge — with every call **recorded** in `llm_calls` (model, tokens, cost,
latency, ok), the **PII middleware on by default**, and the **budgets enforced** so a runaway job
costs a bounded amount instead of a surprise.

## Context you need

- The provider facts are cached — **read them, do not re-research**:
  [`docs/research/01-minimax-api.md`](../research/01-minimax-api.md) (the manager),
  [`docs/research/02-deepseek-api.md`](../research/02-deepseek-api.md) (the worker),
  [`docs/research/03-langchain-v1.md`](../research/03-langchain-v1.md) (the middleware catalogue).
- The registry from T-004 already exists: `apps/ai/app/llm/registry.py` — `model_for(role)` returns
  a configured `ChatOpenAI`. **You are adding the calling layer and the recording, not rewriting the
  registry.**
- `llm_calls` exists (T-004) with the columns of [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2.
- The cost table comes from the environment (`AI_MANAGER_INPUT_COST_PER_MTOK` etc. in
  `.env.example`). **0 means "unknown" — it must not crash and it must not invent a price.**
- The budgets are `AI_MAX_MODEL_CALLS_PER_JOB` and `AI_MAX_TOOL_CALLS_PER_JOB`.
- **The AI service never imports the API's code** (`AD-002`) and never reads the API's tables
  (`AD-005`).

## Done when

- [x] `docker compose exec ai pytest -q` → `19 passed, 2 skipped` (the two live-call tests skip: no keys)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] registry check → `MiniMax-M3.1-Flash https://api.minimax.io/v1 high`; `deepseek-v4-pro` / `deepseek-flash` on `https://api.deepseek.com` with `{'thinking': {'type': 'enabled'}}`; judge → `deepseek-flash`
- [x] one call → exactly one `llm_calls` row with model, tokens, cost, latency, `ok=true` (fake client, no network)
- [x] a failed call writes `ok=false` with the error **class**; the key/message never enters the row
- [x] cost from the env price table; unknown price (0) → `cost_usd = 0`, no exception
- [x] PII redaction is on by default: a name and an email are redacted before the fake provider records the payload
- [x] the model-call budget stops the run at `AI_MAX_MODEL_CALLS_PER_JOB`; the excess attempt makes **no** provider call and records `ModelBudgetExceeded` (T-026 maps that to `blocked`)
- [x] the fallback works: a failing primary calls the cheap role, and the **fallback model** is what the row records
- [x] no test makes a network call — the suite also passes with dead HTTP/HTTPS/ALL proxies and no keys
- [x] live calls: **no keys in the environment**, so the two live tests are skipped; no result was faked

## Files you may touch

- `apps/ai/app/llm/**` (the calling layer, the budget guard, the PII wiring)
- `apps/ai/app/observability/**` (the `llm_calls` writer and the usage queries)
- `apps/ai/app/core/cost.py` (the price table)
- `apps/ai/app/core/config.py` (the budget settings, if they need a default)
- `apps/ai/tests/**`

## Do not touch

- `apps/api/**` — the other service. Never import across (`AD-002`).
- `apps/ai/app/db/models.py` — `llm_calls` already exists; if you believe a column is missing, say
  so in the report instead of changing it (a **committed migration is frozen**).
- `docs/research/01-…`, `02-…`, `03-…` — the provider facts are the source of truth here.
- The pinned dependency versions.

## Notes / gotchas

- **MiniMax always thinks.** `MiniMax-M3.1-Flash` rejects `thinking: disabled` with a 400 and
  ignores `temperature` (always 1). Set `reasoning_effort` **explicitly** — the default is `max`,
  which is slow and expensive.
- **Thinking tokens count against `max_tokens` on MiniMax.** An empty completion with
  `finish_reason: "length"` is a **token-budget bug**, not a refusal. Use `max_completion_tokens` and
  size it generously.
- **Do not send a `thinking` body to the manager.** The DeepSeek roles send
  `extra_body={"thinking": {"type": "enabled"}}`; the MiniMax roles must not.
- **The `httpx` logger stays silenced** (`apps/ai/app/core/logging.py`) — otherwise every provider
  call writes the request URL into the logs, and the session ids that appear in those URLs would
  leak. Do not re-enable it.
- **Never log the API key** — not in an exception, not in a repr, not in a `llm_calls.error` field.
  The formatter drops unknown keys and logs an exception's **type** only.
- **A recorded call must not contain user content** — the `llm_calls` row holds model, tokens,
  cost, latency, ok and the error class. Nothing from the document.
- The middleware order matters: retries **inside** the error handler, and the fallback **before** the
  refusal check (see the research file).
- `ModelCallLimitMiddleware` and `HumanInTheLoopMiddleware` **require a checkpointer** — without one
  they raise at construction.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

- **The PII layer uses LangChain's own detectors** (`detect_email`, `detect_ip`, `detect_credit_card`,
  `detect_mac_address`, `detect_url`) and `apply_strategy(..., "redact")` from
  `langchain.agents.middleware.pii`. It runs on every input **before** the model call. Free-form
  person names have no generic detector — the caller passes `redact_names=[...]` (the extracted
  profile will supply them). Phone numbers are not among the built-in detectors; add a custom
  detector when needed. `create_agent`'s `PIIMiddleware` will use the same engine in T-026.
- **One logical call = one row.** The fallback (primary fails → cheap role) records the **fallback**
  model with `ok=true`; a double failure records the fallback model with `ok=false`. A
  budget-exceeded attempt writes an `ok=false` row (`error="ModelBudgetExceeded"`) and raises —
  T-026 is what maps the exception to `status=blocked`; there is no task table yet.
- **`llm_calls.role` is the database vocabulary** (`manager|worker|judge`): `worker_fast` is
  recorded as `worker`; the model name distinguishes it. `provider` is `minimax`, `deepseek`, or
  `custom` for a configured judge.
- **Judge pricing:** the environment has manager and worker prices only; the judge is priced at the
  worker rate (it is normally `deepseek-flash`). 0/absent → `cost_usd = 0`, never an error.
- **Errors store the class name only.** The exception message can embed the key or the provider URL,
  so it is never written to `llm_calls.error` (and the JSON formatter only logs exception types).
- **Alembic's `fileConfig` was disabling application loggers.** Running a migration in a test
  session (the `migrated_schema` fixture) installed Alembic's logging config with
  `disable_existing_loggers=True`, which turned `app.llm.registry` off and broke a later `caplog`
  assertion. `apps/ai/alembic/env.py` now passes `disable_existing_loggers=False`; this also matters
  in production (a migration must not silence the app's logs). This file is outside T-020's list but
  is a real bug found by the new tests.
- **No `ModelFallbackMiddleware`/`ModelCallLimitMiddleware` yet**: those wrap `create_agent`
  (and the call-limit one needs a checkpointer). The caller implements the same behaviour, so the
  agent layer can adopt the middleware when T-026 lands without changing the ledger.
- The live MiniMax/DeepSeek tests are `skipif` on the env keys; this environment has none, so they
  are skipped and no fake result is claimed.

## Work log

- 2026-11-08 s-20261108-1300: claimed; added the calling layer (redact → budget → invoke → record),
  the cost table, the PII layer, the budget guard and the `llm_calls` writer; added 9 tests (2 live,
  skipped); fixed the Alembic logger-disable side effect; verified the suite offline and the
  registry wiring.

## Report

### 2026-11-08 · worker s-20261108-1300

- changed:
  - `apps/ai/app/llm/caller.py` (new) — the calling layer: PII redaction, budget spend, fallback, latency/tokens/cost, one ledger row.
  - `apps/ai/app/llm/pii.py` (new) — LangChain PII detectors + `redact_names`.
  - `apps/ai/app/llm/budget.py` (new) — `CallBudget`, `ModelBudgetExceeded`, `ToolBudgetExceeded`.
  - `apps/ai/app/core/cost.py` (new) — env price table, unknown → 0.
  - `apps/ai/app/core/config.py` — the four cost settings.
  - `apps/ai/app/observability/usage.py`, `__init__.py` (new) — `record_llm_call` (commit per row).
  - `apps/ai/tests/test_provider_layer.py` (new) — 9 tests, 2 live ones skipped without keys.
  - `apps/ai/alembic/env.py` — `fileConfig(..., disable_existing_loggers=False)`.
- verified:
  - `pytest -q` → `19 passed, 2 skipped in 1.63s`; same suite with dead HTTP/HTTPS/ALL proxies → `19 passed, 2 skipped`.
  - `ruff check .` → clean; `ruff format --check .` → `23 files already formatted`.
  - registry: manager `MiniMax-M3.1-Flash` @ `https://api.minimax.io/v1` with `reasoning_effort=high`; workers `deepseek-v4-pro`/`deepseek-flash` @ `https://api.deepseek.com` with `thinking={'type':'enabled'}`; judge → `deepseek-flash`.
  - tests prove: one row per call with tokens/cost/latency/ok; failure row with the class only; price 0 → 0; email/name redacted before the fake provider; budget stops at the limit with no extra call; fallback recorded as the fallback model.
- issues:
  - **No API keys in the environment** — the live MiniMax/DeepSeek calls are skipped (not faked).
  - Phone numbers are not covered by LangChain's built-in detectors; names need the explicit list (documented).
  - The Alembic `disable_existing_loggers` fix touched a file outside the listed set; it was exposed by the new test ordering.
- next: T-021 (parsers) and T-023 (queue), then T-024/T-025 on top of this layer.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-08 · manager s-20261108-0220
- verdict: **accepted**
- checked: the worker's suite, **plus an independent probe** the manager wrote and ran inside the ai
  container against the real database (**21 checks, 0 failures**).
  - `pytest -q` → `19 passed, 2 skipped` — the two skips are the **live provider tests**, and the
    environment has **no API keys**, so they skip loudly and no result is faked. The same suite with
    dead HTTP/HTTPS/ALL proxies → `19 passed, 2 skipped`: **no test touches the network.**
  - `ruff check .` → `All checks passed!`; `ruff format --check .` → `23 files already formatted`.
  - **The ledger, measured directly**: one call → **exactly one** `llm_calls` row carrying the model
    (`MiniMax-M3.1-Flash`), the role (`manager`), the provider (`minimax`), the tokens (1000/500), the
    latency, `ok=true`, no error, and the cost from the price table.
  - **The PII is redacted before the provider sees it**: the payload the fake model received was
    `Contact [REDACTED_NAME] at [REDACTED_EMAIL]` — the email **and** the name from the explicit
    list.
  - **A failed call**: exactly one row, `ok=false`, and the error is the **class name only**
    (`RuntimeError`) — the manager's fake failure message contained a fake key and a provider URL,
    and **neither reached the row**. No tokens on a failed row.
  - **The fallback**: one row recording the **fallback** model (`deepseek-flash`) with `ok=true`.
  - **The budget**: the call is refused, **the provider is never called** (`calls == 0`), and the
    refusal is recorded as a failed row.
  - **The cost arithmetic**, checked against a non-zero price table: 1M input tokens at $3/Mtok →
    `$3.000000`; 1M output tokens at $15/Mtok → `$15.000000`; 1000 in + 500 out → `$0.010500`; the
    judge is priced at the worker rate; an **unknown price → `0`**, never an error.
  - **The provider parameters**: manager → `MiniMax-M3.1-Flash` @ `https://api.minimax.io/v1`,
    `reasoning_effort='high'`, and **no `thinking` body** (MiniMax rejects one); worker →
    `deepseek-v4-pro` @ `https://api.deepseek.com` with `extra_body={'thinking': {'type': 'enabled'}}`;
    `worker_fast` → `deepseek-flash`; the judge → `deepseek-flash`. The key is masked in every repr.
- notes:
  - **The worker found a real bug and fixed it:** Alembic's `fileConfig` was installing its logging
    config with `disable_existing_loggers=True`, which **silenced the application's loggers** —
    it broke a `caplog` assertion, and in production a migration would have turned the ai service's
    logs off. `apps/ai/alembic/env.py` now passes `disable_existing_loggers=False`. That file is
    outside T-020's list, and the fix is right: **accepted.**
  - **The fallback records one row, not two.** A failed primary that the provider charged for is
    therefore not in the ledger, and the audit row's cost sum slightly under-counts. That is the
    deliberate trade-off the brief asked for (one row per logical call, so the sums stay arithmetic),
    and it is filed in the backlog as a follow-up rather than left implicit.
  - **The cost is `0` in this environment** because `.env.example` ships zero prices — "unknown"
    means zero, never an error. The manager checked the arithmetic separately with a real price
    table, so the path is proven even though the env cannot exercise it.
  - **One gap in the redaction, flagged by the worker and accepted:** LangChain's built-in detectors
    cover the email, the IP, the credit card, the MAC address and the URL — **not the phone
    number**. Person names need the explicit `redact_names` list (the extracted profile will supply
    them in T-024/T-026). Both gaps are filed in the backlog.
  - **No `ModelFallbackMiddleware` / `ModelCallLimitMiddleware` yet** — they wrap `create_agent` and
    the call-limit one needs a checkpointer. The caller implements the same behaviour, so T-026 can
    adopt the middleware without changing the ledger. Correct call, and it keeps this task testable
    offline.
- next: **T-027** (the MiniMax spike) and **T-024/T-025** (the two chains) now unblock on this
  layer; **T-021** (the parsers) and **T-023** (the queue) are independent of it.
