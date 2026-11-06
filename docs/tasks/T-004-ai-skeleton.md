# T-004 · AI skeleton: FastAPI, health, provider registry

- status: done
- quest: Q0
- depends: T-002
- owner: s-20261106-1825
- updated: 2026-11-06 16:35
- files: apps/ai/app/**, apps/ai/tests/**, apps/ai/pyproject.toml

## Goal

The ai service is a real FastAPI application with a **model registry** that can hand out a
configured client for each role (manager / worker / judge) without ever calling a provider, a
`llm_calls` table ready for usage logging, and a health/ready pair.

## Context you need

- The provider facts are cached — **read them, do not re-research**:
  - [`docs/research/01-minimax-api.md`](../research/01-minimax-api.md) — the manager's provider
  - [`docs/research/02-deepseek-api.md`](../research/02-deepseek-api.md) — the worker's provider
  - [`docs/research/03-langchain-v1.md`](../research/03-langchain-v1.md) — `init_chat_model`,
    `ChatOpenAI`, the middleware catalogue
- **Both providers are OpenAI-compatible**, so one client implementation covers both: a
  `ChatOpenAI` with `base_url` + `api_key` per role. The only differences are the base URL, the
  model name and the reasoning-effort setting.
- The registry's job: `model_for(role)` → a configured model instance, where `role` ∈
  `manager | worker | worker_fast | judge`. `judge` falls back to `worker_fast` when
  `AI_JUDGE_*` is empty.
- `llm_calls` is defined in `docs/DATA_MODEL.md` §2. Create that table **in this service's
  migrations** (the ai service owns it) — the two services share one database but not one
  migration project, so each service has its own Alembic setup against the same database. Name the
  tables so they cannot collide.
- The env variable names are in `.env.example` (`AI_MANAGER_*`, `AI_WORKER_*`, `AI_JUDGE_*`,
  `AI_EMBEDDING_*`, the cost tables, `AI_MAX_MODEL_CALLS_PER_JOB`).

## Done when

- [x] `docker compose exec ai pytest -q` → all tests pass — `12 passed`
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] `curl http://localhost:8001/health` → `{"status":"ok"}`
- [x] `curl http://localhost:8001/ready` → 200 when Postgres and Redis are up; 503 when either is down
- [x] `docker compose exec ai python -c "from app.llm.registry import model_for; print(model_for('manager').model_name, model_for('worker').model_name, model_for('worker_fast').model_name)"`
      → `MiniMax-M3.1-Flash deepseek-v4-pro deepseek-flash`
- [x] `docker compose exec ai python -c "from app.llm.registry import model_for; m=model_for('manager'); print(m.base_url)"`
      → `https://api.minimax.io/v1`, not OpenAI's
- [x] the `llm_calls` table exists with the columns in `docs/DATA_MODEL.md` §2 (and a migration
      round-trips: `downgrade base` → `upgrade head`)
- [x] **no test in the suite makes a network call** — the whole suite runs with no API keys set and
      no network available

## Files you may touch

- `apps/ai/app/main.py`, `apps/ai/app/core/**`, `apps/ai/app/db/**`, `apps/ai/app/llm/**`
- `apps/ai/alembic/**` (the config + the `llm_calls` revision)
- `apps/ai/tests/**`
- `apps/ai/pyproject.toml`

## Do not touch

- `apps/api/**`.
- The AI-owned tables other than `llm_calls` — `jobs`, `chunks`, `analyses` and the rest arrive in
  their own tasks.
- `docker-compose.yml`, `docs/**` (except your own task file).

## Notes / gotchas

- The API key must come from the environment and must never be logged. A test asserts that the
  registry's repr/log output does not contain the key.
- MiniMax **always thinks** and its `reasoning_effort` defaults to `max` — set it explicitly per
  role (`.env` already has `AI_MANAGER_REASONING_EFFORT=high`). Read
  `docs/research/01-minimax-api.md` §"The parameters that differ from OpenAI" before wiring the
  extra body parameters.
- DeepSeek's legacy model names (`deepseek-v4-flash`, `deepseek-v4-flash-vision-exp`) still resolve
  but point at retired models. **Use `deepseek-flash` and `deepseek-v4-pro`.**
- `temperature` is ignored by MiniMax. Do not pretend the registry can make it deterministic.
- Keep the registry **lazy**: constructing a client must not require a key to be present, otherwise
  the health endpoint breaks for a fresh clone.

## Research notes

- **`ChatOpenAI` has no `base_url` attribute** in `langchain-openai 1.7.4` — the configured value
  lives on `openai_api_base` (and the original `base_url` kwarg is not stored under that name).
  The Done-when prints `m.base_url`, so the registry returns a `ProviderChatModel(ChatOpenAI)`
  with a read-only `base_url` property aliasing `openai_api_base`.
- **`ChatOpenAI` requires a key at construction.** With no key it raises
  `Did not find openai_api_key`. The registry passes `PLACEHOLDER_API_KEY = "not-configured"` when
  the env key is empty; the value never leaves the process because no call is made. This is what
  keeps a fresh clone's `/health` alive.
- **`repr(ChatOpenAI)` masks the key** as `openai_api_key=SecretStr('**********')`, so the repr test
  passes without custom mocking; the registry additionally never logs the key.
- **Both Alembic projects share `gapfinder`.** The default `alembic_version` table would collide:
  the ai project would see the api's `0001` and skip its own migration. `apps/ai/alembic/env.py`
  sets `version_table = "alembic_version_ai"` (offline and online). Verified both trees after the
  round-trip: `api → 0001`, `ai → 0001` in separate tables.
- **MiniMax:** pass `reasoning_effort` explicitly (default is `max`); `M3.1-Flash` always thinks and
  rejects `thinking: disabled`. Do not send a `thinking` body for the manager.
- **DeepSeek:** the worker roles send `extra_body={"thinking": {"type": "enabled"}}`; the agent
  names are `deepseek-v4-pro` / `deepseek-flash` (the legacy `-v4-flash` names are retired).
- `temperature` is ignored by MiniMax — the registry does not pretend it can be deterministic.
- Tests run in the ai container with empty `AI_*_API_KEY`; also re-ran the suite with dead HTTP/HTTPS
  proxies to prove no network call is attempted.

## Work log

- 2026-11-06 s-20261106-1825: claimed; implemented settings, JSON logging, async engine, the
  `llm_calls` model + namespaced Alembic revision, the lazy model registry (manager/worker/
  worker_fast/judge with fallback), and health/ready; added 12 tests; verified all eight checks and
  the migration round-trip.

## Report

### 2026-11-06 · worker s-20261106-1825

- changed:
  - `apps/ai/app/core/config.py` (new) — all `AI_*` provider settings, cost/budget fields, `judge_is_configured`.
  - `apps/ai/app/core/logging.py` (new) — allow-list JSON logs, access log disabled.
  - `apps/ai/app/db/models.py` (new) — `LLMCall` only (`llm_calls`), typed SQLAlchemy 2 style.
  - `apps/ai/app/db/session.py` (new) — async engine/sessionmaker + `ping_db()`.
  - `apps/ai/app/llm/registry.py` (new) — `ProviderChatModel`, `ModelRegistry`, `model_for(role)`, `describe(role)`; lazy, key-safe.
  - `apps/ai/app/main.py` — real app replacing the stub: `/health`, `/ready`, lifespan dispose.
  - `apps/ai/alembic.ini`, `apps/ai/alembic/env.py`, `apps/ai/alembic/script.py.mako`, `apps/ai/alembic/versions/0001_llm_calls.py` (new) — `alembic_version_ai` namespacing + initial revision.
  - `apps/ai/pyproject.toml` (new) — ruff (py313, `alembic` marked third-party), pytest, mypy.
  - `apps/ai/tests/{conftest,test_health,test_registry,test_schema}.py` (new) — 12 tests.
  - `apps/ai/Dockerfile` — copies migrations/tests/pyproject, uvicorn `--no-access-log`.
- verified:
  - `docker compose exec ai pytest -q` → `12 passed in 1.24s`.
  - container `ruff check .` → `All checks passed!`; `ruff format --check .` → `16 files already formatted`.
  - `curl localhost:8001/health` → `{"status":"ok"}`.
  - `curl localhost:8001/ready` → `200 {"status":"ready","db":"ok","redis":"ok"}`; with redis stopped → `503 {"status":"unavailable","db":"ok","redis":"error"}`; with postgres stopped → `503 {"status":"unavailable","db":"error","redis":"ok"}`; both restarted → 200 again.
  - registry names → `MiniMax-M3.1-Flash deepseek-v4-pro deepseek-flash`; manager `base_url` → `https://api.minimax.io/v1`.
  - `alembic current` → `0001 (head)`; `downgrade base` → ok; `upgrade head` → ok; `current` → `0001 (head)`.
  - both version trees coexist: `alembic_version = 0001`, `alembic_version_ai = 0001`.
  - `pytest -q` with `HTTP_PROXY/HTTPS_PROXY/ALL_PROXY=http://127.0.0.1:1` → `12 passed` (no network).
- issues:
  - The proxy run proves the suite makes no HTTP call; it does not prove DNS isolation, but no test
    invokes a model.
  - `llm_calls` has no rows yet — the writer lands with the provider layer task.
- next: T-005 (web scaffold).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-06 · manager s-20261106-1635
- verdict: **accepted**
- checked: all eight `## Done when` checks re-run by the manager against a **freshly rebuilt** ai
  image, not read off the report.
  - `docker compose exec ai pytest -q` → `12 passed in 0.90s`.
  - `ruff check .` → `All checks passed!`; `ruff format --check .` → `16 files already formatted`.
  - `curl http://localhost:8001/health` → `{"status":"ok"}`.
  - `curl http://localhost:8001/ready` → `200 {"status":"ready","db":"ok","redis":"ok"}`; with
    **redis** stopped → `503 {"status":"unavailable","db":"ok","redis":"error"}`; with **postgres**
    stopped → `503 {"status":"unavailable","db":"error","redis":"ok"}`; both restarted → 200 again.
  - `model_for('manager').model_name, model_for('worker').model_name,
    model_for('worker_fast').model_name` → **`MiniMax-M3.1-Flash deepseek-v4-pro deepseek-flash`**.
  - `model_for('manager').base_url` → **`https://api.minimax.io/v1`** — the MiniMax base URL from
    the env, not OpenAI's. The manager also checked `model_for('judge')` → `deepseek-flash` on
    `https://api.deepseek.com`, i.e. the documented fallback to the worker's fast model when
    `AI_JUDGE_*` is empty.
  - `llm_calls` exists with **exactly** the 14 columns of `docs/DATA_MODEL.md` §2
    (`id` bigint · `job_id`/`task_id` uuid · `step`/`provider`/`model`/`error` text · `role` varchar ·
    `input_tokens`/`output_tokens`/`latency_ms` int · `cost_usd` numeric(10,6) · `ok` bool ·
    `created_at` timestamptz) and the three documented indexes (`job_id`, `created_at`,
    `(role, model)`). The migration round-trips: `alembic current` → `0001 (head)`, `downgrade
    base` → ok, `upgrade head` → ok.
  - **No network in the test suite.** The manager re-ran it with
    `HTTP_PROXY/HTTPS_PROXY/ALL_PROXY=http://127.0.0.1:1` → `12 passed`.
- notes:
  - **The two-Alembic-projects problem was real and the worker solved it correctly.** Both trees
    point at the same `gapfinder` database, so the default `alembic_version` table would have
    collided: the ai tree would read the api's `0001`, skip its own migration, and `llm_calls`
    would never exist. The ai project sets `version_table = "alembic_version_ai"` in **both** the
    online and the offline path. The manager verified the two trees side by side:
    `alembic_version = 0001`, `alembic_version_ai = 0001`, and the api tree still reports
    `0001 (head)` after the ai tree's downgrade/upgrade round trip.
  - **Manager fix — the docs were wrong, not the code.** `docs/DATA_MODEL.md` §3 said *"Two
    migration trees would be over-engineering: one database, one Alembic project"*, and `AD-005`
    said *"one migration project"*. The implementation is right and the docs were wrong: two
    projects with namespaced version tables. The manager corrected `DATA_MODEL.md` §3, `AD-005`
    and `SETUP.md` §4, and added **`AD-012`** recording the decision and its failure mode — a
    shared version table would have made the ai migration silently never run. The T-020/T-023
    workers must not use the default `alembic_version` table.
  - **The ai service owns nothing but `llm_calls`** — `Base.metadata.tables` is
    `['llm_calls']`. It did not touch the api's tables (`AD-005` respected).
  - **The key never leaks.** `repr(model)` does not contain the key (the SDK masks it as
    `SecretStr`), the registry never logs it, `describe()` returns only role/provider/model/
    base_url, and the manager scanned the container logs for key-ish fields: **none**. The log
    formatter's allow-list includes `role`/`provider`/`model`/`base_url` so the `model_configured`
    line is useful *and* safe.
  - **The registry is genuinely lazy and key-safe**, which the brief demanded: with empty
    `AI_*_API_KEY` the client is built with a `PLACEHOLDER_API_KEY` that is never sent anywhere
    (no call is made), so `/health` works on a fresh clone. `judge_is_configured` requires base URL
    + key + model before the judge gets its own client.
  - **Noted, not a defect:** the proxy run proves the suite makes no HTTP call; it does not prove
    DNS isolation, and no test invokes a model. `llm_calls` has no rows yet — the writer arrives
    with the provider layer (T-020).
- next: **T-005** (web scaffold). The ai service must keep using `alembic_version_ai` and must not
  create the api-owned tables.
