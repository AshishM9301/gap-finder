# T-042 · The `/ops` page: spend, latency and failures, per model and per step

- status: ready
- quest: Q4
- depends: T-020
- owner: -
- updated: 2026-11-15
- files: apps/ai/app/api/v1/admin.py, apps/ai/app/schemas/**, apps/ai/tests/**, apps/web/src/app/ops/**, apps/web/src/components/ops/**, apps/web/src/lib/api/**, apps/web/src/**/*.test.ts

## Goal

One page answers *"what did we spend today, per model?"* — with **no third-party tool**. Spend,
latency and failures, per model and per step, over a chosen window, and a drill-down into the
individual jobs.

## Context you need

- **The ledger is already there**: `llm_calls` carries `step`, `role`, `provider`, `model`,
  `input_tokens`, `output_tokens`, `cost_usd`, `latency_ms`, `ok` and `error` (the error **class**
  only). One row per model call, committed immediately (`app/observability/usage.py`).
- **The ai service's admin endpoints** are `/admin/jobs/{job_id}` (the per-job run view: tasks,
  reports, verifications, decisions, artefacts, model calls), `/admin/sessions` and
  `/admin/janitor`. **There is no aggregate endpoint** — the spend figures live in the api's
  `GET /internal/sessions/{id}/usage`, which is **per session**. **This task adds the aggregate
  endpoint the page needs**, e.g. `GET /admin/usage?since=<iso>&model=<optional>` on the ai
  service.
- **`/ops` is a local tool, not a public page.** It reads the ai service's admin endpoints. It
  shows *our* spend and latency — never a user's document text, never a JD, never a skill list
  (the ledger has none). Say in the report what the page must never show.
- **The cost table is still `0` ("unknown")** — the prices are per **model**, not per role, and the
  user will price them later. So the page must show **tokens and calls** as the primary figures and
  the spend as "unknown" until the prices land. **Do not invent a price.**
- The web is a Next app: the `/ops` route is a page; `fetch()` lives **only** in
  `src/lib/api/client.ts` (the ESLint rule bans it elsewhere), and the ai service is **not** exposed
  to the browser — the api relays. **The api needs a relay endpoint for the aggregate** (the
  browser may not call the ai service directly).

## Done when

- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean
- [ ] `cd apps/web && pnpm test` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai pytest -q tests` → all pass, and the count is printed in the report
- [ ] the ai service has an **aggregate endpoint** — e.g. `GET /admin/usage?since=<iso>` — returning
      the totals **per model** and **per step**: the calls, the input and output tokens, the
      failures, the latency (the mean, the p50, the p95) and the cost
- [ ] the endpoint's numbers **match the ledger** — a test writes a known set of `llm_calls` rows
      and asserts the aggregate equals them, per model and per step
- [ ] the window works: `since` filters the rows, and the default is the **last 24 hours**
- [ ] the api **relays** the aggregate to the browser (the browser never calls the ai service) and
      the api's own tests cover the relay
- [ ] the `/ops` page shows: the **calls, the tokens and the failures per model**, the **latency per
      step**, and the **window** it is showing — and the spend as **"unknown"** while the cost
      table is `0`
- [ ] a **drill-down**: from a model row, the jobs that used it — the per-job view the ai service
      already serves (`/admin/jobs/{id}`) — and it shows the job's steps, its calls and its outcome
- [ ] the page is **usable with no data**: an empty window says so (it does not show NaN, an empty
      table or a crash)
- [ ] **no user content anywhere on the page**: a test plants a marker in a job's document and
      asserts it is absent from the aggregate and from the drill-down (the ledger has no document
      text, and the page must not fetch any)
- [ ] the page is **local**: it is not linked from the public pages and it is not indexed — say in
      the report how you made it local (a route, a header check, or a separate port)
- [ ] the end-to-end check against the running stack: the aggregate agrees with the ledger, the page
      renders the numbers, and a drill-down opens a job

## Files you may touch

- `apps/ai/app/api/v1/admin.py` (the aggregate endpoint) and `apps/ai/app/schemas/**`
- `apps/ai/tests/**` (the aggregate's tests)
- `apps/api/app/api/v1/**` (the relay) and `apps/api/tests/**`
- `apps/web/src/app/ops/**` (the page), `apps/web/src/components/ops/**`
- `apps/web/src/lib/api/**` (the typed calls) and `apps/web/src/**/*.test.ts`

## Do not touch

- `apps/ai/app/observability/usage.py`, `apps/ai/app/llm/**` — the ledger's shape is done (T-020).
- `apps/ai/app/core/cost.py` — **the cost table stays `0`**; pricing is the user's call.
- `apps/api/app/api/v1/jobs.py`, `apps/api/app/services/job_dispatch.py` — the jobs relay is done.
- The pinned dependency versions.

## Notes / gotchas

- **Tokens first, money second.** The prices are unknown until the user sets them; a page that
  shows "$0.00 spent" reads as "we spend nothing", which is a different and wrong claim. Show the
  tokens and the calls, and label the cost as unknown.
- **The failure rate matters more than the spend.** A model that fails 40 % of the time costs more
  than a model that costs more per call. Show the failures per model and per step.
- **The latency is per step, not per model** — the profile extraction and the narrative are
  different beasts, and the p95 is where the pain is.
- **The page must not become a user-data view.** It is a local tool for the operator: numbers,
  counts and durations. No document text, no JD text, no skill names.
- **The ai service is not exposed to the browser** — the api relays, like everything else.
- **The window is a parameter**, not a hardcoded day: "today" and "the last 7 days" both work.

## Research notes

- **The ledger** (`llm_calls`): one row per model call, with the tokens, the cost, the latency and
  the error **class** only. `record_llm_call` commits immediately, so a failed call survives the
  failure — the failure rate is measurable.
- **The cost table is `0`** (per role, not per model) — the user will price it per model; the
  flash model is ~40× cheaper than the pro one, so one price per role would overstate it badly.
- **The api's `GET /internal/sessions/{id}/usage`** returns the per-session totals (the job count,
  the tokens, the cost) — the aggregate the page needs is the same shape across all sessions.

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
