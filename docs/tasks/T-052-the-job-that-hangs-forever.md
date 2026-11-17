# T-052 · A job whose queue message is lost can hang forever

- status: ready
- quest: Q5
- depends: T-051
- owner: -
- updated: 2026-11-17
- files: apps/ai/app/queue/lease.py, apps/ai/app/queue/jobs.py, apps/ai/app/queue/processor.py, apps/ai/app/api/v1/jobs.py, apps/ai/tests/queue/**, docs/tasks/T-052-the-job-that-hangs-forever.md, docs/tasks/README.md

## Goal

**A job that can never run must say so.** A job row that says `queued` while its arq message is
gone is invisible forever: the page says *"Running — the report appears here when the analysis
finishes"* and nothing ever moves it. The sweeper must notice, the job must end in a **terminal
state with a fixed, user-safe sentence**, and the api must be able to say *why*.

## Context you need

- **The enqueue is guarded at creation.** `apps/ai/app/api/v1/jobs.py:82-89`: if `enqueue_job` fails,
  the row is marked `failed` with *"The queue is unavailable."* and the api answers **503**. That
  path is correct.
- **The gap is a message lost *after* creation.** Redis restarted, its volume was reset, or the
  worker was down when the message was consumed: the row stays `queued` and there is no message
  left to deliver it.
- **The sweeper does not cover it.** `apps/ai/app/queue/lease.py` (`sweep_expired_leases`) requeues
  a job whose **lease** expired while it was **running** — once, then fails it (*"The analysis was
  interrupted twice."*). A job that never started has no lease and is never touched.
- **The evidence is in the database today.** The `jobs` table holds **130** rows in `queued` state
  whose sessions are gone — every one of them a job that will never run. (They came from the ai
  test suite, which writes into the live dev database — that is a separate backlog item.)
- **The user-visible symptom**: the report page polls a job that will never move. There is no
  timeout and no failure, so the loader spins forever.

## Done when

- [ ] **a `queued` job with no live queue message is picked up by the sweeper** — the sweeper
      re-enqueues it, and the job ends `done` (or `failed` with a fixed sentence) instead of
      hanging → `docker compose exec -T ai pytest -q tests/queue` → green
- [ ] **the sweeper never touches a job that is in the queue or already running** → same command
- [ ] **a job that cannot be run ends in a terminal state with a fixed, user-safe sentence** (no
      document text, no internal detail) → same command
- [ ] **the api's status endpoint says the queue lost the job** (a state the page can show) →
      `docker compose exec -T api pytest -q` → green
- [ ] **the whole ai suite is green** → `docker compose exec -T ai pytest -q` → all pass, no new
      skips · `docker compose exec -T ai ruff check .` + `ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/queue/lease.py` (the sweeper), `apps/ai/app/queue/jobs.py` (the enqueue),
  `apps/ai/app/queue/processor.py` (the terminal state)
- `apps/ai/app/api/v1/jobs.py` (the status shape)
- `apps/ai/tests/queue/**`

## Do not touch

- `apps/api/app/api/**` — the api's contract (`docs/API.md` §1) only changes if the manager says so.
- `apps/ai/app/chains/**`, `apps/ai/app/scoring/**` — not this task.
- The pinned dependency versions.
- `data/**` — the runtime's, and it holds user data.

## Notes / gotchas

- **The sweeper runs every 30 s** (`cron(sweep_leases, second={0, 30})`) and must stay cheap: one
  indexed query over the `queued` rows, nothing per job.
- **Do not re-enqueue a job that is already in the queue.** A duplicate delivery would run the
  pipeline twice and spend twice. The arq queue's own membership is the authority.
- **The enqueue must stay injectable** (`sweep_expired_leases(*, enqueue=…)`, the shape T-033
  introduced) — a test that enqueues into the **live** queue races the running worker, which is
  how a sweeper test failed 3 times in 5.
- **The failure sentence is fixed** and the error's **class** only — the same rule the worker logs
  now follow (T-051).

## Research notes

- The 130 orphan `queued` rows: `select count(*) from jobs where not exists (select 1 from sessions
  s where s.id = jobs.session_id)` → **130**, all `status='queued'`, created between 2026-11-16
  06:55 and 11:19 UTC — the window in which the ai test suite was running.
- `docker compose exec -T redis redis-cli LLEN arq:queue` → **0** while those rows are `queued`:
  the rows and the queue disagree, which is exactly the state nothing repairs.

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
