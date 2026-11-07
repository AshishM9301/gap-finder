# T-023 · Queue + worker + job_events + Redis pub/sub + SSE

- status: ready
- quest: Q2
- depends: T-003, T-004
- owner: -
- updated: 2026-11-08
- files: apps/ai/app/queue/**, apps/ai/app/worker.py, apps/ai/app/api/v1/**, apps/ai/app/events/**, apps/ai/alembic/**, apps/ai/tests/queue/**, apps/ai/pyproject.toml

## Goal

A job is created, **queued**, picked up by a **worker**, and its progress is visible **live**:
every step appends a `job_events` row and publishes on Redis, and the browser's SSE stream shows
the job moving. Long work never runs inside a request.

## Context you need

- The tables are `jobs` and `job_events` in [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2 — with
  `seq` monotonic per job (that is the **SSE cursor**) and a `payload` that is **never user
  content**.
- The endpoints are in [`docs/API.md`](../API.md) §2 — `POST /internal/jobs`, `GET /internal/jobs/{id}`,
  `GET /internal/jobs/{id}/events?after=<seq>`, `GET /internal/jobs/{id}/result`.
- The queue is **Redis** (the `redis` service is already running in the compose stack). `arq` is
  pinned and `redis==5.3.1` is the client (`arq 0.28.0` requires `redis<6`).
- **The browser-facing stream is SSE** and the **api ↔ ai hop** is Redis pub/sub. The API polls
  `GET /internal/jobs/{id}/events?after=<seq>` when its pub/sub connection is down — implement that
  endpoint properly, it is the fallback.
- The AI service owns its **own** Alembic project (`alembic_version_ai`) — `AD-012`.

## Done when

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `docker compose exec ai alembic upgrade head && docker compose exec ai alembic current` → the
      new revisions applied in `alembic_version_ai`; `downgrade base` → `upgrade head` → both
      directions work
- [ ] `jobs` and `job_events` exist with the columns and indexes of `DATA_MODEL.md` §2
- [ ] `POST /internal/jobs` → `202` and a `queued` job row; the job id is the **Redis queue payload**
- [ ] a worker picks the job up, sets it to `running`, and finishes it as `done` (or `failed` with a
      user-safe `error` and the detail in a `job_events` row)
- [ ] **`seq` is monotonic per job** and has no gaps — a test creates several events and asserts
      `1, 2, 3…` (it is the SSE cursor; a gap would break a resuming client)
- [ ] every step appends a `job_events` row **and** publishes on Redis — a test with a subscriber
      sees the same event it saw in the table
- [ ] `GET /internal/jobs/{id}/events?after=<seq>` returns the events **after** that sequence number
      — the resume path a reconnecting client uses
- [ ] the SSE stream on the **browser-facing** side (proxied by the api) sends `id: <seq>`, a
      `progress` event per step, a `done` event at the end, an `error` event on failure, and a
      `keepalive` every 15 s of silence; the stream **closes** when the job reaches a terminal state
- [ ] **no event or payload contains user content** — a test asserts that a document's text never
      appears in any `job_events` row or in any published message (the message is a user-safe label)
- [ ] the worker is **crash-safe**: a job whose worker died stays `running` with a **lease**, and a
      sweeper returns it to `queued` with `attempt + 1` (tested by faking the death)
- [ ] a job that fails **twice** is not retried forever — it ends `failed` with a diagnosis, and the
      report explains the retry policy
- [ ] the worker is started as its **own process** (`arq`), not inside the FastAPI app — the api
      service must not import the ai service's code (`AD-002`)
- [ ] **no test makes a network call to a provider** — the suite runs with no API keys

## Files you may touch

- `apps/ai/app/queue/**` (the enqueue, the worker, the lease/sweeper)
- `apps/ai/app/worker.py` (the `arq` entrypoint)
- `apps/ai/app/events/**` (the writer, the publisher, the SSE endpoint)
- `apps/ai/app/api/v1/**` (the internal endpoints)
- `apps/ai/alembic/**` (the `jobs` and `job_events` revisions)
- `apps/ai/tests/queue/**`
- `apps/ai/pyproject.toml` (tool config only)

## Do not touch

- `apps/api/**` — the api service's side of the jobs contract is **T-029**. This task is the ai
  service's side; do not add endpoints to the api.
- `apps/ai/app/llm/**` (T-020), `apps/ai/app/parsers/**` (T-021), `apps/ai/app/retrieval/**`
  (T-022).
- The pinned dependency versions.

## Notes / gotchas

- **The `jobs` table is written by the worker, not by the API.** The api posts to
  `POST /internal/jobs`; the worker creates the row and moves it through the states. Decide where
  the row is created and say so in the report — either way, exactly one writer per column.
- **`seq` must be assigned under a lock** (or per job) — two concurrent writers would produce
  duplicate cursors and the browser would replay or skip events.
- **Redis pub/sub is not durable.** The events are durable in the table; the pub/sub is only the fast
  path. A client that misses a message catches up with `?after=<seq>`.
- **The `job_events.message` is a user-safe label** — "Requirements extracted", not the requirements.
- **Never log the job's content** — the ai service's formatter already drops unknown keys and logs
  an exception's type only.
- `arq` needs the `redis` service to be up; the worker must **fail loudly** if it is not, and must
  not silently drop jobs.
- The lease and the sweeper are what stop a crashed worker from leaving a job stuck in `running`
  forever — that is also what the janitor-adjacent cleanup in Q4 will lean on.
- **A committed migration is frozen** — `0001_llm_calls.py` is applied; new tables go in a new
  revision, in the `alembic_version_ai` table.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
