# T-029 · API: the jobs endpoints (create, status, result, events, cancel, download)

- status: ready
- quest: Q2
- depends: T-003, T-023
- owner: -
- updated: 2026-11-08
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

- [ ] `docker compose exec api pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec api ruff check . && docker compose exec api ruff format --check .` → clean
- [ ] `POST /api/v1/jobs` with `{document_id, jd_text}` → `202` and `{id, status: "queued"}`; with
      **neither** `jd_text` nor `jd_document_id` → `422`; with **both** → `422`
- [ ] `jd_text` longer than **20 000 characters** → `413`
- [ ] a `document_id` from **another session** → `404` (never `403`)
- [ ] a `document_id` that does not exist → `404`
- [ ] `GET /api/v1/jobs/{id}` → `{id, status, step, progress_pct, error?, created_at, finished_at}`
- [ ] `GET /api/v1/jobs/{id}/result` → `409` while the job is still running, and the report payload
      when it is `done`
- [ ] `GET /api/v1/jobs/{id}/events` → an **SSE** stream: `id: <seq>` per event, a `progress`
      event per step, `done` at the end, `error` on failure, a `keepalive` every 15 s of silence,
      and the stream **closes** on a terminal state
- [ ] the SSE stream **resumes**: a client that reconnects with `Last-Event-ID: <seq>` gets the
      events **after** that seq and nothing it already had
- [ ] the api **falls back to polling** when the pub/sub subscription is unavailable, and the stream
      still delivers the events in order (tested by disabling the subscription)
- [ ] `POST /api/v1/jobs/{id}/cancel` → `202`-or-`200` when it cancels a running job; `409` when the
      job is already finished
- [ ] `GET /api/v1/jobs/{id}/download?format=md|json` → the report as a file, with the right content
      type; `409` while the job is running
- [ ] **no job endpoint leaks another session's data** — a job id from another session → `404`
- [ ] **the api never imports the ai service's code** (`AD-002`) and never reads its tables
      (`AD-005`) — it talks HTTP only
- [ ] the api's logs contain **no document text and no JD text** — a test asserts it (the request
      line carries the method and the path, nothing else)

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
