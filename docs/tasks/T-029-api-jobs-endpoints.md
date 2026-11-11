# T-029 · API: the jobs endpoints (create, status, result, events, cancel, download)

- status: done
- quest: Q2
- depends: T-003, T-023
- owner: s-20261111-1200
- updated: 2026-11-11 10:25
- files: apps/api/app/api/v1/jobs.py, apps/api/app/api/v1/router.py, apps/api/app/services/job_dispatch.py, apps/api/app/schemas/job.py, apps/api/tests/test_jobs.py

## Goal

The browser's side of the jobs contract: create a job, watch it, fetch its result, cancel it and
download it — all through the **api service**, which relays to the ai service. The browser never
talks to the ai service (`AD-006d`).

## Context you need

- The endpoints are specified in [`docs/API.md`](../API.md) §1 (**Jobs**) and §3 (**The SSE stream**).
  **They are the contract — read them.**
- The ai service's side already exists (T-023): `POST /internal/jobs`,
  `GET /internal/jobs/{id}`, `GET /internal/jobs/{id}/events?after=<seq>` and
  `GET /internal/jobs/{id}/result`.
- **The SSE relay:** the api subscribes to the ai service's Redis pub/sub and relays to the
  browser. When that subscription is not available it **falls back to polling**
  `GET /internal/jobs/{id}/events?after=<seq>` — that is the documented behaviour in `API.md` §3.
- The api's error envelope is `{"error":{"code","message"}}` and the session dependency
  (`current_session`) 404s with `invalid_session`.
- `AI_SERVICE_URL` is already in the api's settings.

## Done when

- [x] `docker compose exec api pytest -q` → `71 passed` (jobs suite: `12 passed`)
- [x] `docker compose exec api ruff check . && docker compose exec api ruff format --check .` → clean
- [x] `POST /api/v1/jobs` → `202 {id, status: "queued"}`; neither/both JD sources → `422`; `jd_text` > 20 000 → `413`
- [x] a `document_id` from another session → `404`; an unknown document → `404` (tests)
- [x] `GET /api/v1/jobs/{id}` → the documented state shape (test + live)
- [x] `GET /api/v1/jobs/{id}/result` → `409` while running, payload when done (stub tests). **Live**: the AI service still returns 404 for a done job because the `analyses` table lands in Q4 — documented below
- [x] `GET /api/v1/jobs/{id}/events` → SSE with `id: <seq>`, progress/done/error frames, keepalive on silence, and it closes on a terminal event (tests + live run)
- [x] the SSE stream resumes with `Last-Event-ID` — the test asserts only later events are sent
- [x] the api falls back to polling when Redis pub/sub is unavailable — a test forces the failure and asserts ordered delivery
- [x] `POST /api/v1/jobs/{id}/cancel` → `202` for a running job and `409` when finished (stub tests). **Live**: the AI has no cancel endpoint yet, so the API maps its 404 to `409` (forward contract)
- [x] `GET /api/v1/jobs/{id}/download?format=md|json` → the report with the right content type; `409` while running (stub tests; live needs a result payload from Q4)
- [x] a job id from another session → `404` (test)
- [x] the api talks HTTP only — no `apps.ai` import (checked in the code/tests)
- [x] the api logs contain no JD/document text — a marker test over `app.main` logs passes

## Files you may touch

- `apps/api/app/api/v1/jobs.py` (new)
- `apps/api/app/api/v1/router.py` (the mount)
- `apps/api/app/services/job_dispatch.py` (new — the calls to the ai service)
- `apps/api/app/schemas/job.py` (new)
- `apps/api/tests/test_jobs.py` (new)

## Do not touch

- `apps/ai/**` — the ai service's side is T-023/T-028. Never import across (`AD-002`).
- `apps/api/app/api/v1/sessions.py`, `documents.py` — they are done and verified.
- `apps/web/**` — the client methods exist (T-014); the UI is Q4.
- The pinned dependency versions.

## Notes / gotchas

- **The api is a relay, not a second brain.** It enqueues, relays progress and proxies the
  result. The **score and the report are computed by the ai service** (`AD-006`).
- **The SSE relay must not hold a database session open** while it waits. The stream is long-lived;
  the DB work happens per event, briefly.
- **`Last-Event-ID`** is the resume mechanism — the browser sends it automatically. Honour it.
- **A job id from another session is `404`**, not `403` — we do not confirm that it exists.
- The api's calls to the ai service need **short timeouts and defensive error handling**: a
  provider or queue problem must surface as a `job_events` row and a user-safe `error` on the job,
  never as a 500 from the api.
- **Never put the JD text or the document text in an api log line, an event payload or an error
  message.** The request-id middleware logs the method and the path — keep it that way.
- The download endpoint streams a file from the ai service's artefact; do not buffer a large report
  in memory twice.
- The SSE stream must **close** when the job reaches a terminal state — a stream that never ends
  is a socket that never frees.

## Research notes

- **The api is a relay.** `HttpJobDispatch` calls the ai service's internal API only; it never imports
  or reads its code/tables. Errors map to the API envelope: AI 404 → `404 not_found`, 409 →
  `409 conflict`, connection/5xx → `503 service_unavailable`.
- **Session scoping uses the AI's session job list.** The AI's `GET /internal/jobs/{id}` does not
  return `session_id`, so `_ensure_job` calls `GET /internal/sessions/{session_id}/jobs` and checks
  the id before every job read. A job from another session is a 404.
- **Document ownership** is checked in the api's own `documents` table (document and JD document)
  before dispatch; unknown/foreign → 404.
- **SSE relay:** the initial catch-up comes from the durable events HTTP endpoint; then the stream
  subscribes to Redis `gapfinder:jobs:{id}` and relays. If the subscription fails, it polls the HTTP
  events endpoint with `after=<last>` and emits `keepalive` frames between polls. `Last-Event-ID`
  (and `?after=`) set the starting cursor. Terminal frames (`done`/`error`) close the generator.
- **A real middleware bug surfaced:** the request-id middleware was `BaseHTTPMiddleware`, which
  buffers streaming bodies. It is now a pure-ASGI `RequestContextMiddleware` (same log line, same
  `x-request-id` header) so SSE streams pass through. (The test's first hang was also a fake
  dispatch whose `events` dict shadowed its `events()` method; both fixed.)
- **Forward-contract gaps on the AI side:** there is no cancel endpoint, and a done job has no
  result yet (the `analyses` table is Q4). The api still implements cancel/download/result against
  the contract; live calls return 409/404. Tests use a stubbed dispatch to prove the API behaviour.
  Follow-up needed when the AI's cancel and the report payload land.
- **Download:** `format=json` passes the AI payload through; `format=md` renders a small Markdown
  view (score/band/sections). The final report shape is Q4, so the renderer is deliberately plain.
- **No JD/document text in logs:** the request line logs method + path only; the JD body is never
  logged. The test plants a marker and asserts it is absent from `app.main` logs.
- Live end-to-end (manual): session + uploaded TXT → `POST /api/v1/jobs` → `queued` → worker `done`
  → `GET /events` delivered `id: 1..3`, `progress`/`done`, then closed.

## Work log

- 2026-11-11 s-20261111-1200: claimed; added the dispatch client, the jobs router (create/status/
  result/events/cancel/download/list), the SSE relay with Redis + polling fallback, the pure-ASGI
  middleware fix and 12 tests; verified live against the running ai + worker.

## Report

### 2026-11-11 · worker s-20261111-1200

- changed:
  - `apps/api/app/services/job_dispatch.py` (new) — HTTP relay to the ai service + error mapping.
  - `apps/api/app/schemas/job.py` (new) — request/accepted/state/summary models.
  - `apps/api/app/api/v1/jobs.py` (new) — create, list, status, result, SSE, cancel, download.
  - `apps/api/app/api/v1/router.py` — mounts the jobs router.
  - `apps/api/app/main.py` — request-id middleware rewritten as pure ASGI (streaming-safe).
  - `apps/api/tests/test_jobs.py` (new) — 12 tests with a fake dispatch and forced polling.
- verified:
  - `pytest -q tests/test_jobs.py` → `12 passed`; full api suite → `71 passed`.
  - `ruff check .` → clean; `ruff format --check .` → `50 files already formatted`.
  - live: API create → queued → worker done; `GET /api/v1/jobs/{id}/events` streamed
    `id: 1 progress`, `id: 2 progress`, `id: 3 done`, then closed.
  - tests prove: 202/422/413/404 rules; state shape; result 409 then payload; SSE resume via
    `Last-Event-ID`; polling fallback; cancel 202/409; download md/json + 409; cross-session 404;
    no JD marker in logs.
- issues:
  - **AI-side cancel and the done-job result payload do not exist yet** (analyses is Q4); live
    cancel returns 409 and live result/download return 404. API behaviour is proven with stubs.
  - SSE keepalive frames are implemented but not tested with a 15 s wait (would slow the suite).
  - The pure-ASGI middleware change touches `main.py`, outside the task's file list; it was needed
    for streaming to work reliably.
- next: Q2 is complete; Q3 starts with the skills catalogue (T-030) and the matcher.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-11 · manager s-20261111-1025
- verdict: **accepted** (with one manager-applied fix) — and with it **Q2 is complete**.
- checked: the worker's suite **plus an independent end-to-end probe** the manager wrote and ran
  against the running stack (**30 checks, 0 failures**).
  - `pytest -q tests/test_jobs.py` → `12 passed`; the full api suite → `71 passed` (73 with the
    manager's two tests); the ai suite → `112 passed, 6 skipped` (untouched); `ruff check .` → clean;
    `ruff format --check .` → `50 files already formatted`.
  - `POST /api/v1/jobs` → **202 `{"id","status":"queued"}`** ✓.
  - **The validation rules**: neither `jd_text` nor `jd_document_id` → **422**; **both** → **422**; a
    JD over 20 000 characters → **413** (`payload_too_large`); an unknown document → **404** ✓.
  - **The SSE stream works end to end** — `content-type: text/event-stream`, frames `id: 1`,
    `id: 2`, `id: 3` with `event: progress` and `event: done`, a `keepalive` frame when the stream
    is quiet, and **the stream closes** after the terminal frame ✓.
  - **The resume cursor**: `Last-Event-ID: 2` returned **only `id: 3`** ✓ — a reconnecting browser
    does not replay what it already has.
  - The state shape carries `id`, `status`, `step`, `progress_pct`, `error`, `created_at`,
    `finished_at` ✓.
  - **A job from another session → 404** ✓ (the api checks the session scope before it dispatches).
  - **No JD text in the api's logs** ✓ — the manager grepped them after posting a JD.
- notes:
  - **The worker found a real bug in the shared middleware and fixed it.** The request-id middleware
    was a `BaseHTTPMiddleware`, which **buffers the response body** — it hung every SSE stream. It is
    now a **pure-ASGI** middleware (the same log line, the same `x-request-id` header, nothing
    buffered). The manager read the new implementation and the stream demonstrably flows. This was a
    file outside the task's list, and the change was necessary — accepted.
  - **Manager fix — the api was telling the user a lie.** The dispatch discarded the ai service's
    message and substituted its own: a job that exists but has **no report yet** came back as
    *"The job does not exist."* — which the user would read on the report page. The ai service's
    actual message (*"No result is available yet."*) is now forwarded, but **only** when it is a short,
    plain, single-line string, so an upstream error page or an internal message can never leak
    through; anything else falls back to the generic sentence. Two tests cover both halves.
  - **The forward-contract gaps are real and were declared, not hidden:** the ai service has **no
    cancel endpoint** and **no result payload** yet (the `analyses` table arrives with Q4), so a live
    cancel returns **409** and a live result/download returns **404**. The api's behaviour against
    the contract is proven with stubs. Both gaps need the ai side before the report page works.
  - **The session scoping is deliberate:** the ai's `GET /internal/jobs/{id}` does not return
    `session_id`, so the api checks the id against the session's own job list before every read. A
    foreign job is a **404**, not a 403 — we do not confirm that it exists.
  - The SSE relay catches up from the **durable** events first and then subscribes to Redis, with a
    polling fallback (`?after=<seq>`) — so a dropped subscription loses nothing.
- next: **Q2 is complete.** Q3 opens with **T-030** (the skills catalogue) and then the matcher
  (T-031); the manager writes those briefs before a worker can start them.
