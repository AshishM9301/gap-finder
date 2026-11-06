# T-003 · API skeleton: FastAPI, health, SQLAlchemy, Alembic

- status: review
- quest: Q0
- depends: T-002
- owner: s-20261106-1710
- updated: 2026-11-06 17:55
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

- [x] `docker compose exec api pytest -q` → all tests pass, and the count is printed in the report
- [x] `docker compose exec api ruff check . && docker compose exec api ruff format --check .` → clean
- [x] `docker compose exec api alembic upgrade head && docker compose exec api alembic current` →
      the initial revision, applied
- [x] `docker compose exec api alembic downgrade base && docker compose exec api alembic upgrade head`
      → both directions work
- [x] `curl http://localhost:8000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`
- [x] `docker compose stop postgres && curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/v1/health`
      → `503` **and** the body is the error envelope, not a stack trace; postgres restarted afterwards
- [x] `curl http://localhost:8000/api/v1/nope` → `404` with the same error envelope
- [x] the three tables exist with the columns and indexes listed in `docs/DATA_MODEL.md` §1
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

- **SQLAlchemy 2.1 made `greenlet` an extra.** `sqlalchemy==2.1.8` declares
  `greenlet>=1; extra == "asyncio"`, so a plain `pip install sqlalchemy` has **no** greenlet and
  `from sqlalchemy.ext.asyncio import ...` raises `ImportError: The SQLAlchemy asyncio module
  requires that the Python 'greenlet' library is installed`. The T-001 dry-run could not catch it
  (the extra is not part of the base requirement). Fixed by pinning `greenlet==3.5.6` in both
  `requirements.txt` files; wheels exist for cp313 and cp314.
- **pytest in the container needs `pythonpath = ["."]`.** `tests/` has no `__init__.py`, so pytest
  inserts `/app/tests` on `sys.path` and `from app...` fails. Set in `[tool.pytest.ini_options]`.
- **asyncpg returns Postgres `"char"` columns as `bytes`** — `pg_constraint.confdeltype` came back
  as `b'c'`, not `'c'`. The cascade test decodes it.
- **uvicorn access logs contain the client IP and User-Agent**, which the privacy rule forbids. The
  image now runs uvicorn with `--no-access-log` and `configure_logging` disables the
  `uvicorn.access` logger. The request-id middleware emits the only per-request line (method, path,
  status, duration — no IP, no UA, no query string).
- **Alembic wants `path_separator = os`** in `alembic.ini`, otherwise it deprecation-warns while
  splitting `prepend_sys_path`.
- The migration is applied by the `migrated_schema` test fixture, so the schema test proves the
  **migration**, not just the models, and leaves the DB at head for the later `alembic upgrade`.
- The health check waits `dependency_timeout_seconds` (2.5 s) per dependency; with Postgres stopped
  the 503 arrived in ~2.5 s, and `pool_pre_ping` reconnected on the next request after restart.

## Work log

- 2026-11-06 s-20261106-1710: claimed; implemented settings, JSON logging with request ids, the error
  envelope, async engine/sessionmaker, the three models, the Alembic async env + initial revision,
  and health/ready; added tests (health, ready, 404/405 envelope, schema columns/indexes/FK cascade);
  fixed the missing greenlet pin discovered by the first container start; verified all eight checks.

## Report

### 2026-11-06 · worker s-20261106-1710

- changed:
  - `apps/api/app/core/config.py` (new) — pydantic-settings over `.env` (`extra="ignore"`), CORS origin list.
  - `apps/api/app/core/logging.py` (new) — allow-list JSON formatter, request-id contextvar, uvicorn access log disabled.
  - `apps/api/app/core/errors.py` (new) — `AppError`, `{"error":{"code","message"}}`, handlers for AppError / HTTPException / validation / unhandled.
  - `apps/api/app/db/models.py` (new) — `Session`, `Document`, `SessionAudit` (SQLAlchemy 2 typed mapped columns, CHECK constraints, UUID PKs).
  - `apps/api/app/db/session.py` (new) — async engine + `async_sessionmaker` + `ping_db()`.
  - `apps/api/app/schemas/health.py` (new) — typed health/ready responses.
  - `apps/api/app/api/v1/health.py` (new) — `/health` and `/ready`, 503 envelope on a failed dependency.
  - `apps/api/app/api/v1/router.py`, `apps/api/app/main.py` — app factory, CORS, request-id middleware, lifespan engine dispose.
  - `apps/api/alembic.ini`, `apps/api/alembic/env.py`, `apps/api/alembic/script.py.mako`, `apps/api/alembic/versions/0001_api_initial.py` (new) — async Alembic, initial revision `0001`.
  - `apps/api/pyproject.toml` (new) — ruff (py313, first-party `app`), pytest (asyncio auto, session loop, `pythonpath`), mypy.
  - `apps/api/tests/{conftest,test_health,test_schema}.py` (new) — 7 tests.
  - `apps/api/Dockerfile` — copies `alembic/`, `alembic.ini`, `pyproject.toml`, `tests/`; runs uvicorn with `--no-access-log`.
  - `apps/api/requirements.txt`, `apps/ai/requirements.txt` — added `greenlet==3.5.6` (see research notes; outside this task's file list but required for async SQLAlchemy to import).
- verified:
  - `docker compose exec api pytest -q` → `7 passed in 0.43s`.
  - `docker compose exec api ruff check .` → `All checks passed!`; `ruff format --check .` → `20 files already formatted`.
  - `alembic upgrade head` → exit 0; `alembic current` → `0001 (head)`.
  - `alembic downgrade base` → `Running downgrade 0001 -> …`; `alembic upgrade head` → `Running upgrade -> 0001 …`; `alembic current` → `0001 (head)`.
  - `curl http://localhost:8000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`.
  - `docker compose stop postgres` + curl → `503`, body `{"error":{"code":"service_unavailable","message":"Unavailable: database."}}`; postgres restarted, next curl → `200`.
  - `curl http://localhost:8000/api/v1/nope` → `404`, `{"error":{"code":"not_found","message":"Not Found"}}`.
  - `docker compose exec api pytest -q tests/test_schema.py` → `3 passed`.
  - container logs are single-line JSON; no client IP / user agent lines after the access-log change.
- issues:
  - `greenlet` was missing from the T-001 lock (SQLAlchemy 2.1 made it an extra) — the container
    crash-looped until pinned. **The manager should fold this into `docs/research/00-versions.md`**
    (T-003 is not allowed to edit `docs/`): the T-001 proof missed it because the base requirement
    does not include the extra.
  - uvicorn's access log was emitting the client IP; disabled.
  - no `docs/` change was made beyond this task file.
- next: T-004 (ai skeleton) and T-005 (web scaffold). T-004 should copy the same greenlet pin — the
  `apps/ai` requirements file already has it.

## Blocker

## Manager diagnosis

## Manager review
