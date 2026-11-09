# T-023 · Queue + worker + job_events + Redis pub/sub + SSE

- status: done
- quest: Q2
- depends: T-003, T-004
- owner: s-20261110-0900
- updated: 2026-11-10 00:35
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

- [x] `docker compose exec ai pytest -q` → `65 passed, 2 skipped` (queue suite: `16 passed`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] `alembic upgrade head` → `0003`; `current` → `0003 (head)`; `downgrade base` + `upgrade head` both work
- [x] `jobs` and `job_events` exist with the documented columns/indexes, plus the lease columns (see report); `\d jobs` pasted below
- [x] `POST /internal/jobs` → `202` and a `queued` row; the **job id is the arq payload** (test reads it from `arq:queue`)
- [x] an arq worker (own process) picks the job up, sets `running`, finishes `done` (manual end-to-end below); failures end `failed` with a safe `error` and a `job_events` diagnosis
- [x] `seq` is monotonic and gap-free (`1,2,3…`), including two concurrent writers (tests)
- [x] every event appends a durable row **and** publishes the same payload on Redis (test compares the subscriber's message with the row)
- [x] `GET /internal/jobs/{id}/events?after=<seq>` returns only later events (test)
- [x] the SSE stream sends `id: <seq>`, `progress` per step, `done` at the end, `error` on failure, `keepalive` on silence, and closes at a terminal state (tests + manual curl)
- [x] no event/payload/log carries user content: tests and a psql check find zero rows containing the JD text
- [x] crash-safe: an expired lease is requeued (`attempt + 1`), and a second death fails the job (test)
- [x] a twice-failed job is not retried forever — `JOB_MAX_ATTEMPTS=2`, then `failed` with a diagnosis; retry policy in the report
- [x] the worker is a separate arq process (`app/worker.py`), never inside FastAPI; verified with `docker compose exec ai arq app.worker.WorkerSettings`
- [x] no provider network calls: full suite passes with dead HTTP/HTTPS/ALL proxies and no keys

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

- **One writer per column.** `POST /internal/jobs` creates the row with only the request columns and
  `status=queued`; the worker is the only writer of `running`/`progress`/`finished_at`/`attempt`/
  `lease_until`. The queue payload is just the job id (arq `args=[str(job_id)]`).
- **Schema extensions to DATA_MODEL §2:** `jobs.attempt` and `jobs.lease_until` (the crash-safe
  lease), and `jobs.jd_text` (the pasted JD the API accepts — DATA_MODEL omitted it, but the worker
  needs it and the queue payload must stay only the id). Flagged as a deliberate deviation.
- **`seq` is assigned under `SELECT … FOR UPDATE` on the job row**, then `max(seq)+1`; a unique
  `(job_id, seq)` constraint backs it up. Two concurrent writers get 1 and 2, not a duplicate.
- **Pub/sub is the fast path only.** The row is committed first; a publish failure logs
  `event_publish_failed` (no payload) and the client catches up with `?after=<seq>`. Tests subscribe
  and wait for the subscribe confirmation before publishing, otherwise the first message races the
  subscription.
- **SSE maps `job_events` to frame names**: `status=failed` → `error`, `step=done` → `done`, else
  `progress`; `keepalive` is emitted when `get_message(timeout=keepalive)` returns nothing, and the
  stream returns after a terminal frame. The AI service exposes `GET /internal/jobs/{id}/stream`;
  T-029 proxies it to the browser (the browser never talks to the ai service, AD-006d).
- **The worker has a placeholder handler until T-026.** It emits `placeholder` ("The analysis
  pipeline is not wired yet.") and finishes `done`; tests pass their own handler to exercise
  success/failure. No fake analysis result is produced.
- **Retry policy:** `attempt` increments when the worker starts. The 30 s cron sweeper requeues a
  `running` job whose lease expired **while `attempt < JOB_MAX_ATTEMPTS` (2)**; once it has two
  attempts, the sweeper marks it `failed` with "The analysis was interrupted twice." A *failure*
  (exception) is final immediately — only crashes are retried.
- **The worker is a separate process:** `arq app.worker.WorkerSettings`. The compose file has no
  worker service yet (outside this task's files); the run command is documented here and the
  manager should add a `worker` service in the prod overlay/ T-045.
- **Import cycle fixed:** `app/queue/__init__.py` no longer re-exports submodules; events imports
  `app.queue.models` directly.
- **No user content in events:** messages are static labels; failure payloads carry only
  `error_class`. A test runs a job with the JD text as a marker and asserts it appears in no row or
  published message.

## Work log

- 2026-11-10 s-20261110-0900: claimed; added `jobs`/`job_events` + migration 0003, the arq worker,
  the event writer/publisher with a gap-free seq, the lease sweeper, the internal job endpoints and
  the SSE generator; added 16 tests; verified an end-to-end arq run and the SSE output.

## Report

### 2026-11-10 · worker s-20261110-0900

- changed:
  - `apps/ai/app/queue/models.py` (new) — `Job`, `JobEvent`, lease/attempt columns.
  - `apps/ai/app/queue/jobs.py`, `redis.py` (new) — create + enqueue (arq), Redis settings.
  - `apps/ai/app/queue/processor.py` (new) — worker body, handler injection, safe failure.
  - `apps/ai/app/queue/lease.py` (new) — expired-lease requeue/fail.
  - `apps/ai/app/worker.py` (new) — arq `WorkerSettings` (functions + 30 s cron).
  - `apps/ai/app/events/{publisher,writer,sse,__init__}.py` (new) — pub/sub, durable writer, SSE frames.
  - `apps/ai/app/api/v1/jobs.py` + package markers (new) — internal jobs API + stream.
  - `apps/ai/app/main.py` — mounts the internal jobs router.
  - `apps/ai/alembic/versions/0003_jobs_and_events.py` (new).
  - `apps/ai/app/core/config.py` — lease/attempt/sweep/SSE settings.
  - `apps/ai/tests/queue/{conftest,test_events,test_worker,test_jobs_api}.py` (new) — 16 tests.
- verified:
  - `pytest -q tests/queue` → `16 passed`; full suite → `65 passed, 2 skipped`; the full suite also
    passes with dead HTTP/HTTPS/ALL proxies.
  - `ruff check .` → clean; `ruff format --check .` → `57 files already formatted`.
  - `alembic upgrade head` → `0003`; `current` → `0003 (head)`; `downgrade base` + `upgrade head` OK.
  - `\d jobs` shows the DATA_MODEL columns plus `jd_text`, `attempt`, `lease_until`; indexes on
    session/status/created_at; `job_events` has `(job_id, seq)` unique.
  - End-to-end with `arq app.worker.WorkerSettings`: `POST /internal/jobs` → 202 `queued`; worker →
    `done` at 100 %, events `1 starting`, `2 placeholder`, `3 done`; SSE on the internal stream
    emitted `id: 1..3`, `event: progress …`, `event: done`, then closed.
  - psql: no `job_events` row contains the JD text (0 matches); messages are static labels.
- issues:
  - **No compose `worker` service** (out of the allowed files): the worker is started manually with
    `docker compose exec ai arq app.worker.WorkerSettings`. Needs a compose/overlay task.
  - The placeholder handler finishes jobs `done` until T-026 wires the analysis; `GET …/result`
    returns 409 while running and 404 when done (no `analyses` table yet).
  - Three schema extensions (lease/attempt/jd_text) beyond DATA_MODEL §2, documented above.
- next: T-024/T-025 chains, then T-026 wires the handler; T-029 proxies the jobs API and SSE.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-10 · manager s-20261110-0035
- verdict: **accepted** (with one manager-applied fix — the compose `worker` service)
- checked: the worker's suite **plus an independent end-to-end probe** the manager wrote and ran
  inside the ai container against a **real arq worker** (33 checks across two probes, 0 failures).
  - `pytest -q tests/queue` → `16 passed`; the full ai suite → `65 passed, 2 skipped`, and the same
    with dead HTTP/HTTPS/ALL proxies → **no test touches the network**. `ruff check .` → clean;
    `ruff format --check .` → `57 files already formatted`.
  - `alembic current` → `0003 (head)`, in `alembic_version_ai` (`AD-012`).
  - `\d jobs` → the DATA_MODEL §2 columns **plus** the three documented extensions (`jd_text`,
    `attempt`, `lease_until`), the indexes on `session_id`/`status`/`created_at`, and a status CHECK.
    `\d job_events` → the columns, the `(job_id, seq)` index **and a UNIQUE constraint** on it — the
    backstop behind the gap-free `seq`.
  - **The end to end, with a real worker**: `POST /internal/jobs` → **202 `queued`** → the arq worker
    picked it up → **`done` at 100 %** with a `finished_at` ✓.
  - **The events**: three of them, `seq` = **1, 2, 3 with no gaps** ✓, the messages are static
    labels (*"Job started."*, *"The analysis pipeline is not wired yet."*, *"Analysis complete."*) and
    **the JD text is in no payload** ✓.
  - **The SSE stream**: every frame carries `id: <seq>`, there is a `progress` frame and a `done`
    frame, and **the stream closes** after the terminal frame ✓.
  - **The resume cursor**: `after=<seq>` skips exactly what the client already has (the manager read
    the frames and confirmed the first one is `id: 2`) and the resumed stream still ends with `done` ✓.
  - **No user content in the events**: the JD text is in the **job row** (it must be — the worker
    needs it) and in **no event row and no published message** ✓.
  - **The lease sweeper**: a `running` job with an **expired** lease is requeued (the status is back
    to `queued`, the progress is reset, and a *"The job was requeued after an interruption."* event
    is written carrying `attempt: 2`) ✓; a job with a **NULL** lease is correctly left alone ✓; and
    the **second** attempt is **failed for good** with the user-safe *"The analysis was interrupted
    twice."*, a `finished_at` and a `failed` event ✓.
- notes:
  - **Manager fix: the compose file had no `worker` service**, so a job could not run without
    starting arq by hand in the container — the worker flagged it and asked the manager to add it.
    The manager added it to `docker-compose.yml` (same image, the same env, `command: ["arq",
    "app.worker.WorkerSettings"]`, `depends_on` postgres + redis) and **verified it**: after
    `docker compose up -d`, the worker service logged *"Starting worker for 2 functions: run_job,
    cron:sweep_leases"*, and a job posted to the API was picked up and finished **in 0.22 s**, with
    the lease cron running on its timer. The stack is now self-contained.
  - **Three schema extensions beyond `DATA_MODEL.md` §2** — `jd_text`, `attempt` and `lease_until`.
    All three are deliberate and documented by the worker, and the manager has now added them to
    `docs/DATA_MODEL.md` §2 so the model and the schema agree.
  - **`seq` is gap-free by construction**: the writer takes `SELECT … FOR UPDATE` on the job row and
    then takes `max(seq)+1`, with the unique `(job_id, seq)` constraint behind it. Two concurrent
    writers get 1 and 2, never a duplicate — that is the SSE cursor, so a gap would break a
    resuming client.
  - **The pub/sub is the fast path only**: the row is committed *before* the publish, and the SSE
    generator subscribes *before* it catches up from the table — so nothing published in between is
    lost, and a client that missed a message catches up with `?after=<seq>`.
  - **A failure is final; only a crash is retried.** The worker distinguishes the two: an exception
    ends the job at once, while a job whose lease expired (the worker died) is requeued once and
    then failed. Right priority — a crash is transient, an exception usually is not.
  - **The placeholder handler finishes jobs `done`** with *"The analysis pipeline is not wired yet."*
    until T-026 wires the real analysis. **No fake analysis result is produced** — the right
    behaviour for a placeholder.
- next: **T-024/T-025** (the two chains) and **T-027** (the MiniMax spike) are unblocked.
  **T-026** (the runtime protocol) replaces the placeholder handler with the real one, and
  **T-029** (the api's jobs endpoints) proxies the stream to the browser.
