# T-002 · Repo skeleton + Docker Compose (5 services healthy)

- status: ready
- quest: Q0
- depends: T-001
- owner: -
- updated: -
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

- [ ] `docker compose up -d && docker compose ps` → **5 services**, all `healthy` (or `running` for
      the web, whose healthcheck is optional)
- [ ] `curl http://localhost:8000/api/v1/health` → `{"status":"ok"}`
- [ ] `curl http://localhost:8001/health` → `{"status":"ok"}`
- [ ] `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000` → `200`
- [ ] `docker compose exec postgres psql -U gapfinder -d gapfinder -c "CREATE EXTENSION IF NOT EXISTS vector; SELECT extversion FROM pg_extension WHERE extname='vector';"` → the pgvector version, no error
- [ ] `docker compose down -v && docker compose up -d` → the stack comes back healthy on **fresh**
      volumes (the init script recreates the extension)
- [ ] `git status --porcelain` → no `data/`, no `.env`, no `__pycache__`, no `node_modules`
- [ ] `scripts/dev.ps1` brings the stack up, waits for health, and prints the three URLs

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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
