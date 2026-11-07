# T-028 · AI: the session endpoints the API calls (purge, running, the session's jobs)

- status: ready
- quest: Q2
- depends: T-023
- owner: -
- updated: 2026-11-08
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

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `POST /internal/sessions/{id}/purge` → `200` and `{rows_deleted, files_deleted}`; after it,
      **zero rows** for that session remain in every ai-owned table (`jobs`, `job_events`, `tasks`,
      `task_reports`, `task_verifications`, `decisions`, `chunks`, `analyses`) — a test asserts it
- [ ] the purge also removes the session's **artefact files** under `data/artifacts/{job_id}/` and
      reports the count
- [ ] `GET /internal/sessions/{id}/usage` → `{job_count, tokens_used, cost_usd}` computed from the
      `llm_calls` rows of that session; **zero** for a session with no calls
- [ ] `POST /internal/sessions/{id}/running` → `{"running": true}` while a job of that session is
      `queued` or `running`, and `{"running": false}` when it is `done`, `failed` or `cancelled` —
      all four states tested
- [ ] the session's **job list** is available (the data behind the browser-facing `GET /api/v1/jobs`):
      the jobs of that session, newest first, with `{id, status, step, progress_pct, created_at}`
- [ ] the purge is **idempotent** — a second call returns `{rows_deleted: 0, files_deleted: 0}`,
      never an error
- [ ] purging a **session that does not exist** returns `200` with zeros, not a 404 (the api calls
      it blindly)
- [ ] **no endpoint leaks user content**: the usage totals are counts and money, never a document
      text, a filename or a prompt
- [ ] the purge **does not touch another session's rows** — two sessions, purge one, the other's rows
      and files survive (a test asserts it)
- [ ] `docs/API.md` §2 lists the three endpoints with their exact shapes (it is the contract both
      sides code against)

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
