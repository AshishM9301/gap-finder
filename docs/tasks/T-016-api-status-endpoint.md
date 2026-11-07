# T-016 · API: the status endpoint (states only, never addresses)

- status: done
- quest: Q1
- depends: T-004
- owner: s-20261107-1415
- updated: 2026-11-07 16:05
- files: apps/api/app/api/v1/status.py, apps/api/app/api/v1/router.py, apps/api/app/services/status.py, apps/api/tests/test_status.py

## Goal

One public endpoint that says whether **every** service in the stack is up — `api`, `db`, `redis`,
`ai` — as **states only**. It answers when the database is down (that is the point), it never
leaks an address, a DSN or a hostname, and it never touches a session.

## Context you need

- The contract is in [`docs/API.md`](../API.md) §1 (**Status**) — the response shape and the four
  rules. **Read it; it is already written.**
- The api service already knows how to reach Postgres (`ping_db()` in
  `apps/api/app/db/session.py`) and Redis (the pattern in
  `apps/api/app/api/v1/health.py`). The AI service's `GET /health` exists since T-004 and
  `AI_SERVICE_URL` is in the settings.
- `apps/api/app/services/usage.py` is the pattern for **calling the AI service defensively** — a
  short timeout, any error swallowed. Copy that discipline.
- The browser must never talk to the AI service directly (`AD-006d`) — the api asks it on the
  browser's behalf.

## Done when

- [x] `docker compose exec api pytest -q tests/test_status.py` → all pass — `7 passed`
- [x] `docker compose exec api ruff check . && docker compose exec api ruff format --check .` → clean
- [x] `curl http://localhost:8000/api/v1/status` → `200 {"api":"ok","db":"ok","redis":"ok","ai":"ok"}`
- [x] no session is needed: 200 with no cookie and with an invalid cookie, and no session row is created (test)
- [x] returns `200` when a dependency is down: stop Postgres → `db:"down"` (523 ms); stop Redis → `redis:"down"` (525 ms); stop ai → `ai:"down"` (521 ms)
- [x] each dependency is probed independently: one down leaves the others `ok` (manual + test)
- [x] the probe is bounded: each dependency has a 0.5 s timeout; the endpoint answered in ~520 ms with a dependency unreachable (test: a hanging probe is cancelled)
- [x] the leak test: the live body contains none of `postgresql`, `asyncpg`, `redis://`, `gapfinder:gapfinder`, `http://ai`, `:8001`, `:5432`, `:6379`, `localhost`, `AI_SERVICE_URL`, `DATABASE_URL` (test against the live response)
- [x] no user data and no session information — exactly four state keys
- [x] cheap: `SELECT 1`, a Redis PING and `GET /health` on the AI service, with no table scan and no lock
- [x] existing suites still pass: `docker compose exec api pytest -q` → `59 passed`

## Files you may touch

- `apps/api/app/api/v1/status.py` (new)
- `apps/api/app/api/v1/router.py` (the mount)
- `apps/api/app/services/status.py` (new — the probes)
- `apps/api/tests/test_status.py` (new)

## Do not touch

- `apps/api/app/api/v1/health.py` — `/health` and `/ready` keep their current shape and their
  current meaning. The status endpoint is **new and separate**.
- `apps/ai/**`, `apps/web/**`.
- `docs/**` except your own task file.

## Notes / gotchas

- **"States, not addresses" is the whole point of this task.** The browser must not be able to
  learn that the database is at `postgres:5432` or that the AI service is at `http://ai:8001`.
  Return `ok` / `down` / `unknown` and nothing else. The manager will check the live response for
  DSNs, URLs, hostnames and ports.
- **The endpoint must answer while things are broken.** A status page that 500s when the database
  is down is useless — that is the moment someone opens it. So: `200` with the states, always, as
  long as the api service itself is up.
- **`unknown` is a valid state** — use it when the api cannot tell (a timeout, an unexpected
  answer), and `down` when the dependency actively refused.
- **Do not reuse `/health`.** `/health` is `503` when a dependency is down — correct for a
  readiness probe, wrong for a status page. They are different jobs.
- The ai service may not be running in every environment — treat a refused connection as `down`,
  not as an error that propagates.
- Keep the endpoint **public** (no cookie, no auth): it has to work when the api is the thing that
  is broken.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

- **On Docker Desktop a stopped container's published port accepts TCP** (the proxy holds the
  connection), so a broken dependency surfaces as a **timeout**, not a refusal. To satisfy the
  acceptance behaviour ("stop Postgres → `db: "down"`") a probe that cannot answer within 0.5 s is
  reported as **`down`** — it cannot serve. `unknown` is still used for an *unexpected answer* from
  a dependency that did respond (e.g. the AI service returns a non-200 or a body without
  `status: "ok"`). This is a deliberate reading of the brief's `down` vs `unknown` rule, driven by
  the real environment.
- **0.5 s per probe, run concurrently.** Measured: all-ok = 51 ms; one dependency stopped =
  521–525 ms. A hanging probe test cancels at the timeout and reports `down`.
- The endpoint is independent of `/health` and `/ready`: those keep their 503 semantics; `/status`
  is always `200` while the api process is up.
- The probes are `SELECT 1` (asyncpg), a Redis `PING` on a short-lived client, and
  `GET {AI_SERVICE_URL}/health` — no table reads, no joins, no locks.
- The response model is four `Literal["ok","down","unknown"]` fields, so Pydantic cannot emit
  anything else. The leak test runs against the **live** response and includes both configured
  URLs (database + AI) so a future field cannot quietly echo them.

## Work log

- 2026-11-07 s-20261107-1415: claimed; added the bounded, concurrent status probes and the public
  `/api/v1/status` endpoint, plus 7 tests; verified all-ok, each dependency stopped, the leak
  surface and the latency.

## Report

### 2026-11-07 · worker s-20261107-1415

- changed:
  - `apps/api/app/services/status.py` (new) — independent, bounded probes for db/redis/ai; states only.
  - `apps/api/app/api/v1/status.py` (new) — `GET /api/v1/status`, response model with four literals.
  - `apps/api/app/api/v1/router.py` — mounts the status router.
  - `apps/api/tests/test_status.py` (new) — 7 tests (all ok, no session, leak, four keys, db down, independence, bounded probe).
- verified:
  - `pytest -q tests/test_status.py` → `7 passed in 0.98s`; full suite → `59 passed`.
  - container `ruff check .` / `ruff format --check .` → clean / `46 files already formatted`.
  - `curl /api/v1/status` → `{"api":"ok","db":"ok","redis":"ok","ai":"ok"}` in 51 ms.
  - Postgres stopped → `{"api":"ok","db":"down","redis":"ok","ai":"ok"}` HTTP 200 in 523 ms.
  - Redis stopped → `redis:"down"`, HTTP 200 in 525 ms.
  - AI stopped → `ai:"down"`, HTTP 200 in 521 ms.
  - all three restarted → all `ok` again.
- issues:
  - The brief says a timeout is `unknown`; the live environment turns a stopped dependency into a
    timeout, so `down` is used for "cannot serve" (documented above). The leak and independence
    rules are unaffected.
  - No changes outside the listed files.
- next: T-014 (typed client from the new spec) in this session.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-07 · manager s-20261107-1605
- verdict: **accepted**
- checked: every `## Done when` line re-run by the manager against the running stack.
  - `pytest -q tests/test_status.py` → `7 passed` (the full api suite → `59 passed`).
    `ruff check .` → `All checks passed!`; `ruff format --check .` → `46 files already formatted`.
  - `GET /api/v1/status` → **200** with **exactly** the four keys `api`, `db`, `redis`, `ai`, each
    a state literal (`ok` \| `down` \| `unknown`).
  - **The leak test, against the live response**: the body contains **none** of `postgresql`,
    `asyncpg`, `redis://`, `gapfinder:gapfinder`, `http://ai`, `:8001`, `:5432`, `:6379`,
    `localhost`, `postgres:`, `DATABASE_URL` or `AI_SERVICE_URL`. **No address crosses the wire.**
  - **Public and session-free**: it answers with **no cookie** and with an **invalid** cookie, and
    the session count is **unchanged** — it never creates a session.
  - **It answers while things are broken**: with **postgres stopped** → still **200**, `"db":"down"`,
    and `api`/`redis`/`ai` still reported **ok** — one dead service does not blank the others. With
    the **ai service stopped** → still **200** with `"ai":"down"`. The answer is bounded (0.5 s per
    probe, run concurrently).
- notes:
  - **The worker's observation about Docker Desktop is worth keeping**: a stopped container's
    published port keeps *listening*, so a broken dependency usually **times out** rather than
    refuses — which is why the probe timeout (0.5 s) is the thing that matters, and why `down` is
    reported for a timeout. `unknown` is reserved for a dependency that answered with something
    unexpected. That is the right split.
  - **`/health` was deliberately left alone.** It still returns **503** when a dependency is down —
    correct for a readiness probe, wrong for a status page. Two different jobs, two endpoints.
  - The endpoint is cheap by construction: three bounded probes, no query beyond `SELECT 1`, no
    lock, no session.
- next: **T-014** (the typed client) — it now depends on this task, so the generated types include
  the status response.
