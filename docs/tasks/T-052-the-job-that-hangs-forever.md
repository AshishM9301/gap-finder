# T-052 · A job whose queue message is lost can hang forever

- status: done
- quest: Q5
- depends: T-051
- owner: -
- updated: 2026-11-17 17:00
- files: apps/ai/app/queue/lease.py, apps/ai/app/queue/jobs.py, apps/ai/app/queue/processor.py, apps/ai/app/worker.py, apps/ai/app/api/v1/jobs.py, apps/ai/tests/queue/**, docs/tasks/T-052-the-job-that-hangs-forever.md, docs/tasks/README.md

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

- [x] **a `queued` job with no live queue message is picked up by the sweeper** — the sweeper
      re-enqueues it, and the job ends `done` (or `failed` with a fixed sentence) instead of
      hanging → `docker compose exec -T ai pytest -q tests/queue` → **36 passed** (the new
      `tests/queue/test_lost_jobs.py`: **11 passed**). `test_a_lost_job_is_requeued_on_a_fresh_arq_id_and_can_run`
      asserts the re-enqueue on a **fresh** arq id (`(job.id, 2)`), the `queued`/`info` event, and
      that `process_job` then runs the row to **`done`** — the row was never dead, only its message.
      **live**: the dev sweeper handled three rows — the proof's job and two genuinely orphan
      `queued` rows from the dev database — re-enqueued them, the worker ran the latter two and they
      left `queued` (they failed on a missing document, which is the truth for a row whose session is
      gone).
- [x] **the sweeper never touches a job that is in the queue or already running** → same command:
      `test_a_job_that_is_in_the_queue_is_never_touched` (the queue is the authority — no second
      delivery, no double spend) and `test_a_running_job_is_never_touched` (a running row is never
      a candidate); **live**: before the message was removed, `ZSCORE arq:queue <id>:1` →
      `1794900603801` and `EXISTS arq:job:<id>:1` → `1` — the queue read the sweeper uses saw the
      live message (the "leave it alone" decision itself is the unit test's assertion).
- [x] **a job that cannot be run ends in a terminal state with a fixed, user-safe sentence** (no
      document text, no internal detail) → same command:
      `test_a_lost_job_without_budget_ends_failed_with_the_fixed_sentence`,
      `test_a_lost_job_whose_requeue_fails_ends_failed`, `test_arq_refusing_the_id_ends_the_job`.
      The row is `failed`/`failed`/100 **with** `finished_at` and the sentence
      *"The analysis could not start because the queue lost the job."*; the last event is
      `failed` with `payload.error_class == "QueueLost"` and the JD marker is absent from the trail.
      The failed enqueue logs `lost_job_requeue_failed job=… error_class=RuntimeError` — the class,
      never the message.
- [x] **the api's status endpoint says the queue lost the job** (a state the page can show) →
      `docker compose exec -T api pytest -q` → **86 passed** (nothing in the api changed: its
      `failed` + `error` contract already carries it). **live**, through the api as the page does:
      `GET /api/v1/jobs/{id}` → `"status": "failed"`, `"error": "The analysis could not start
      because the queue lost the job."`; `GET /api/v1/jobs/{id}/events` closed with `event: error`
      and the same sentence; `GET /api/v1/jobs` listed it with the sentence.
- [x] **the whole ai suite is green** → `docker compose exec -T ai pytest -q` → **323 passed,
      9 skipped** (no new skips) · `docker compose exec -T ai ruff check .` → **All checks passed!**
      · `ruff format --check .` → **131 files already formatted**. `./scripts/check-drift.ps1` →
      `api`/`ai`/`worker` **MATCH** (ai == worker), *"no drift"*, exit 0.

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
  the rows and the queue disagree, which is exactly the state nothing repairs. (`LLEN` on a missing
  key is 0 without a type error — the queue is a **sorted set**, so read it with `ZRANGE`.)
- **arq 0.28 facts this task depends on** (read from the installed package, no web search):
  - the queue is the sorted set `arq:queue` (`arq.constants.default_queue_name`), member = `_job_id`,
    score = enqueue time in ms → **one `ZRANGE arq:queue 0 -1` reads every live message**, whatever
    the row count.
  - `ArqRedis.enqueue_job` **returns `None`** when `arq:job:<id>` *or* `arq:result:<id>` already
    exists — job id uniqueness. The job key is written with a ~**24 h** TTL
    (`expires_extra_ms`), so a stale key can block a same-id re-enqueue **for a whole day**. That is
    why the lost-job recovery spends one `attempt` and enqueues a **fresh** id
    (`<job_id>:<attempt+1>`).
  - "in progress" is a **per-job key** `arq:in-progress:<job_id>` (`in_progress_key_prefix`), not a
    set, so the sweeper cannot check it with one read. The `created_at` grace covers the
    arq-pop → worker-writes-`running` window instead (milliseconds).
- `job_max_attempts = 2` (`app/core/config.py`): the budget is **starts**. A job that never started
  has `attempt = 0`, so it has exactly one recovery available (bump to 1, enqueue `:2`); a second
  loss fails it terminally.

## Work log

- 2026-11-17 s-20261117-1249: claimed. Read the sweeper (`lease.py`), the enqueue (`jobs.py`), the
  processor and the status shape; read the installed arq's `enqueue_job` and constants to learn how
  a message is named and deduplicated. Implemented `live_job_ids()` + `sweep_lost_jobs()` and a
  `sweep_jobs()` cron entry that runs both passes; tests in `tests/queue/test_lost_jobs.py`;
  verified in the containers and live through the api relay.

## Report

### 2026-11-17 · worker s-20261117-1249

**The defect.** A `queued` row is not evidence of a message. `POST /internal/jobs` guards the
enqueue at creation (a failure marks the row `failed: "The queue is unavailable."` and the api
answers 503), but a message lost **after** creation — Redis restarted, its volume reset, a worker
that consumed the message and died — left the row `queued` with nothing to deliver it. The sweeper
only looked at `running` rows with an expired lease, so nothing ever touched it: the page polled a
job that could not move, forever.

- **changed**
  - `apps/ai/app/queue/jobs.py` — `live_job_ids()`: **one** `ZRANGE arq:queue 0 -1` (the queue is
    the sorted set `arq:queue`; members are `<job_id>:<attempt>`) parsed into job ids. A member this
    code cannot parse is skipped, never guessed at: a false "the message is live" is how a job keeps
    hanging. `enqueue_job`/`create_job` unchanged.
  - `apps/ai/app/queue/lease.py` — `sweep_lost_jobs()`: one indexed query over the `queued` rows
    older than a **2-minute grace** (the only two windows in which a row is legitimately absent from
    the queue: creation→enqueue, and arq-pop→`running`), then one queue read, then per orphan:
    - `attempt` is the budget of **starts**. While `attempt + 1 < job_max_attempts` it spends one,
      commits **before** the enqueue (a crash in between cannot loop), and enqueues a **fresh** arq
      id `<job_id>:<attempt+1>` — a stale `arq:job:<id>:<n>` key has a ~24 h TTL and arq would
      refuse the old id. It emits `queued`/`info`: *"The job was requeued after its queue message
      was lost."*
    - no budget left, the enqueue raised (logged as `lost_job_requeue_failed job=… error_class=…`,
      class only), or arq returned `None` (the id already exists) → the row becomes
      `failed`/`failed`/100 with the fixed sentence *"The analysis could not start because the queue
      lost the job."* and a `failed` event (`payload.error_class = "QueueLost"`). The write carries
      `WHERE status = 'queued'`, so the **database** decides if a delayed message claimed the job
      meanwhile (the processor's `_finish_job` rule).
    - an **unreadable queue fails nothing**: a live message cannot be told from a lost one, so it
      waits for the next sweep. Both collaborators stay injectable (`enqueue=`, `live_ids=`) so a
      test never races the live worker; `now=` and `grace=` are injectable too.
  - `apps/ai/app/queue/lease.py` — `sweep_jobs()` is the cron's one call (expired leases, then lost
    messages; returns the count of both). `sweep_expired_leases` is unchanged.
  - `apps/ai/app/worker.py` — the cron entry is `sweep` → `sweep_jobs()` (it was
    `sweep_leases` → `sweep_expired_leases()`).
  - `apps/ai/tests/queue/test_lost_jobs.py` — **11 tests**: requeue on a fresh id then run to
    `done`; in-queue and running rows untouched; a young row inside the grace untouched; no budget →
    the fixed sentence; a failing enqueue → the sentence + the class-only log line; arq refusing the
    id → the sentence; unreadable queue → nothing failed; the cron running both passes; the
    membership read parsing `arq:queue`; and the ai status endpoint returning the `failed` state with
    the sentence. Tests shift the sweep's `now` forward instead of ageing `created_at`, so the live
    worker's cron (which sweeps the same database every 30 s) cannot race them.
  - `apps/ai/app/api/v1/jobs.py` — **no change needed**: `JobStatusResponse` already carries
    `status`/`step`/`progress_pct`/`error`, and the terminal state is a `failed` job with a fixed
    sentence — the state the api's `JobState` relays and the report page already prints
    (`job.error`). A new field would have been dropped by the api's schema (`extra="ignore"`), and
    `apps/api/**` was out of this task's file list.
- **verified** (real output)
  - `docker compose exec -T ai pytest -q tests/queue` → **36 passed** (11 new);
    `… ai pytest -q` → **323 passed, 9 skipped**; `… api pytest -q` → **86 passed**;
    `ruff check .` → **All checks passed!**; `ruff format --check .` → **131 files already
    formatted** (ai), api ruff clean.
  - `./scripts/check-drift.ps1` → `api` `8fd1810c… MATCH`, `ai` `f405dc4e… MATCH`,
    `worker` `f405dc4e… MATCH` (ai == worker) → *"no drift: every service runs the repository's
    code."*, exit 0. The worker's own log confirms the new cron entry:
    `Starting worker for 2 functions: run_job, cron:sweep` → `1.00s → cron:sweep()` → `0.02s ←
    cron:sweep ● 0`.
  - **live — the whole path, on the dev stack, through the api as the page does it** (worker stopped
    so the message would not be consumed; a synthetic document and JD; the session deleted at the
    end):
    ```
    job 63888f91-… status queued                       # created through POST /api/v1/jobs
    ZSCORE arq:queue 63888f91-…:1     -> 1794900603801  # the message is there
    EXISTS arq:job:63888f91-…:1       -> 1
    --- the message and its job key are gone (a Redis reset) ---
    ZREM arq:queue <id>:1 -> 1 ; DEL arq:job:<id>:1 -> 1
    --- sweep 1 ---
    handled 3
    row: queued | attempt 1
    ZSCORE arq:queue <id>:2           -> 1794900622811  # a fresh message
    event 1: queued/info  "The job was requeued after its queue message was lost." {"attempt": 2}
    --- the replacement message is lost too ---
    --- sweep 2 ---
    handled 1
    row: failed | failed | 100 | attempt 1 |
         "The analysis could not start because the queue lost the job." | terminal
    event 2: failed/failed "The analysis could not start because the queue lost the job."
             {"error_class": "QueueLost"}
    ```
    and the api relay, with the browser's own cookie:
    ```
    GET /api/v1/jobs/{id} -> 200 {"status": "failed", "step": "failed", "progress_pct": 100,
      "error": "The analysis could not start because the queue lost the job.", …}
    GET /api/v1/jobs/{id}/events ->  id: 1 event: progress …
                                     id: 2 event: error   "The analysis could not start because …"
    list -> [('failed', 'The analysis could not start because the queue lost the job.')]
    DELETE /api/v1/session -> 200 {"deleted":true,"documents_deleted":1}
    ```
    the job row is gone afterwards (`select count(*) … where id = …` → `0`): the purge still takes
    everything, so the sentence is the only trace and it dies with the session.
  - **live — the dev database's real orphans**: the running worker's cron swept the orphan `queued`
    rows the task file documents. The rows with no budget went straight to `failed` with the
    sentence; the two that got a fresh message were picked up by the worker and failed on a missing
    document (`analysis_failed … error_class=PipelineError` — a row whose session is gone cannot
    produce a report, and now it says so instead of hanging). `select status, count(*) from jobs`
    afterwards: `done 1 | failed 210 | running 1` — **no orphan `queued` rows left**.
- **issues**
  - **One full-suite run failed on `test_a_long_handler_keeps_its_lease`** (the 3 s lease / 1 s
    heartbeat timing test). It passes alone and in both later full runs; it touches neither the
    sweeper nor the processor, and the run before my change was green at 312. It is timing-sensitive
    under load — worth a separate look, not a change in this task.
  - **A wart in the page, outside this task's files**: for a job with an empty trail the
    `ProgressCard` renders "Waiting for the worker…" (`progressView`'s `rows.length === 0` hint),
    which sits above the failure card that says the queue lost it. The sentence itself is printed
    (`report-page.tsx` → `job.error`), so the user is told the truth; the hint is a one-line web
    follow-up (`apps/web/src/lib/report/progress.ts`, `phase === "failed"` case) for the manager to
    schedule if wanted.
  - **The ai test suite still writes into the live dev database** (the existing backlog item): the
    first test run here repaired 94 old `queued` rows as a side effect of sweeping the shared
    database. The new tests are immune to that (they shift `now`), but the suite's orphan rows
    remain a real backlog item.
- **next**: Q5 is complete after the manager verifies this task. The remaining optional item is
  **T-044** (the live search, parked until there is a search key).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-17 · manager s-20261117-1700 — T-052 verification — **accepted**

- verdict: **accepted** — every `## Done when` check passes, and the manager proved the whole thing
  **twice, live**: a lost job that is **recovered** and a lost job that is **finished with the fixed
  sentence**.
- checked: the diff, the eleven new tests, the queue tests, the suites, the drift check, and two
  live runs with the worker stopped (so the message could not be popped by accident).

**The design, as the manager reads it.** A `queued` row is **not** evidence of a message — Redis can
be restarted, its volume reset, or a worker can consume the message and die. So **the queue is the
authority**: one `ZRANGE arq:queue` (the queue is a sorted set whose members are `<job_id>:<attempt>`)
and the rows that are **not** in it are candidates. Two cheap reads whatever the row count. A job
that **is** in the queue is never enqueued again (a duplicate delivery would run the pipeline twice
and spend twice), and a running row is not a `queued` row at all. An **unreadable** queue fails
nothing — *"failing a job because the queue blinked would cost the user a whole analysis"*. The
recovery spends one start to get a **fresh** arq id (the old id's key can outlive a lost message,
and arq refuses an id that exists — the job would stay queued for a day), and the bump is committed
**before** the enqueue, so a crash in between cannot loop forever. The terminal write carries
`WHERE status = 'queued'`, so the **database** decides whether a delayed message claimed the job.

**Live proof 1 — a lost job is recovered, not lost.** The manager stopped the worker, created a
job, deleted its message (`ZREM arq:queue <id>:1`, `DEL arq:job:<id>:1`), aged the row past the
grace and started the worker:

```
the api's status: done   (the job was never dead - only its message was)
the trail:  1 | queued | info | The job was requeued after its queue message was lost.
             2 | starting | started | Job started.
             3 | parsed-text … 12 | score … (the whole pipeline, normally)
the row:    done | done | attempt=2 | 100
```

**Live proof 2 — a lost job with no budget left ends with the fixed sentence.** The same run with
the budget already spent:

```
the api's status: failed / failed
  error: "The analysis could not start because the queue lost the job."
the trail:  1 | failed | failed | The analysis could not start because the queue lost the job. | QueueLost
the row:    failed | failed | attempt=1 | 100 | finished=t
```

The **api** needed no change — its `failed` + `error` contract already carries it, and the report
page prints it.

**The suites:** the queue tests **36 passed** (the new `test_lost_jobs.py`: **11** — the requeue on a
fresh id, the in-queue and running rows untouched, a young row left alone, no budget, a failing
enqueue, arq refusing the id, an unreadable queue, both cron passes, the queue read, the status
endpoint) · ai **329 passed, 3 skipped** · api **86 passed** · ruff clean in both ✓ · the drift check
**exit 0** ✓.

**One observation, filed as a backlog line rather than a rework** (the brief did not ask for it, and
adding a requirement after the fact would move the goalposts): the **no-budget** path writes the row
and the event — but leaves **no log line**, and both are deleted with the session. The enqueue-failure
path does log (`lost_job_requeue_failed job=… error_class=…`). A one-line
`logger.warning("lost_job_failed job=%s error_class=QueueLost", …)` would close it.

**Accepted.** T-052 is done, and with it **Q5 is closed**.
