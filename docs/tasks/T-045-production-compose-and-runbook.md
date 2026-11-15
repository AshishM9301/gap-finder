# T-045 · The production compose overlay, migrations as a release step, and the backup runbook

- status: ready
- quest: Q4
- depends: T-002
- owner: -
- updated: 2026-11-15
- files: docker-compose.prod.yml, scripts/backup.ps1, scripts/restore.ps1, scripts/release.ps1, docs/RUNBOOK.md, docs/SETUP.md, .env.example, apps/api/alembic/**, apps/ai/alembic/**

## Goal

A fresh server: **clone → set the env → `docker compose -f docker-compose.prod.yml up -d`** → the
app works and the database is migrated. And the operator can **back up and restore** the database
without thinking about it.

## Context you need

- **The dev overlay is `docker-compose.yml`** (six services: postgres, redis, api, ai, worker, web).
  The prod overlay **keeps the same images** and changes the **volume path**, the **env** and the
  **ports**. Nothing else.
- **The API must be served under the web app's host.** The session cookie is **host-only**
  (`AD-010`), so the api and the web app already have to share a host, and the upload posts
  straight to the API origin (`AD-013`). **A reverse proxy that routes `/api/*` to the api service
  satisfies both at once.** A split-host deployment (web on `app.example.com`, api on
  `api.example.com`) breaks the session cookie and would need a `Domain` on the cookie first.
  **Do not split the hosts.**
- **Two Alembic projects, one database** (`AD-012`): `apps/api/alembic` uses `alembic_version`,
  `apps/ai/alembic` uses `alembic_version_ai`. **Both must be applied**, in that order (the api's
  tables first — the ai's sessions purge reads them).
- **Migrations are a release step, not a boot step.** In production a container does **not** migrate
  on start: two replicas racing a migration is how a schema breaks. The release script applies them
  and then starts the services.
- **The data is on the disk**: `data/uploads/` (the users' documents), `data/artifacts/` (the
  reports) and the database. **A backup is all three.**
- **The catalogue is seeded data, not a migration.** `scripts/seed_catalog.py` fills
  `skill_catalog` — and `alembic downgrade base` **destroys it** (the manager measured this: an
  empty catalogue once produced a **false "strong match"**). **The release step must seed it.**
- Nothing here may need a **third-party service**: no S3, no object storage, no hosted database, no
  third-party observability.

## Done when

- [ ] `docker compose -f docker-compose.prod.yml config` → valid, and it lists the **six** services
- [ ] on a **clean checkout** with only the env set, `docker compose -f docker-compose.prod.yml up
      -d` brings the app up and it **works**: a session is created, a document uploads, a job runs
      and the report comes back — the manager's own end-to-end, on the prod overlay
- [ ] the prod overlay **keeps the same images** as the dev overlay (no rebuild, no fork) — a test
      compares the image references
- [ ] the prod overlay changes the **volume path** and the **env** — and the data lands outside the
      repository, on the host's own disk
- [ ] **the api is served under the web app's host** — a test asserts the web app's origin serves
      `/api/v1/*` and that the session cookie comes back on it (the host-only cookie, `AD-010`)
- [ ] the overlay sets **no** secret in the repo — the secrets come from the env, and `.env.example`
      lists every name with an empty value
- [ ] the **release script** applies **both** migrations and then starts the services: the api's
      first, the ai's second (`AD-012`) — and it fails loudly if either fails
- [ ] the release script **seeds the catalogue** and it is idempotent — a second run changes nothing
- [ ] **no container migrates on boot** — a test asserts the prod overlay's commands do not run
      `alembic upgrade`
- [ ] the **backup script** captures **all three**: the database (`pg_dump`), `data/uploads/` and
      `data/artifacts/` — and it writes them somewhere outside the repo
- [ ] the backup is **restorable**: the restore script puts a dump back and a test restores it into
      a scratch database and asserts the rows are there
- [ ] the restore is **safe**: it refuses to overwrite a database that exists unless it is told to
      (`--force` / an explicit flag) — a test asserts the refusal
- [ ] the runbook says, in order: **the first deploy**, the **release** (migrate → seed → start),
      the **backup**, the **restore**, and **what to do when a job is stuck**
- [ ] the runbook names the **failure modes we know**: the empty catalogue (a false "strong
      match"), a stuck job (the lease sweeper requeues it once), and the session's hard ceiling (2 h)
- [ ] `docs/SETUP.md` points at the runbook and the prod overlay, and the **dev** instructions still
      work
- [ ] the compose file passes `docker compose -f docker-compose.prod.yml config` and the dev one
      still passes too

## Files you may touch

- `docker-compose.prod.yml` (the overlay)
- `scripts/backup.ps1`, `scripts/restore.ps1`, `scripts/release.ps1`
- `docs/RUNBOOK.md` (the new runbook) and `docs/SETUP.md`
- `.env.example` (the names, with empty values)
- `apps/api/alembic/**`, `apps/ai/alembic/**` — **only** if a migration is genuinely missing; a
      committed migration is frozen

## Do not touch

- `docker-compose.yml` — the dev overlay is verified and working.
- `apps/api/app/**`, `apps/ai/app/**` — this task is deployment, not code.
- The pinned dependency versions.

## Notes / gotchas

- **One host.** The session cookie is host-only; a split-host deployment breaks the session
  silently (the cookie is simply not sent) and the api's uploads go to the wrong origin. The
  reverse proxy is the fix and it is one config.
- **Two migration trees, one database.** Applying only one leaves a broken half. The release script
  applies the api's **then** the ai's.
- **The catalogue is data.** A deployment that migrates but does not seed ships a product that
  reports **"strong match"** for everything. That is the worst bug this repo has had — the seed is
  part of the release.
- **The backup is three things.** A database dump alone is not a backup: the uploaded documents and
  the artefacts are on the disk.
- **Restore first into a scratch database.** A restore that clobbers the live database because
  someone typed the wrong command is worse than no restore.
- **Do not invent a third-party service.** No S3, no hosted Postgres, no error tracker. The
  runbook is a shell script and a `pg_dump`.
- **A stuck job**: the lease sweeper requeues it once and then fails it ("The analysis was
  interrupted twice"). The runbook must say what to do — and the janitor's status is on
  `/api/v1/status`.

## Research notes

- **The known deployment trap** (the manager, 2026-11-13): `alembic downgrade base` drops the
  catalogue, the seed is a separate script, and an empty catalogue produced a **false "strong
  match"** (the pipeline now refuses an empty catalogue, but the seed still has to run).
- **The two Alembic projects**: `alembic_version` (the api) and `alembic_version_ai` (the ai) —
  `AD-012`. The api's tree is at `0002`, the ai's at `0006`.
- **The dev stack**: six services (postgres, redis, api, ai, worker, web) — `scripts/dev.ps1`
  starts them all and waits for the health.
- **The session's two clocks** (`AD-014`): an idle deadline (30 min, slid by the heartbeat) and a
  hard ceiling (2 h, moved by nothing).

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
