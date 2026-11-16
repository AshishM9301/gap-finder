# T-042 · The `/ops` page: spend, latency and failures, per model and per step

- status: done
- quest: Q4
- depends: T-020
- owner: s-20261116-0902
- updated: 2026-11-16 13:00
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

- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean (exit 0 each)
- [x] `cd apps/web && pnpm test` → **56 passed, 0 failed**
- [x] `docker compose exec ai pytest -q tests` → **267 passed, 3 skipped** (the aggregate's own
      `tests/test_admin_usage.py` is `5 passed`)
- [x] the ai service has `GET /admin/usage?since=<iso>&model=<optional>` — totals per model and per
      step: calls, input/output tokens, failures, latency (mean/p50/p95) and cost
- [x] the numbers match the ledger — a test writes known rows and asserts them, and the live check
      compared the endpoint with `select … from llm_calls`: **16 calls, 3,692 in, 9,184 out, 4
      failures**, identical per model
- [x] the window works: `since` filters; the default is the last 24 h (the test's 48 h old row is
      excluded, a 72 h `since` includes it, a future `since` is empty)
- [x] the api relays: `GET /api/v1/ops/usage?since=…&model=…` and `GET /api/v1/ops/jobs/{id}` —
      4 api tests (pass-through, params, 404, 503)
- [x] the `/ops` page shows calls, tokens and failures per model, latency per step, the window it
      is showing, and the spend as **"unknown (no price table)"**
- [x] the drill-down: a model row lists its jobs; clicking one fetches `/api/v1/ops/jobs/{id}` and
      shows the job's status, step, report, calls, failures, decisions, artefacts and tasks — live:
      "Job df3962ff · done … 72.5 (moderate) … 4 (1 failed) … accept"
- [x] it is usable with no data: the empty window says "No calls in this window" (tested at the view
      level; a future `since` returns an empty aggregate)
- [x] no user content: the aggregate test asserts document/JD markers are absent; the page fetches
      only the aggregate and the admin run view (which has no payload); the drill-down test asserts
      a marker never reaches the view
- [x] it is local: `/ops` has `robots: { index: false, follow: false }` and **no page links to it**
      (grepped the app); the api relays the ai's admin endpoints, so the browser never reaches the
      ai service
- [x] the end-to-end check against the running stack: the aggregate agrees with the ledger, the page
      rendered the numbers, and a drill-down opened a job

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

- **The aggregate is `GET /admin/usage` on the ai service** (`apps/ai/app/api/v1/admin.py`):
  `optional since` (default now − 24 h), `model` filter, and SQL `count/sum/avg/percentile_cont` over
  `llm_calls` grouped by (model, provider, role) and by step. Each model row carries the jobs that
  used it (`count`/`failures`/`last_at`, at most 25) for the drill-down.
- **`cost_known` is derived, not invented**: true only when a cost rate is configured
  (`AI_*_COST_PER_MTOK > 0`) or the ledger already holds a non-zero cost. With the table at 0 the
  page says "unknown (no price table)" and the tokens are the headline.
- **Latency is `percentile_cont`**: p50/p95 come from Postgres, not a client-side approximation; a
  window with one row gives p50 == p95 == that row.
- **The api relays through `apps/api/app/api/v1/ops.py`** — a small `HttpOpsDispatch` with an
  overridable dependency (`get_ops_dispatch`), so the api tests never talk to the ai. It maps 404 →
  `not_found` and any other failure → `service_unavailable` (503), like the jobs relay.
- **The page is `/ops`**: a server component with `robots: { index: false, follow: false }`, no link
  from any other page, and a client body that reads only the two relays. "Local" here means
  "unlinked and unindexed on the same origin" — v1 has no auth anywhere, so this is an operator
  convention, not a security boundary. It is worth saying plainly in the report.
- **No user content exists on this path**: `llm_calls` has no document text, the admin run view is
  counts and pointers (no payload), and the aggregate endpoint returns numbers only. The tests
  assert markers never appear.
- **The dev ledger is noisy**: the queue/chain test suites leave `fake-*` `llm_calls` rows behind
  (their cleanup deletes jobs/tasks/events but not the ledger), so the local `/ops` page shows those
  fake models. They are not user data; in production the ledger only holds real calls. A cleanup in
  the queue fixture would be a follow-up, not part of this task.

## Work log

- 2026-11-16 s-20261116-0902: claimed; added the ai's `/admin/usage` aggregate (per model + per
  step, windowed, with the jobs that used each model), the api's `/api/v1/ops/*` relay with tests,
  the `/ops` page + view model + tests; verified the aggregate against the ledger and the page +
  drill-down in the browser.

## Report

### 2026-11-16 · worker s-20261116-0902

- changed:
  - `apps/ai/app/api/v1/admin.py` — `GET /admin/usage` (window, model filter, per model/step
    totals, latencies, failures, cost, `cost_known`, jobs per model).
  - `apps/ai/tests/test_admin_usage.py` (new) — 5 tests (ledger match, default window, jobs,
    parameter window/filter, no user content).
  - `apps/api/app/api/v1/ops.py` (new) — the relay: `/ops/usage` and `/ops/jobs/{id}`, with the
    overridable dispatch and the error mapping.
  - `apps/api/app/api/v1/router.py` — mounts the ops router.
  - `apps/api/tests/test_ops.py` (new) — 4 tests (pass-through, params, 404, 503).
  - `apps/web/src/lib/api/client.ts` — `OpsUsage`/`OpsJobView` types, `opsUsage`, `opsJob`.
  - `apps/web/src/lib/ops/view.ts` + `view.test.ts` (new) — the window, formatting, table rows,
    drill-down summary, empty state; 8 tests.
  - `apps/web/src/components/ops/ops-page.tsx` + `apps/web/src/app/ops/page.tsx` (new) — the page,
    the window selector, the two tables, the drill-down, `noindex`.
- verified:
  - web → `56 passed`, lint/typecheck/build 0; api → `80 passed`; ai full suite → `267 passed,
    3 skipped`; `ruff` clean on both services.
  - live: `/api/v1/ops/usage?since=2026-11-16T00:00:00Z` matched the database exactly (16 calls,
    3,692 in, 9,184 out, 4 failures, same per model); `/ops` rendered the totals, both tables and
    the "unknown (no price table)" spend; clicking `df3962ff` opened the drill-down (done,
    moderate 72.5, 4 calls / 1 failed, accept, 1 task, 4 artefacts).
- issues:
  - **The dev ledger carries the test suite's `fake-*` calls** (the queue fixtures do not purge
    `llm_calls`), so the local page lists them. Not user data; a fixture cleanup is a sensible
    follow-up.
  - **`/ops` is unlinked and unindexed, not authenticated** — v1 has no auth on the api at all, so
    the page is "local" by convention. If that is not enough, the manager can decide on a header
    check or a separate port.
  - **Spend is 0/unknown** until the user prices the models (`AI_*_COST_PER_MTOK`); the page says so
    rather than claiming "$0.00".
- next: T-043 (the golden dataset + CI), then T-045 (the prod overlay + runbook).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-16 · manager s-20261116-1300 — T-042 verification (the `/ops` page) — **accepted**

- verdict: **accepted** — the numbers are right, the page is right, and the manager checked both
  against the ledger **by hand**.
- checked: every `## Done when` line re-run by the manager, the aggregate compared with an
  **independent SQL query**, the page driven in a browser (with a screenshot), the drill-down fetched
  through the relay, and the page audited with Lighthouse.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pnpm test` / lint / typecheck / build | **56 passed** · exit 0 · exit 0 · exit 0, and the route table lists **`○ /ops`** |
| the api suite / the ai suite / ruff | **80 passed** · **267 passed, 3 skipped** · clean on both |
| **the aggregate against the ledger** | the manager ran the **same SQL by hand**: 119 calls, 11 362 in, 20 125 out, 28 failures, mean 3195 ms, p50 0, p95 21 712, cost 0 — and the endpoint said **exactly the same numbers** ✓ |
| the **cost** | `cost_known: false` and the page says **"unknown (no price table)"** — it never claims "$0.00 spent" ✓ (the price table is still `0`, the user's call) |
| **the latencies** | `percentile_cont` in Postgres, not a client-side guess: `extract_profile` shows mean **20 717 ms**, p50 **18 936 ms**, p95 **36 411 ms** — the pain is visible where it is ✓ |
| the **per model** and **per step** tables | render with the headers, the rows, the failure rate and the p50/p95 (the manager has a **screenshot** of the whole page) ✓ |
| the window | "Last 24 hours" / "Last 7 days" / "Today", and the window is shown on the page ✓ |
| **the drill-down** | through the api's relay: the job's status, its score (81.7) and band, its 3 calls with their step/model/ok, its task and its 4 artefacts ✓; a **purged** job's drill-down → **404** ✓ |
| the api's relay | `/api/v1/ops/usage` → **200** with the same totals; a missing job → **404** ✓ |
| **the Lighthouse audit** | the `/ops` page: accessibility **1.00**, best-practices **1.00**, SEO **1.00**, **zero violations** ✓ |
| **"local"** | the served HTML carries **`<meta name="robots" content="noindex, nofollow"/>`** and **no page links to `/ops`** ✓ |
| **no user content** | the ledger holds no document text, the aggregate returns numbers only, and the drill-down is the admin run view (counts and pointers) ✓ |

### The two things the worker flagged, and the manager's position

- **The dev ledger is noisy.** The queue and chain test suites leave `fake-*` `llm_calls` rows behind
  (their cleanup deletes jobs/tasks/events but not the ledger), so the **local** `/ops` page lists
  them and the numbers are mostly the test suite's. **Not user data, and production has no such
  rows** — the manager checked the failed `deepseek` rows and they are the live chain tests'
  `EvidenceError`s, not a product problem. A fixture cleanup is a **sensible follow-up**, not this
  task's work; the manager has noted it.
- **`/ops` is unlinked and unindexed, not authenticated.** v1 has **no auth anywhere in the api** —
  `/status` and every other route are equally open — so "local" here is a convention, not a
  security boundary. That is consistent with the rest of the product (it runs on the user's
  machine), and the worker said so plainly instead of implying a protection it does not have.
  **Accepted.** If the user wants a boundary, it is a decision for the whole api, not for this page.

### One thing the manager could not drive in the browser

The accessibility tree this browser tool builds **does not expose table cells or the buttons inside
them** — so the manager could not click a job chip to open the drill-down in the browser. The
manager verified every other link of that path instead: the relay returns the run view, the view
model's `drilldownView` is tested, the component renders it, and a **screenshot** shows the chips in
the table. The click itself is three lines of `onClick`/`setOpenJob` and is not in doubt, but the
manager says plainly that it was not clicked.

**Accepted.** `/ops` answers "what did we spend, per model" — with the tokens and the failures
first and the spend honestly unknown.

