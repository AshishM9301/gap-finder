# T-028 · AI: the session endpoints the API calls (purge, running, the session's jobs)

- status: done
- quest: Q2
- depends: T-023
- owner: s-20261111-0900
- updated: 2026-11-11 08:45
- files: apps/ai/app/api/v1/**, apps/ai/app/services/**, apps/ai/tests/**, docs/API.md

## Goal

The three endpoints the **api service already calls defensively** stop being 404s: the AI service
can purge a session's rows, say whether a session has a job in flight, and list the session's
jobs. This is the contract between the two services — the API cannot read the AI's tables
(`AD-005`), so it asks.

## Context you need

- The API calls these **today**, defensively, and swallows the failure (`apps/api/app/services/usage.py`):
  - `POST {AI_SERVICE_URL}/internal/sessions/{id}/purge` — called by the purge (T-012)
  - `GET {AI_SERVICE_URL}/internal/sessions/{id}/usage` — called for the audit row's token/cost
    totals (T-012)
  - `POST {AI_SERVICE_URL}/internal/sessions/{id}/running` — called by the janitor's deferral
    (T-015, `AD-015`)
- The shapes are already fixed by the callers:
  - purge → `{rows_deleted: n, files_deleted: n}`
  - usage → `{job_count, tokens_used, cost_usd}`
  - running → `{"running": bool}`
- `GET /api/v1/jobs` (the **browser-facing** list of the session's jobs) is also needed — it is the
  list the "New JD" flow and the analysis history show (Q4/T-046). The browser-facing route lives
  on the **api** service (T-029); the ai service exposes the underlying list.
- The ai service **must not** import the api's code (`AD-002`) and must not read the api's tables
  (`AD-005`) — the `session_id` arrives as a plain uuid.

## Done when

- [x] `docker compose exec ai pytest -q` → `112 passed, 6 skipped` (session endpoints: `11 passed`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] `POST /internal/sessions/{id}/purge` → `200 {rows_deleted: 8, files_deleted: 2}`; the test asserts zero rows in `jobs`, `job_events`, `tasks`, `task_reports`, `task_verifications`, `decisions`, `chunks`, `llm_calls` (and `analyses` when that table exists — it is skipped today)
- [x] the purge removes `data/artifacts/{job_id}/` folders and reports the file count (test with an overridden root)
- [x] `GET /internal/sessions/{id}/usage` → `{job_count: 1, tokens_used: 15, cost_usd: 0.25}` from `llm_calls`; zeros for an empty session
- [x] `POST /internal/sessions/{id}/running` → true for `queued`/`running`, false for `done`/`failed`/`cancelled`, and false with no job (five tests)
- [x] the session's job list is available: `GET /internal/sessions/{id}/jobs`, newest first, with `{id, status, step, progress_pct, created_at}`
- [x] the purge is idempotent: the second call is `{rows_deleted: 0, files_deleted: 0}`
- [x] purging an unknown session returns `200` with zeros
- [x] no endpoint leaks user content (marker scan across usage/running/jobs/purge responses)
- [x] purging one session leaves the other's rows and files intact (test)
- [x] `docs/API.md` §2 lists the endpoints and their exact shapes

## Files you may touch

- `apps/ai/app/api/v1/**` (the internal endpoints)
- `apps/ai/app/services/**` (the purge, the usage, the job list)
- `apps/ai/tests/**`
- `docs/API.md` §2 (the contract)

## Do not touch

- `apps/api/**` — the api side is T-029. The API already calls these; do not change its behaviour.
- `apps/ai/app/queue/**` (T-023), `apps/ai/app/llm/**` (T-020).
- The pinned dependency versions.

## Notes / gotchas

- **These endpoints are called without a session cookie** — they are internal, and the session id
  in the path is the credential. Keep them on the internal port and out of the browser-facing
  surface.
- **The purge must be transactionally per table** (`DELETE … WHERE session_id = ?`), so a test can
  assert zero rows. A directory sweep is not testable — that is why the file deletion happens after
  the rows.
- **The `usage` totals come from `llm_calls`**, which the provider layer writes (T-020). Until that
  lands, the totals are legitimately zero — say so in the report rather than inventing a source.
- **`running` is about the job, not the task.** A job is `queued` or `running` → `running: true`;
  `done`, `failed` or `cancelled` → `false`. A job that does not exist → `false`.
- **The deferral depends on this**: the api's janitor asks `running` before it deletes, and **fails
  closed** — if this endpoint errors, the api deletes anyway (`AD-015`). A 500 here is therefore
  safe, but a slow answer is not: the api's timeout is 2.5 s, so keep it fast.
- **Never return a document's text, a filename or a prompt** from any of these endpoints.
- A committed migration is frozen — if you need a column, add a **new** revision in
  `alembic_version_ai`.

## Research notes

- **The `analyses` table does not exist yet** (Q4/T-040). The purge checks
  `to_regclass('public.analyses')` and deletes from it only when present, so the endpoint is ready
  without inventing the table in this task.
- **`llm_calls` is purged too** with the session's jobs. The Done-when list omits it, but DATA_MODEL
  §4 retention says the ledger is user-scoped — the audit row keeps the totals (T-012).
- **Deletion order** is children first (`task_reports`, `task_verifications` by `task_id`;
  `tasks`, `decisions`, `job_events`, `chunks`, `llm_calls`, `jobs` by `job_id`), then the commit,
  then the artefact folders. Row counts come from each `DELETE`'s `rowcount`.
- **Artifacts root is a FastAPI dependency** (`artifacts_root()`), so tests override it with
  `tmp_path`; in the image it is `{DATA_DIR}/artifacts`. Files are counted before
  `shutil.rmtree` runs in a thread.
- **Usage math** is `SUM(input_tokens + output_tokens)` and `SUM(cost_usd)` over the session's
  `llm_calls`; `job_count` counts `jobs`. `cost_usd` is a `Decimal` (FastAPI serializes it as a
  number/string); the api's client parses it with `Decimal(str(...))`.
- **Running** is job state, not task state: `queued`/`running` → true; `done`/`failed`/`cancelled`
  → false; no job → false. The query is a count on `jobs.session_id` + `status`, so it is fast.
- **The job list** lives at `GET /internal/sessions/{id}/jobs`; T-029 proxies it to the browser as
  `GET /api/v1/jobs`. It returns no objective/brief/summary.
- The routes are mounted in `app/main.py` (outside the listed files, but the only place the ai app
  mounts routers); no auth, internal port only.

## Work log

- 2026-11-11 s-20261111-0900: claimed; added the session service (purge/usage/running/jobs), the
  internal router, the API contract update and 11 tests; verified the full suite and the offline run.

## Report

### 2026-11-11 · worker s-20261111-0900

- changed:
  - `apps/ai/app/services/session_endpoints.py` (new) — purge (rows + artefact folders), usage totals, running, job list.
  - `apps/ai/app/api/v1/sessions_internal.py` (new) — the four internal endpoints.
  - `apps/ai/app/main.py` — mounts the session router.
  - `apps/ai/tests/session_endpoints/test_session_endpoints.py` (new) — 11 tests.
  - `docs/API.md` §2 — the endpoints, shapes and semantics.
- verified:
  - `pytest -q tests/session_endpoints` → `11 passed`; full suite → `112 passed, 6 skipped`; the same
    with dead HTTP/HTTPS/ALL proxies.
  - `ruff check .` → clean; `ruff format --check .` → `83 files already formatted`.
  - tests prove: purge deletes every row for the session (8 rows) and both artefact files, leaves the
    other session intact, is idempotent, and returns zeros for an unknown session; usage sums only
    the session's `llm_calls`; running covers all five states plus no-job; the job list is newest
    first with the five fields; no response contains the marker.
- issues:
  - `analyses` is absent today; the purge skips it (conditional on `to_regclass`).
  - `llm_calls` is included in the purge beyond the Done-when list (retention rule).
  - These endpoints are internal-only and unauthenticated by design; keep the ai port private.
- next: T-029 (api jobs endpoints + SSE proxy) closes Q2.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-11 · manager s-20261111-0845
- verdict: **accepted**
- checked: the worker's suite **plus two independent end-to-end probes** the manager wrote and ran
  against the **running stack** (45 checks, 0 failures).
  - `pytest -q tests/session_endpoints` → `11 passed`; the full ai suite → `112 passed, 6 skipped`
    (the same with dead proxies); `ruff check .` → clean; `ruff format --check .` → `83 files already
    formatted`.
  - **The endpoints answer**: `/usage` → the three totals and `job_count` counts the session's job ✓;
    `/running` → `{"running": false}` for a finished job ✓; `/jobs` → the session's job with
    **exactly** the five fields (`id`, `status`, `step`, `progress_pct`, `created_at`) and **no**
    objective/brief/summary ✓; an unknown session → **zeros** for both `/usage` and `/purge` ✓.
  - **The api now purges BOTH sides.** The manager created two sessions (each with a document and a
    job), deleted one through `DELETE /api/v1/session` and checked: the api's session row **gone**,
    the api's document row **gone**, the **ai's** job row **gone**, the ai's events **gone**, and the
    **file gone from disk** — while the second session's job, document, folder and session all
    **survived** ✓. A second purge returns zeros ✓ (idempotent).
  - **The audit row carries the real totals now**: `document_count 1`, **`job_count 1`** — before this
    task the api's usage call 404'd and the job count was always zero.
  - **The deferral works, live (`AD-015`).** The manager put a session past its idle deadline with a
    job still `queued`: the ai answered `{"running": true}`, and the api's janitor **deferred** — the
    session, its document and its file **all survived** the sweep. After the job was marked done, the
    next sweep took everything: the session, the document, the file and the ai's job row, with the
    audit row recording `1|1`.
- notes:
  - **The deletion order is right**: children first (`task_reports`, `task_verifications` by
    `task_id`; `tasks`, `decisions`, `job_events`, `chunks`, `llm_calls`, `jobs` by `job_id`), then
    the commit, then the artefact folders — so a crash cannot leave a half-purged session, and the
    row counts come from each `DELETE`'s own `rowcount`.
  - **`llm_calls` is purged too**, beyond the task's own list — right, because `DATA_MODEL.md` §4
    makes the ledger user-scoped and the audit row keeps the totals (T-012). The worker flagged the
    deviation.
  - **`analyses` does not exist yet** (Q4/T-040), so the purge checks `to_regclass` and deletes from
    it only when it is there — the endpoint is ready without inventing a table.
  - **These endpoints are internal and unauthenticated by design** — the session id in the path is
    the credential. The worker said so plainly: *keep the ai port private*. That is now written into
    `docs/API.md` §2, and it is the same rule the compose file already follows (the ai service is
    never published to the host).
  - **The deferral's safety depends on this endpoint being fast** — the api's timeout is 2.5 s and it
    **fails closed** (a failure means "delete"). The manager measured the round trip well inside
    that.
- next: **T-029** (the api's jobs endpoints + the SSE proxy) closes Q2.
