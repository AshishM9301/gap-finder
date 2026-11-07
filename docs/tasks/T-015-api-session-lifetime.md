# T-015 · API: the session lifetime model (idle timeout + hard ceiling)

- status: ready
- quest: Q1
- depends: T-010, T-012
- owner: -
- updated: 2026-11-07
- files: apps/api/app/services/session.py, apps/api/app/services/session_purge.py, apps/api/app/janitor/**, apps/api/app/api/v1/sessions.py, apps/api/app/core/config.py, apps/api/app/core/deps.py, apps/api/app/db/models.py, apps/api/alembic/**, apps/api/tests/test_session_lifetime.py, .env.example

## Goal

A session has **two** deadlines — an **idle timeout** that the client refreshes with a heartbeat,
and a **hard ceiling** that nothing refreshes — plus a heartbeat endpoint that slides only the
first. The janitor sweeps on both, and a sweep that lands while an analysis is running waits for
the work to land instead of deleting it.

## Context you need

- The contract is in [`docs/API.md`](../API.md) §1 (Session) — the heartbeat endpoint, the two
  deadlines and the state shape. **Read it; it is already written.**
- The table is in [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §1 (`sessions`) — `delete_after` is the
  idle deadline and **`hard_expires_at` is new**.
- The decisions are in [`docs/DECISIONS.md`](../DECISIONS.md) — **`AD-014`** (the two clocks, the
  heartbeat) and **`AD-015`** (defer the purge while a job runs; fail closed).
- Today `find_session_by_token` treats `delete_after <= now` as "gone", `touch_session` slides
  `last_seen_at` + `delete_after`, and the janitor sweeps `status='deleting'` **or**
  `active and delete_after <= now`. You are extending that, not replacing it.
- The session cookie is host-only and hashed — do not touch `token_hash` (`AD-010`).
- **The api never reads the AI service's tables** (`AD-005`). Asking it a question is done over
  HTTP, defensively, exactly like `apps/api/app/services/usage.py` does today.

## Done when

- [ ] `docker compose exec api pytest -q tests/test_session_lifetime.py` → all pass, and the count
      is printed in the report
- [ ] `docker compose exec api ruff check . && docker compose exec api ruff format --check .` → clean
- [ ] `docker compose exec api alembic upgrade head && docker compose exec api alembic current` →
      the new revision, applied; and `alembic downgrade base && alembic upgrade head` → both
      directions work
- [ ] `sessions` has the column `hard_expires_at` (not null), and a **new session's**
      `hard_expires_at` is `created_at + SESSION_MAX_SECONDS`; `delete_after` is
      `created_at + SESSION_TTL_SECONDS`
- [ ] `POST /api/v1/session/heartbeat` with a cookie → `200` and the body carries `last_seen_at`,
      `delete_after` and `hard_expires_at`; **`delete_after` moves forward and `hard_expires_at`
      does not**
- [ ] `POST /api/v1/session/heartbeat` with **no** cookie → `404` `invalid_session`, and **no row is
      created** (a heartbeat never creates a session)
- [ ] a heartbeat is **cheap**: it does not count documents and it does not write an audit row
- [ ] `GET /api/v1/session` returns both deadlines; the existing fields are unchanged
- [ ] the janitor sweeps a session whose `delete_after` has passed **and** a session whose
      `hard_expires_at` has passed **while its `delete_after` is still in the future** (two tests)
- [ ] **the heartbeat cannot extend the ceiling**: a session that heartbeats every 5 s still ends at
      `hard_expires_at` (the test moves `hard_expires_at` into the past, heartbeats, and asserts
      the session is gone after the next tick)
- [ ] **a sweep defers while an analysis is running**: the API asks the AI service
      (`POST {AI_SERVICE_URL}/internal/sessions/{id}/running` — a forward contract, documented in
      the report) and, when the answer is "yes", the session is **not** deleted on that tick; the
      next tick after the job is gone deletes it
- [ ] **the deferral fails closed**: when the AI service cannot be reached (or answers with an
      error), the sweep **deletes** the session anyway
- [ ] **the beacon is never deferred**: `POST /api/v1/session/end` deletes the session immediately,
      even if the AI service reports a running job
- [ ] the settings are env-driven: `SESSION_TTL_SECONDS` (idle, default **1800**) and
      `SESSION_MAX_SECONDS` (ceiling, default **7200**); `.env.example` documents both, and a
      session created with `SESSION_MAX_SECONDS` smaller than `SESSION_TTL_SECONDS` still works
      (the ceiling simply wins)
- [ ] the existing suites still pass: `docker compose exec api pytest -q` → all green

## Files you may touch

- `apps/api/app/services/session.py` (the two deadlines, the heartbeat, the expiry test)
- `apps/api/app/services/session_purge.py` (the deferral hook)
- `apps/api/app/services/usage.py` (the new defensive ai call, if you put it here)
- `apps/api/app/janitor/**` (the sweep condition)
- `apps/api/app/api/v1/sessions.py` (the heartbeat endpoint, the state shape)
- `apps/api/app/core/config.py` (the two settings)
- `apps/api/app/core/deps.py`
- `apps/api/app/db/models.py` (the new column)
- `apps/api/alembic/**` (the new revision)
- `apps/api/tests/test_session_lifetime.py` (new)
- `.env.example` (the two settings)

## Do not touch

- `apps/ai/**` — the AI service's side of the question (`/internal/sessions/{id}/running`) lands in
  Q2. Call it defensively; a 404 must not break the sweep.
- `apps/web/**` — the client heartbeat and the wizard are T-017.
- `docs/**` except your own task file.

## Notes / gotchas

- **Do not break the existing semantics.** `delete_after` is still the idle deadline and the
  `GET /session` behaviour (sliding on read) is unchanged. You are adding a second clock, not
  replacing the first.
- **The ceiling is set once, at creation.** Nothing — not the heartbeat, not `touch_session`, not
  `POST /session/extend` — may move `hard_expires_at`. A test must prove it.
- **`GET /session` slides the idle deadline.** That is why the heartbeat exists at all: a client
  that only reads the session (the status widget polls) also keeps it alive. That is intentional
  for now — the *web* side is what decides when to stop reading.
- **The deferral must not hold a transaction open** while it asks the AI service. Ask first, then
  delete.
- **Fail closed on the deferral.** If the AI service is down, sessions must still die.
- The janitor's per-tick counters (`rows_swept`, `failures`) must still be honest: a deferred
  session is **not** counted as swept, and a failure to reach the AI service is not a failure.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
