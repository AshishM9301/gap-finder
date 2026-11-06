# T-003 · API skeleton: FastAPI, health, SQLAlchemy, Alembic

- status: ready
- quest: Q0
- depends: T-002
- owner: -
- updated: -
- files: apps/api/app/**, apps/api/alembic/**, apps/api/tests/**, apps/api/pyproject.toml

## Goal

The api service is a real FastAPI application: settings from the environment, structured JSON logs,
a consistent error envelope, a `health`/`ready` pair that actually checks Postgres and Redis, and an
Alembic migration that creates the **api-owned tables** from
[`docs/DATA_MODEL.md`](../DATA_MODEL.md) §1.

## Context you need

- Read `docs/DATA_MODEL.md` §1 — you are creating `sessions`, `documents` and `session_audit`.
  Do not create the AI-owned tables; they belong to the ai service.
- The `sessions` table has **two** identity columns: `id` (a random uuid — the identifier everything
  joins on) and `token_hash` (the sha256 of the cookie token — unique, indexed). This is settled in
  `AD-010` in [`docs/DECISIONS.md`](../DECISIONS.md); do not collapse them into one column.
- The layout is fixed by `docs/ARCHITECTURE.md` §4 (`core/`, `db/`, `schemas/`, `api/v1/`,
  `services/`, `storage/`, `janitor/`). Create the folders that this task needs; do not create empty
  ones for future tasks.
- Settings come from `pydantic-settings`. The variable names are in `.env.example`
  (`DATABASE_URL`, `REDIS_URL`, `AI_SERVICE_URL`, `ALLOWED_ORIGINS`, `SESSION_TTL_SECONDS`, …).
- The health endpoint's exact response is documented in `docs/API.md` §1:
  `{"status":"ok","db":"ok","redis":"ok"}`. `/ready` returns 200 only when it can serve a request.
- Logs are **structured JSON** and must never contain user content (`AGENTS.md` rule 7). There is
  no user content yet, but set the rule up now: a request-id middleware and a logging filter that
  drops anything not in an allow-list.

## Done when

- [ ] `docker compose exec api pytest -q` → all tests pass, and the count is printed in the report
- [ ] `docker compose exec api ruff check . && docker compose exec api ruff format --check .` → clean
- [ ] `docker compose exec api alembic upgrade head && docker compose exec api alembic current` →
      the initial revision, applied
- [ ] `docker compose exec api alembic downgrade base && docker compose exec api alembic upgrade head`
      → both directions work
- [ ] `curl http://localhost:8000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`
- [ ] `docker compose stop postgres && curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/v1/health`
      → `503` **and** the body is the error envelope (`{"error":{"code":…,"message":…}}`), not a stack
      trace; restart postgres afterwards
- [ ] `curl http://localhost:8000/api/v1/nope` → `404` with the same error envelope
- [ ] the three tables exist with the columns and indexes listed in `docs/DATA_MODEL.md` §1
      (`docker compose exec api pytest -q tests/test_schema.py` proves it)

## Files you may touch

- `apps/api/app/main.py`, `apps/api/app/core/**`, `apps/api/app/db/**`, `apps/api/app/schemas/**`,
  `apps/api/app/api/**`
- `apps/api/alembic/**` (the config + the initial revision)
- `apps/api/tests/**`
- `apps/api/pyproject.toml` (tool config: ruff, pytest, mypy — no new dependencies without a
  research note)

## Do not touch

- `apps/ai/**` — the other service.
- `docker-compose.yml` (unless a port or an env var must change — say so in the report).
- `docs/**` except your own task file.

## Notes / gotchas

- **SQLAlchemy 2 async style only**: `create_async_engine`, `async_sessionmaker`,
  `await session.commit()`. No `Query.get()`.
- Alembic's `env.py` must use the **async** URL and `async_engine.connect()` — the sync URL fails
  with `MissingGreenlet`.
- The error envelope is `{"error":{"code":"machine_readable_code","message":"human sentence"}}`.
  Codes are snake_case and stable (`not_found`, `invalid_session`, `file_too_large`, …).
- Health checks must not raise: a failing dependency is a `503` with `db: "error"`, never a 500
  with a traceback.
- Do not add authentication. There is none in v1 (`AGENTS.md` §2 rule 7 — no login yet).

## Research notes

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
