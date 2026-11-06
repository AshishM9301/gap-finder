# T-002 · Repo skeleton + Docker Compose (5 services healthy)

- status: done
- quest: Q0
- depends: T-001
- owner: s-20261106-1540
- updated: 2026-11-06 15:52
- files: apps/api/**, apps/ai/**, apps/web/**, docker-compose.yml, .gitignore, scripts/dev.ps1

## Goal

The repo has the three app directories with the minimum content to build, and
`docker compose up -d` brings up **five healthy services**: postgres (with pgvector), redis, api, ai
and web. Every other task then builds on a stack that already runs.

## Context you need

- `docker-compose.yml` is already written and is the contract: service names, ports (web 3000, api
  8000, ai 8001, postgres 5432, redis 6379), the healthchecks, the `data/` volume mount and the
  env plumbing. Read it before changing anything.
- The compose file expects three **build contexts**: `./apps/api`, `./apps/ai`, `./apps/web`. This
  task creates them.
- The api and ai containers are **stubs** in this task: a minimal FastAPI app that answers
  `/api/v1/health` and `/health` with `{"status":"ok"}` and nothing else. T-003 and T-004 replace
  them with the real thing.
- The web container is a **stub** too: a minimal Next.js app that serves a page saying
  `gap-finder`. T-005 replaces it.
- `apps/api` and `apps/ai` use the same `python:3.13-slim` base image. Install the pinned
  `requirements.txt` from T-001 into the image (a copy step, not a bind mount, so the image is
  reproducible).
- The web image builds with the pinned `package.json` from T-001 (`pnpm install --frozen-lockfile`
  → `pnpm build` → `pnpm start`).

## Done when

- [x] `docker compose up -d && docker compose ps` → **5 services**: postgres/redis/api/ai `(healthy)`, web `Up` (no healthcheck by design)
- [x] `curl http://localhost:8000/api/v1/health` → `{"status":"ok"}`
- [x] `curl http://localhost:8001/health` → `{"status":"ok"}`
- [x] `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000` → `200`
- [x] `docker compose exec postgres psql … "CREATE EXTENSION IF NOT EXISTS vector; SELECT extversion …"` → `0.8.7`, no error (`NOTICE: extension "vector" already exists, skipping`)
- [x] `docker compose down -v && docker compose up -d` → stack healthy on fresh volumes; extension recreated (`extversion 0.8.7`)
- [x] `git status --porcelain` → no `data/`, no `.env`, no `__pycache__`, no `node_modules` (filter matched nothing)
- [x] `scripts/dev.ps1` → `docker compose up -d --build`, waits for health, prints the three URLs, exit 0

## Files you may touch

- `apps/api/**` (new — Dockerfile, `requirements.txt`, the stub app)
- `apps/ai/**` (new — Dockerfile, `requirements.txt`, the stub app)
- `apps/web/**` (new — Dockerfile, `package.json`, the stub app)
- `docker-compose.yml` (only if a build context or a healthcheck must change)
- `.gitignore`
- `scripts/dev.ps1` (new)

## Do not touch

- `infra/postgres/init.sql` — the extension is created there; do not inline it in the compose file.
- `docs/**` and `AGENTS.md` — except appending to **your own** task file.
- The `data/` directory contents (it is runtime state).

## Notes / gotchas

- **Windows + Docker Desktop:** bind-mounting the source into the container and running a hot-reload
  server works, but the image must still contain the installed dependencies. Copy them in.
- `pgvector/pgvector:pg17` — do not switch to plain `postgres:17`, the extension lives in the image.
- Postgres 17 stores its data under a **major-version subdirectory**. The compose file already mounts
  `/var/lib/postgresql/data`; if the container refuses to start with a volume error, that is the
  cause — check the image's expectations before changing the mount.
- The healthchecks are real `curl`-style checks. A service that starts but does not answer is
  `unhealthy`, and `depends_on: condition: service_healthy` will hold the others back.
- Do not put the API keys in the images. The compose file already passes `.env` through `env_file`.

## Research notes

- **Docker Desktop is installed per-user** at `%LOCALAPPDATA%\Programs\DockerDesktop` (not
  `C:\Program Files\Docker`). The engine was stopped at session start; start it with
  `Start-Process '<path>\Docker Desktop.exe'` and wait for `docker info`. Engine `29.9.2`,
  Compose `v5.6.1`.
- **Next 16.4.5 rewrites `tsconfig.json` on the first build**: sets `jsx` to `react-jsx` (mandatory)
  and adds `.next/dev/types/**/*.ts` to `include`. The rewritten file is what is committed.
- **Node 24 + corepack:** corepack is deprecated in Node 24, so the web image installs
  `pnpm@11.3.0` explicitly (`npm install -g pnpm@11.3.0`) and `package.json` carries
  `"packageManager": "pnpm@11.3.0"`. `pnpm install --frozen-lockfile` works in the image.
- **`docker compose ps --format json` prints one JSON object per line**, not an array.
  `scripts/dev.ps1` parses line-by-line and treats `web` as ready when its state is `running`
  (it has no healthcheck in the compose contract).
- **On Windows a non-interactive `docker compose exec` needs `-T`** (no TTY), otherwise psql talks
  about "the input device is not a TTY".
- Images install the pinned `requirements.txt` by `COPY` (no bind mount), so the running containers
  are reproducible from the image alone. The only bind mounts are `./data` (runtime files) and
  `infra/postgres/init.sql` (read-only init).
- `.env` is created from `.env.example` on the first `scripts/dev.ps1` run. It is gitignored and both
  API keys stay empty.

## Work log

- 2026-11-06 s-20261106-1540: claimed; started Docker Desktop (engine was down); added the api/ai/web
  stubs + Dockerfiles + `.dockerignore`s; added `scripts/dev.ps1`; built and brought up 5 services;
  verified health endpoints, pgvector on a fresh volume, the gitignore guarantees and the dev script.

## Report

### 2026-11-06 · worker s-20261106-1540

- changed:
  - `apps/api/Dockerfile`, `apps/api/.dockerignore`, `apps/api/app/__init__.py`, `apps/api/app/main.py` — stub FastAPI answering `GET /api/v1/health` → `{"status":"ok"}`; image installs the T-001 pins with `pip`, runs uvicorn on 8000.
  - `apps/ai/Dockerfile`, `apps/ai/.dockerignore`, `apps/ai/app/__init__.py`, `apps/ai/app/main.py` — same stub on 8001 answering `GET /health`.
  - `apps/web/Dockerfile`, `apps/web/.dockerignore`, `apps/web/next.config.ts`, `apps/web/tsconfig.json`, `apps/web/postcss.config.mjs`, `apps/web/app/{layout,page}.tsx`, `apps/web/app/globals.css` — Next 16 App Router stub rendering `gap-finder`; image runs `pnpm install --frozen-lockfile` → `pnpm build` → `pnpm start`.
  - `apps/web/package.json` — added `"packageManager": "pnpm@11.3.0"` (needed by the image build).
  - `scripts/dev.ps1` (new) — creates `.env` if missing, `docker compose up -d --build`, polls `docker compose ps` until postgres/redis/api/ai are `healthy` and web is `running`, prints the three URLs; exit 1 on timeout.
  - no change needed in `docker-compose.yml` or `.gitignore` (the existing contract and ignore rules were already correct).
- verified:
  - `docker compose up -d --build` → exit 0; `docker compose ps` → 5 services, `postgres/redis/api/ai` `(healthy)`, `web` `Up` on `0.0.0.0:3000`.
  - `curl -s http://localhost:8000/api/v1/health` → `{"status":"ok"}`.
  - `curl -s http://localhost:8001/health` → `{"status":"ok"}`.
  - `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000` → `200`.
  - `docker compose exec -T postgres psql …` → `NOTICE: extension "vector" already exists, skipping`, `extversion 0.8.7`.
  - `docker compose down -v`, then `docker compose up -d` → all healthy again; `SELECT extversion …` → `0.8.7` (init script ran on the fresh volume).
  - `git status --porcelain` → only the intended app/docs files; filter for `data/|\.env|__pycache__|node_modules` → no matches.
  - `scripts/dev.ps1` → `waiting up to 240 s …`, then `stack is up:` with `http://localhost:3000`, `http://localhost:8000/api/v1/health`, `http://localhost:8001/health`, exit 0.
- issues:
  - Docker Desktop was not running at session start — started it; no repo change.
  - `web` has no healthcheck in the compose contract, so it is `Up`/`running`, not `healthy`. That matches the task's "healthcheck is optional".
  - Next rewrote `tsconfig.json` on first build (`jsx: react-jsx`, `.next/dev/types` include) — kept as the committed state.
  - `.env` now exists locally (gitignored, keys empty). It was created from `.env.example`.
- next: T-003 (api skeleton) and T-004 (ai skeleton) can now replace the stubs; T-005 replaces the web stub.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-06 · manager s-20261106-1552
- verdict: **accepted**
- checked: all eight `## Done when` checks re-run by the manager against the running stack — the
  worker's report was not trusted.
  - `docker compose up -d && docker compose ps` → 5 services: `postgres`, `redis`, `api`, `ai`
    `(healthy)`, `web` `Up` on `0.0.0.0:3000` (the compose contract gives web no healthcheck, so
    `running` is the correct state, not `healthy`).
  - `curl http://localhost:8000/api/v1/health` → `{"status":"ok"}` (200).
  - `curl http://localhost:8001/health` → `{"status":"ok"}` (200).
  - `curl http://localhost:3000` → `200`, and the body really renders `<h1 …>gap-finder</h1>`.
  - `docker compose exec -T postgres psql … "CREATE EXTENSION IF NOT EXISTS vector; SELECT
    extversion …"` → `extversion 0.8.7`.
  - **`docker compose down -v && docker compose up -d`** → the stack comes back on **fresh volumes**:
    4 healthy + web running, all three endpoints answer 200, and `SELECT extname, extversion` →
    `vector | 0.8.7` — the init script recreated the extension on a brand-new volume. This is the
    check that would have caught a broken volume mount, and it passes.
  - `git status --porcelain` → only the intended app/docs files; a scan for `data/`, `.env`,
    `__pycache__`, `node_modules` → **no matches**. No stray files from the manager's own commands.
  - `scripts\dev.ps1` → builds the images, waits for health, prints the three URLs, exit 0.
- notes:
  - **No secret is in any image.** `ls -a /app` inside the api and ai containers shows only `app`,
    `data`, `requirements.txt`. The Dockerfiles `COPY` the pinned `requirements.txt` and `app/`
    only — no key can reach the image.
  - **Manager-applied hardening (3 small fixes, all inside T-002's file list):**
    1. `.env` / `.env.*` added to `apps/api/.dockerignore` and `apps/ai/.dockerignore`. The root
       `.env` is outside those build contexts today, so nothing leaked — but a developer who puts a
       `.env` inside `apps/api/` would have shipped it to the daemon in the build context. The web
       context already excluded it.
    2. `next-env.d.ts` added to `.gitignore` — it is generated by `next build` / `next typegen` and
       rewritten on every build (create-next-app's own convention). The `typecheck` script is now
       `next typegen && tsc --noEmit` so a **fresh clone typechecks without a prior build**;
       `pnpm typegen` is confirmed to exist in Next 16.4.5 and `pnpm typecheck` exits 0 with
       `next-env.d.ts` deleted. `pnpm install --frozen-lockfile` still passes (scripts are not in
       the lockfile) and the web image rebuilds and serves 200.
    3. `.gitignore` also ignores `*.tsbuildinfo`.
  - **The web image rebuilds cleanly** after the `package.json` change: `docker compose build web`
    → exit 0, container recreated, `http://localhost:3000` → 200.
  - **Process gap again (second task in a row):** the worker's files were left uncommitted. Git is
    the ledger (`AD-001`), so the manager committed them — and `AGENTS.md` §4 step 8 now says
    explicitly that a worker commits its own task's files before setting `review`.
  - **Carried into T-005's brief:** the web app is a stub. T-005 replaces it with the real shell,
    the typed client and the ESLint rule that bans a second `fetch(` call site — and it must keep
    the `next typegen && tsc --noEmit` typecheck script so a fresh clone works.
- next: **T-003** (api skeleton) and **T-004** (ai skeleton) are released; **T-005** (web scaffold)
  too. All three can run in parallel — T-003 and T-004 share the compose stack.
