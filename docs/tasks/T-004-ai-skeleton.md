# T-004 · AI skeleton: FastAPI, health, provider registry

- status: ready
- quest: Q0
- depends: T-002
- owner: -
- updated: -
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

- [ ] `docker compose exec ai pytest -q` → all tests pass
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `curl http://localhost:8001/health` → `{"status":"ok"}`
- [ ] `curl http://localhost:8001/ready` → 200 when Postgres and Redis are up; 503 when either is down
- [ ] `docker compose exec ai python -c "from app.llm.registry import model_for; print(model_for('manager').model_name, model_for('worker').model_name, model_for('worker_fast').model_name)"`
      → `MiniMax-M3.1-Flash deepseek-v4-pro deepseek-flash`
- [ ] `docker compose exec ai python -c "from app.llm.registry import model_for; m=model_for('manager'); print(m.base_url)"`
      → the MiniMax base URL from the env, **not** OpenAI's
- [ ] the `llm_calls` table exists with the columns in `docs/DATA_MODEL.md` §2 (and a migration
      round-trips: `downgrade base` → `upgrade head`)
- [ ] **no test in the suite makes a network call** — the whole suite runs with no API keys set and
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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
