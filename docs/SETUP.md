# SETUP

Dev environment for gap-finder. Verified on Windows 11 + PowerShell, Docker 29, Node 24, Python 3.14.

> **State:** the stack runs. `scripts/dev.ps1` brings up the six dev services and prints the URLs;
> **production is a different overlay and has its own procedure — read [`RUNBOOK.md`](RUNBOOK.md).**
> This file is the developer's setup.

---

## 0. Prerequisites

| Tool | Version | Check |
|---|---|---|
| Docker + Compose | 29.x / v2+ | `docker version` and `docker compose version` |
| Python | 3.13+ | `python --version` |
| Node.js | 22+ | `node --version` |
| pnpm | 9+ | `pnpm --version` |

Pinned dependency versions live in `docs/research/00-versions.md`. **Do not re-derive them.**

---

## 1. Configure

```powershell
copy .env.example .env      # then edit
```

The only values you must fill in for the AI to work:

| Variable | What |
|---|---|
| `AI_MANAGER_API_KEY` | MiniMax key — the **manager** |
| `AI_WORKER_API_KEY` | DeepSeek key — the **worker** |

Everything else has a working default: `.env.example` leaves `POSTGRES_PASSWORD` **empty on
purpose** (no secret in the repo) and the dev stack falls back to `gapfinder`, which is what
`DATABASE_URL` in the same file points at. The `GAPFINDER_*` block at the bottom of the example is
for the **production** overlay, not for dev. The model names, the bases and the reasoning effort
are in `docs/research/01-minimax-api.md` and `02-deepseek-api.md`.

**Never commit `.env`.** It is gitignored. Only `.env.example` (with empty values) goes in the repo.

### 1b. Using a local model (no paid provider)

The AI service needs no key to start. To answer with a model on your own machine instead of a paid
provider, set the URLs and names in `.env` and **recreate** the containers — the `.env` is read at
container start, so `docker compose up -d` alone keeps the old environment (T-051):

```powershell
docker compose up -d --force-recreate ai worker
```

With Ollama's OpenAI-compatible endpoint on the host:

```dotenv
AI_MANAGER_BASE_URL=http://host.docker.internal:11434/v1
AI_WORKER_BASE_URL=http://host.docker.internal:11434/v1
AI_MANAGER_MODEL=qwen3-coder-32k:latest
AI_MANAGER_FAST_MODEL=qwen3-coder-32k:latest
AI_WORKER_MODEL=qwen3-coder-32k:latest
AI_WORKER_FAST_MODEL=qwen3-coder-32k:latest
AI_JUDGE_MODEL=                 # empty reuses the worker's fast model
AI_MANAGER_API_KEY=             # empty is fine — a local server ignores the key
AI_WORKER_API_KEY=
```

`localhost` **inside a container is the container**; `host.docker.internal` reaches the host on
Docker Desktop. Model names must be **exact** — a trailing space breaks the request (the registry
trims it, but do not rely on that). A local URL is never sent `reasoning_effort` or `thinking`,
which a local backend may reject with a 400. There is no price table for a local model, so `/ops`
keeps saying *"unknown (no price table)"*.

If the model is absent or answers badly, the analysis still ships: the deterministic prose is the
report, and the late polish is simply skipped. Nothing is guessed and no number changes. The worker
logs the failure by **class only** — `late_polish_failed job=… error_class=…` — never the message
(it can carry the document's text).

To switch back to a paid provider, restore the OpenRouter URLs and model slugs from `.env.example`,
fill the keys, and recreate the same two containers.

---

## 2. The stack — one command

```powershell
./scripts/dev.ps1             # build, migrate, seed, start, wait for health
./scripts/dev.ps1 -NoBuild    # reuse the current images (still migrates and seeds)
```

It does what the production release does, in the same order: **migrate → seed → start**.

1. builds the images (unless `-NoBuild`);
2. starts postgres + redis and waits for a **TCP** connection (the healthcheck is a TCP probe; a
   fresh volume initialises the cluster and restarts the server);
3. applies the api's Alembic tree (`alembic_version`), then the ai's (`alembic_version_ai`) — two
   projects over one database (`AD-012`);
4. seeds the skill catalogue — it is **data, not a migration**: `alembic downgrade base` destroys
   it, and an empty catalogue reports a false "strong match" for everything;
5. starts the six services and waits for their healthchecks;
6. prints the schema revisions, the catalogue size and the three URLs.

It is **idempotent**: a second run's migrations are no-ops and the seed is an upsert, so it is safe
to use as the "bring everything up" command. The dev stack has no replicas, so there is no
migration race — that is what lets a script do this here and not in production.

A fresh machine therefore really is: `copy .env.example .env`, fill the two keys, `./scripts/dev.ps1`.

### The datastores it starts

```powershell
docker compose up -d postgres redis
docker compose ps          # postgres + redis should report "healthy"
```

| Service | Image | Port | Credentials |
|---|---|---|---|
| `postgres` | `pgvector/pgvector:pg17` | 5432 | user `gapfinder`, password `gapfinder`, db `gapfinder` |
| `redis` | `redis:7-alpine` | 6379 | no auth |

Data lives in the named volumes `pgdata` and `redisdata` and survives `docker compose down`.
Use `docker compose down -v` to wipe them (then `./scripts/dev.ps1` rebuilds the schema and the
catalogue).

> **pgvector**: the `vector` extension is created by `infra/postgres/init.sql` on first boot of the
> volume. If you recreate the volume, the extension is created again. If you attach to an existing
> volume, run `CREATE EXTENSION IF NOT EXISTS vector;` by hand.

---

## 3. The API service

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

copy .env.example .env     # inside apps/api, if the service needs its own file

.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

`http://localhost:8000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`

> From the host, set `DATABASE_URL=postgresql+asyncpg://gapfinder:gapfinder@localhost:5432/gapfinder`
> and `REDIS_URL=redis://localhost:6379/0` first — the defaults name the compose services (see §4).

---

## 4. The AI service

> **The docker stack (§2) needs none of this** — `./scripts/dev.ps1` installs nothing on the host.
> Use this section only when you run the service from a host virtualenv.

```powershell
cd apps/ai
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe -m alembic upgrade head
# The catalogue is data, not a migration: seed it once after the migrations, or every analysis
# will report a false "strong match" (the seed is an upsert, so running it again is harmless).
# `app` must be importable: run from apps/ai with it on PYTHONPATH.
$env:PYTHONPATH = (Get-Location)
.\.venv\Scripts\python.exe ..\..\scripts\seed_catalog.py

.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
.\.venv\Scripts\python.exe -m arq app.worker.WorkerSettings      # the queue worker
```

> **From the host, point the service at `localhost`.** The defaults name the compose services
> (`postgres`, `redis`), which do not resolve outside the compose network. Put
> `DATABASE_URL=postgresql+asyncpg://gapfinder:gapfinder@localhost:5432/gapfinder` and
> `REDIS_URL=redis://localhost:6379/0` in the shell (or `apps/ai/.env`) before the migrations, the
> seed and the server. `./scripts/dev.ps1` (§2) needs none of this.

`http://localhost:8001/health` → `{"status":"ok"}`

> The api and ai services have **separate Alembic projects** over the same database, with
> separate version tables (`alembic_version` and `alembic_version_ai`). Apply each one separately —
> `alembic upgrade head` in `apps/api` does not migrate the ai tables. See `AD-012`.

---

## 5. The web app

```powershell
cd apps/web
pnpm install
pnpm dev            # http://localhost:3000
```

The browser talks to `http://localhost:8000` (`NEXT_PUBLIC_API_URL`).

---

## 6. The web app's typed API client

The client types are generated from the live OpenAPI spec:

```powershell
cd apps/web
pnpm api:types      # writes packages/shared (or apps/web/src/lib/api/types.ts)
```

**Rule:** `apps/web/src/lib/api/client.ts` is the only file allowed to call `fetch`. An ESLint rule
bans `fetch(` everywhere else under `src/`, so a second call site fails `pnpm lint`. Server code
builds an absolute base URL from the trusted `API_INTERNAL_URL` env var — never from the request's
`host` or `x-forwarded-host` headers.

---

## 7. Checks

```powershell
# api
docker compose exec api pytest -q
docker compose exec api ruff check .

# ai
docker compose exec ai pytest -q
docker compose exec ai ruff check .
docker compose exec ai pytest -q tests/golden    # the golden gate - NO api key needed

# web
cd apps/web
pnpm lint ; pnpm typecheck ; pnpm test ; pnpm build
```

---

## 8. Local data (what lives where)

| Path | What | Git |
|---|---|---|
| `data/uploads/{session_id}/` | the uploaded files | ignored |
| `data/artifacts/{job_id}/` | extracted text, profiles, match tables, `report.md`, `run.md` | ignored |
| `data/logs/` | structured JSON logs | ignored |

**Delete `data/` to reset.** Nothing in it is precious — the product's promise is that user data
does not outlive the session.

---

## 9. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `dependency failed to start: container gap-finder-postgres-1 is unhealthy` right after a machine restart | Postgres replays its WAL and fsyncs the data directory on an unclean shutdown — it can take **over a minute** | it is **not** a broken volume: wait for `docker compose logs postgres` to say *"database system is ready to accept connections"*, then `docker compose up -d` again. The healthcheck now has a 120 s `start_period` so this does not bite again |
| `docker compose` fails with `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine` | **the Docker Desktop engine is not running** | start it: `Start-Process "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe"`, then wait for `docker info` to succeed (it can take a minute). It is a per-user install, not a Windows service |
| `docker compose up` fails on `api`/`ai`/`web` | the images do not exist yet | expected until T-002/T-003/T-004 land |
| `relation "vector" does not exist` | the extension was not created | `CREATE EXTENSION IF NOT EXISTS vector;` in the database |
| `connection refused` on 5432 | the container is not healthy | `docker compose logs postgres` |
| The AI service returns empty content | MiniMax's `max_tokens` was too small (thinking tokens count against it) | see `docs/research/01-minimax-api.md` |
| The AI service 400s on `reasoning_effort` | the model does not support that effort value | see `docs/research/01-minimax-api.md` |
| The worker agent's tool calls lose their reasoning | `reasoning_content` not preserved across turns | the T-027 spike; see `docs/research/01-minimax-api.md` |
| `pytest -q tests/golden` fails on a metric | a change made the deterministic surface worse | do **not** lower the baseline: read `docs/EVAL.md` §5, fix the product, or justify the baseline change in the PR |
| `pytest` tries to reach the network | a live test ran with a key in the environment | the golden gate must run with **no** API key — that is the contract |

---

## 10. Production

Production is **not** this file's stack. It is `docker-compose.prod.yml` (the same six services and
the same images, with the data outside the repo and only the web app + the API published) driven by
the release scripts. The procedure, the failure modes and the backup/restore commands are in
[`RUNBOOK.md`](RUNBOOK.md).

```powershell
./scripts/release.ps1                            # migrate -> seed -> start
./scripts/verify_deploy.ps1 -Live -Job           # the deploy's own acceptance test
./scripts/backup.ps1                             # database + uploads + artifacts
```
