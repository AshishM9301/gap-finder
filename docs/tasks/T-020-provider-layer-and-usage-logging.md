# T-020 · Provider layer: MiniMax + DeepSeek, usage logging, budgets

- status: ready
- quest: Q2
- depends: T-004, T-001
- owner: -
- updated: 2026-11-08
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

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `docker compose exec ai python -c "from app.llm.registry import model_for; ..."` → the
      manager client is `MiniMax-M3.1-Flash` on `https://api.minimax.io/v1` with an **explicit**
      `reasoning_effort`; the worker clients are `deepseek-v4-pro` / `deepseek-flash` on
      `https://api.deepseek.com` with thinking enabled; the judge falls back to `deepseek-flash`
      when `AI_JUDGE_*` is empty
- [ ] **one call → exactly one `llm_calls` row** with the model, the input/output tokens, the cost,
      the latency and `ok=true` — proven with a **fake client**, no network
- [ ] a **failed** call writes a row with `ok=false` and the error class — and **never** the API key
- [ ] the cost comes from the env price table; an unknown price (0 or missing) → `cost_usd = 0`, not
      an exception
- [ ] **the PII middleware is on by default**: a name and an email in the input are redacted
      **before** the provider sees them (a test asserts the outgoing payload contains no email)
- [ ] the **model-call budget** is enforced: a run that exceeds `AI_MAX_MODEL_CALLS_PER_JOB` stops
      and the task is marked blocked — it does not keep calling
- [ ] the **fallback** works: a failing primary model falls back to the cheap model instead of
      failing the job (the fallback model is the one that is recorded in `llm_calls`)
- [ ] **no test makes a network call** — the suite passes with **no API keys set** and with dead
      proxies
- [ ] **only if the env has a key**: one live call to MiniMax and one to DeepSeek succeed and each
      is recorded in `llm_calls`. **If the env has no key, say so in the report and do not fake a
      result** — the rest of the checks must still pass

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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
