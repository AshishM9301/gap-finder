# T-083 · The late polish must not hold the worker

- status: ready
- quest: Q7
- depends: T-071, T-082
- owner: -
- updated: 2026-11-26
- files: apps/ai/app/queue/processor.py, apps/ai/app/services/pipeline.py, apps/ai/app/queue/, apps/ai/tests/queue/, apps/ai/tests/analysis/, docs/API.md

## Goal

The **late pass** (T-071: `run_late_checks` — the narrative polish and the optional critic) must not
**block the queue**. Today the worker runs it inside `process_job`, *after* the `done` event, so a
slow model keeps the worker busy and every later job waits. On a **local** model (Q7) a 32-bit
reasoning model can take minutes to polish one paragraph. **The report is already served; the queue
must move on.**

## Context you need

- `apps/ai/app/queue/processor.py` — `process_job`, `late_checks`, the `late_models`, and the
  `try/except` around `run_late_checks` (a late failure is logged by **class** and never fails a
  `done` job); `cron:sweep`, the **lease**, the lost-job sweeper (T-052), `requeue`.
- `apps/ai/app/services/pipeline.py` — `run_late_checks`, `_drop_late_rows`, `SENIORITY_NOTE`, the
  checks that a purged session is never resurrected, and that the late rows are taken with it.
- The **arq** worker (T-023): `run_job`, `cron:sweep`, **`job_lease_seconds`**, the lease sweeper,
  requeueing **once**, `AD-015`, and `POST /internal/sessions/{id}/purge` (T-028).
- `apps/ai/tests/queue/test_worker.py` — **the known timing flake** in this repo:
  `test_a_long_handler_keeps_its_lease` (a 3-second lease, a 1-second heartbeat, a 2.2-second
  handler, asserting the renewal past `started + 3.5 s`). **Do not weaken it**; if it fails under
  load, report it, do not "fix" it by loosening the assertion.
- **T-070**: the `scan_diagnostics` row is written **before** this pass and is unaffected; and
  T-070's purge race is already handled (`_drop_late_rows`).

## Done when

- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips; `ruff check .` and
      `ruff format --check .` → clean
- [ ] **a slow model does not hold the worker**: with a model that answers after N seconds, a
      second job starts and finishes while the first job's late pass is still in flight → a test
      with a slow injected model
- [ ] **a late failure never fails a done job**, still; a late failure is logged by **class**,
      never the message; the `done` event has already been emitted before the late pass starts
- [ ] **the privacy promise is unchanged**: a session purged while a late call is in flight leaves
      nothing behind — no `llm_calls` row, no re-created `analyses` row, no re-created
      `scan_diagnostics`, nothing re-enqueued (`_drop_late_rows`, T-028/T-080) → tests
- [ ] **the ledger still records every late call** with its own step name (`narrative`, `critic`)
      and exactly one row per call; `/admin/usage` still adds up (T-070)
- [ ] **`score_stability` is unaffected**; nothing about the late pass changes a number
- [ ] `scripts/check-drift.ps1` → no drift

## Files you may touch

- `apps/ai/app/queue/processor.py`, `apps/ai/app/services/pipeline.py`
- `apps/ai/app/queue/**`
- `apps/ai/tests/queue/**`, `apps/ai/tests/analysis/test_late.py`
- `docs/API.md` (only if the timing contract's wording needs it)

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**`, `apps/ai/app/analysis/**`, `apps/ai/app/
  evaluation/**`, `apps/ai/app/llm/**` (that is T-082's), `apps/api/**`, `apps/web/**`
- **The late pass's promises**: `AD-006`, no number moves; the late prose is a polish; `failed_
  checks`/`low_confidence` may change, nothing else
- `tests/queue/test_worker.py::test_a_long_handler_keeps_its_lease` — never loosen it; if it is
  flaky, **say so** in the report (it is a known flake in this repo) and prove it passes alone
- The pinned dependency versions

## Notes / gotchas

- **Which mechanism?** The manager has not chosen; pick one and justify it. Options: a separate
  **arq queue** for the late pass; `asyncio.create_task(...)` on the worker (and a hook so it is
  not cancelled at shutdown); a **fire-and-forget** second arq job with its own lease; or a
  **timeout** on the late call (`asyncio.wait_for`) — noting that a timed-out call may still cost
  money and must still record **one** ledger row, with what it knows. The smallest change that
  satisfies the boxes wins.
- **`_drop_late_rows` runs after the late call**; moving the work off the job's coroutine must not
  lose the purge-race cleanup. If the late work becomes a separate job, its cleanup must still
  run on a session that no longer exists.
- **Do not make the report wait** — that is what T-071 removed. The user must not see any
  difference except a faster queue.
- **A local model is slow** (a 32-bit reasoning model can take minutes); the late pass is where
  that pain would land, which is why this task exists.

## Research notes

- **T-071** (accepted): `process_job` calls `run_late_checks` after `done`, inside the job; a late
  failure is caught and logged; `context.late_models` carries injected test models; production uses
  the registry. `test_a_job_that_is_not_done_gets_no_late_call`, `test_a_rejecting_critic_lands_
  after_the_response`, `test_the_late_polish_changes_only_the_prose`, `test_the_late_narrative_
  uses_manager_fast` exist.
- **T-052**: `cron:sweep`, the lease, the lost-job sweeper, requeue once. A job whose message is
  lost fails with a fixed sentence; a queued row is not evidence of a message.
- **T-028**: the api's session purge calls the ai's `/internal/sessions/{id}/purge`; `AD-015`: the
  janitor defers a session whose job is still running. **The session may disappear mid-late-pass**
  — that is already handled; don't regress it.

## Work log

- 2026-11-26 manager s-1140: brief written for Q7.

## Report

## Blocker

## Manager diagnosis

## Manager review
