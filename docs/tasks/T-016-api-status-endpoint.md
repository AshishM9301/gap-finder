# T-016 · API: the status endpoint (states only, never addresses)

- status: ready
- quest: Q1
- depends: T-004
- owner: -
- updated: 2026-11-07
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

- [ ] `docker compose exec api pytest -q tests/test_status.py` → all pass, and the count is printed
      in the report
- [ ] `docker compose exec api ruff check . && docker compose exec api ruff format --check .` → clean
- [ ] `curl http://localhost:8000/api/v1/status` → `200` and a body with the four keys `api`, `db`,
      `redis`, `ai`, each `ok` when everything is up
- [ ] **no session is needed**: the endpoint answers with **no cookie** and with an **invalid**
      cookie, and it creates no session row
- [ ] **it returns `200` when a dependency is down** — stop Postgres and the endpoint still answers
      `200` with `"db": "down"`; stop Redis → `"redis": "down"`; stop the ai service → `"ai": "down"`
- [ ] each dependency is probed **independently**: one dead service must not blank the others
- [ ] the probe is **bounded**: each dependency has its own short timeout and the endpoint answers
      in well under a second when a dependency is unreachable (measure it and paste the number)
- [ ] **the leak test** — the response body contains **none** of: `postgresql`, `asyncpg`,
      `redis://`, `gapfinder:gapfinder`, `http://ai`, `:8001`, `:5432`, `:6379`, `localhost`, the
      `AI_SERVICE_URL`, or the `DATABASE_URL` from the environment. A test asserts it against the
      **live** response, not against a constant
- [ ] the response carries **no user data and no session information** — no ids, no counts of a
      session, no file names
- [ ] the endpoint is cheap: no heavy query, no table scan, no lock
- [ ] the existing suites still pass: `docker compose exec api pytest -q` → all green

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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
