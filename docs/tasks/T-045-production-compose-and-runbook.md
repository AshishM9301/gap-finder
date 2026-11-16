# T-045 · The production compose overlay, migrations as a release step, and the backup runbook

- status: review
- quest: Q4
- depends: T-002
- owner: s-20261116-1001
- updated: 2026-11-16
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

- [x] `docker compose -f docker-compose.prod.yml config` → valid, and it lists the **six** services →
      `config --quiet` exit 0; `config --services` → `postgres, redis, ai, api, web, worker`
      (it needs the env file: the services use `env_file:`, so run it with `--env-file`)
- [x] on a **clean checkout** with only the env set, `docker compose -f docker-compose.prod.yml up
      -d` brings the app up and it **works**: a session is created, a document uploads, a job runs
      and the report comes back — the manager's own end-to-end, on the prod overlay → a fresh
      project and fresh volumes: `release.ps1` (migrate → seed) then `verify_deploy.ps1 -Live -Job`
      → **21/21 checks**: session cookie on the web origin, upload **201**, job **202** → `done`,
      result **200 score=100.0 band=strong**. `down` then `up -d --wait` alone brings the six
      services back healthy (`/api/v1/health` ok, `/api/v1/status` four `ok`). A bare `up` on an
      **empty** database cannot work by design — migrations are a release step (see §3)
- [x] the prod overlay **keeps the same images** as the dev overlay (no rebuild, no fork) — a test
      compares the image references → `verify_deploy.ps1`: identical `build.context` per service,
      pinned tags `gap-finder-api/ai/web:latest`, and the worker runs the **ai** image (one image,
      not two builds)
- [x] the prod overlay changes the **volume path** and the **env** — and the data lands outside the
      repository, on the host's own disk → `/app/data` is a bind mount at `GAPFINDER_DATA_DIR`; the
      check fails if the path is inside the repo (proven: the pre-flight refused
      `E:\projects\endev\gap-finder\data-prod`); the live upload landed in the temp data dir
- [x] **the api is served under the web app's host** — a test asserts the web app's origin serves
      `/api/v1/*` and that the session cookie comes back on it (the host-only cookie, `AD-010`) →
      `GET :3100/api/v1/health` → `200 {"status":"ok","db":"ok","redis":"ok"}`;
      `POST :3100/api/v1/session` → `Set-Cookie: gapfinder_session=…; HttpOnly; Path=/`
- [x] the overlay sets **no** secret in the repo — the secrets come from the env, and `.env.example`
      lists every name with an empty value → the static check finds no literal `*_KEY|*_PASSWORD|
      *_SECRET|*_TOKEN` value in the overlay and all five secret names empty in `.env.example`
      (`POSTGRES_PASSWORD` was `gapfinder`; it is now empty there and the dev stack falls back to
      it through compose, verified with `--env-file .env.example config`)
- [x] the **release script** applies **both** migrations and then starts the services: the api's
      first, the ai's second (`AD-012`) — and it fails loudly if either fails → `0002 (head)` then
      `0006 (head)`; and the loud failure was seen for real: a first-boot race made the api
      migration fail → `release failed: the api migration failed. Nothing was started; fix it and
      re-run.` (exit 1), nothing started
- [x] the release script **seeds the catalogue** and it is idempotent — a second run changes nothing
      → `skill_catalog: 350 rows (stable across two runs)`; the script runs it twice on every
      release and fails if the counts differ or are 0
- [x] **no container migrates on boot** — a test asserts the prod overlay's commands do not run
      `alembic upgrade` → the static check scans every service `command`; the commands are
      `uvicorn …` / `arq …` only
- [x] the **backup script** captures **all three**: the database (`pg_dump`), `data/uploads/` and
      `data/artifacts/` — and it writes them somewhere outside the repo →
      `db-<stamp>.dump` (53 530 B, verified with `pg_restore --list`), `files-<stamp>.tar.gz`,
      `manifest-<stamp>.json`; refuses a backup dir inside the repo
- [x] the backup is **restorable**: the restore script puts a dump back and a test restores it into
      a scratch database and asserts the rows are there → `gapfinder_restore_verify_*`: **15
      tables**, `skill_catalog: 350 rows`, `api 0002 / ai 0006`; the documents came back too
      (`uploads=1 artifacts=4`)
- [x] the restore is **safe**: it refuses to overwrite a database that exists unless it is told to
      (`--force` / an explicit flag) — a test asserts the refusal →
      `restore refused/failed: … already has 15 tables. Refusing to overwrite it.` (exit 1), and the
      same for a non-empty data directory
- [x] the runbook says, in order: **the first deploy**, the **release** (migrate → seed → start),
      the **backup**, the **restore**, and **what to do when a job is stuck** → `docs/RUNBOOK.md`
      §2, §3, §4, §5, §6
- [x] the runbook names the **failure modes we know**: the empty catalogue (a false "strong
      match"), a stuck job (the lease sweeper requeues it once), and the session's hard ceiling (2 h)
      → §7, plus the two-Alembic trap, the stale-certification badge and the healthcheck race
- [x] `docs/SETUP.md` points at the runbook and the prod overlay, and the **dev** instructions still
      work → the header, §1 and §10 point at both; `scripts/dev.ps1` → exit 0, six services up;
      the eval command now says `tests/golden`
- [x] the compose file passes `docker compose -f docker-compose.prod.yml config` and the dev one
      still passes too → both parse (`verify_deploy.ps1` checks the pair on every run)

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

- 2026-11-16 s-20261116-1001: claimed. Wrote the prod overlay, the three release/backup/restore
  scripts (plus `verify_deploy.ps1`, the re-runnable check), the runbook, the SETUP pointer and the
  `.env.example` production block. Ran a fresh-volume release and the live end-to-end on the prod
  overlay, then the backup/restore proof. Found and fixed a first-boot healthcheck race.

## Report

### 2026-11-16 · worker s-20261116-1001

- **changed**
  - `docker-compose.prod.yml` — the six services, the **same** images and build contexts as dev,
    the user data bind-mounted at `GAPFINDER_DATA_DIR` (default `/var/lib/gapfinder/data`), only the
    web and api ports published (both on one host, so the host-only cookie reaches both), the `ai`
    service unpublished (its `/admin/*` views stay internal), `ENVIRONMENT` defaulting to
    production, LangSmith pinned off, and a **TCP** postgres healthcheck (see the issue below).
    Nothing migrates on boot; `x-python-env` keeps the api/ai/worker wiring from drifting.
  - `scripts/release.ps1` — pre-flight (env present, password non-empty, `DATABASE_URL` password
    agrees with `POSTGRES_PASSWORD`, data dir outside the repo, compose valid) → build → start
    postgres/redis and **wait for a real TCP connection** → api migration → ai migration → the
    catalogue seed **twice** (idempotency proven every release) → start the six services. Every
    step checks its exit code and stops; a failed migration means nothing is started.
  - `scripts/backup.ps1` — `pg_dump --format=custom` (verified with `pg_restore --list`),
    `data/uploads` + `data/artifacts` as a `tar.gz`, and a manifest (sizes, sha256, row counts,
    both Alembic revisions). Refuses a backup directory inside the repo; warns when the catalogue
    is empty.
  - `scripts/restore.ps1` — restores a dump into a named database, creates it when missing,
    `pg_restore --clean --if-exists --no-owner`, then verifies tables/rows/revisions; **refuses** to
    overwrite a database with tables, or a non-empty data directory, without `-Force`.
  - `scripts/verify_deploy.ps1` — the deployment checks, re-runnable: the overlay (valid, six
    services, same images/contexts, data outside the repo, no boot migration, no literal secret,
    the example's empty secrets), the live path (`-Live`: web origin serves the app and `/api/v1/*`,
    the session cookie, an upload, and with `-Job` a real analysis), and the backup proof
    (`-BackupProof`: backup → scratch restore → the refusal).
  - `docs/RUNBOOK.md` — first deploy, release (migrate → seed → start), backup, restore, a stuck
    job, the failure modes we know, the known limits, a release checklist.
  - `docs/SETUP.md` — the stale "images do not exist yet" note is gone; the header, §1 and a new §10
    point at the runbook and the prod overlay; §7 says `tests/golden` and `pnpm test`.
  - `.env.example` — `POSTGRES_PASSWORD` is now **empty** (no working secret in the repo; compose
    falls back to `gapfinder` for dev), plus a marked production block for the `GAPFINDER_*` names.
  - `docs/tasks/README.md` + this file — the row, the work log, this report.

- **verified** (real output; the commands ran against a fresh `gapfinder-production` project with
  fresh volumes, in a temp env file outside the repo whose AI keys came from the local `.env`)
  - `docker compose --env-file <env> -f docker-compose.prod.yml config --quiet` → exit 0;
    `config --services` → `postgres redis ai api web worker`.
  - `./scripts/release.ps1 -EnvFile <env>` (fresh volumes) →
    ```
    postgres accepts connections (TCP)
    → 0002 (head)            (api)
    → 0006 (head)            (ai)
    skill_catalog: 350 rows (stable across two runs)
    release complete:  web http://localhost:3100   api http://localhost:8100/api/v1/health
    ```
    all six services healthy; only `3100->3000` and `8100->8000` are published (5432/6379/8001 are
    not).
  - `./scripts/verify_deploy.ps1 -EnvFile <env> -Live -Job` → **21 passed, 0 failed**:
    ```
    PASS the web origin serves /api/v1/health   GET :3100/api/v1/health -> 200 {"status":"ok","db":"ok","redis":"ok"}
    PASS the session cookie comes back on the web origin   gapfinder_session=…; HttpOnly; Path=/
    PASS a document uploads through the API origin          POST :8100/api/v1/documents -> 201
    PASS a job is accepted                                  POST /api/v1/jobs -> 202
    PASS the analysis reaches a terminal state              -> done
    PASS the report comes back with a score and a band      GET …/result -> 200 score=100.0 band=strong
    ```
    (a synthetic CV and JD written for this check — no user data).
  - `./scripts/verify_deploy.ps1 -EnvFile <env> -BackupProof` → **15 passed, 0 failed**:
    `db=1 files=1 manifest=1`, the dump verified with `pg_restore --list`, the restore into
    `gapfinder_restore_verify_*` → **15 tables, skill_catalog 350 rows, api 0002 / ai 0006**, the
    documents back too (`uploads=1 artifacts=4`), and the second restore **refused**
    (`already has 15 tables. Refusing to overwrite it.`, exit 1).
  - **the loud failure, observed for real:** the first release attempt died at the api migration with
    `release failed: the api migration failed. Nothing was started; fix it and re-run.` (exit 1) —
    see the issue below. That is the failure path working.
  - **pre-flight refusals** (deliberate): a `DATABASE_URL` whose password disagreed
    (`release failed: DATABASE_URL's password does not match POSTGRES_PASSWORD…`) and a data dir
    inside the repo (`release failed: GAPFINDER_DATA_DIR (…\gap-finder\data-prod) is inside the
    repository…`) — both exit 1, nothing started.
  - **`up -d` alone on a migrated database:** `down` (volumes kept) → `up -d --wait` → six services
    healthy, `/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`, `/api/v1/status` → four
    `ok`.
  - **dev still works:** `./scripts/dev.ps1` → exit 0, six services up and the URLs printed;
    `docker compose --env-file .env.example config` still resolves
    `POSTGRES_PASSWORD: gapfinder` + the matching `DATABASE_URL` (the empty example value falls back
    through compose's `:-`), so CI (which copies the example) is unaffected.
  - no file in `apps/**` was touched: the api/ai suites and the golden gate are unaffected.

- **issues**
  - **A first-boot race I found and fixed (in the prod overlay only).** The first release failed at
    the api migration with `ConnectionRefusedError ... 5432` even though `up -d --wait` had reported
    postgres healthy: the entrypoint's **temporary init server listens on the unix socket only**, so
    a socket-based `pg_isready` healthcheck passes while `initdb`/`init.sql` is still running and the
    real server is restarting. The prod overlay's healthcheck now probes **TCP**
    (`pg_isready -h 127.0.0.1`), and `release.ps1` independently waits for a TCP connection before
    migrating. A fresh-volume release then worked first time. **`docker-compose.yml` (the dev
    overlay) still has the socket probe** — it is out of this task's file list, and it is the same
    trap for a first `docker compose up` on a new machine. Worth a one-line follow-up task.
  - **A remote browser's upload origin is still wrong on a remote server.** `NEXT_PUBLIC_API_URL` is
    inlined by Next **at build time**; the web Dockerfile takes no build arg, and its
    `.dockerignore` excludes `.env.*`, so the bundle always falls back to `http://localhost:8000`.
    That is correct for a same-machine deployment (the product's posture) and wrong for
    `gap.example.com`. `docs/RUNBOOK.md` §8 says so and gives the SSH-tunnel workaround. **Fixing it
    needs a `ARG`/`ENV` in `apps/web/Dockerfile` (or dropping `.env.*` from its `.dockerignore`)** —
    both outside T-045's file list, so the manager should decide (a `T-045b` would be two lines).
  - **The "a test asserts …" items are `scripts/verify_deploy.ps1`, not pytest.** The compose files
    and the host data directory are not visible inside any container, so the api/ai suites cannot
    reach them; a pytest test would have to shell out to the host's docker anyway. The script is the
    repo's dev-script idiom (`dev.ps1`, `check-env.ps1`) and the manager can re-run it verbatim.
  - **README/RUNBOOK wording:** with the prod overlay the web app (`:3000`) and the API (`:8000`)
    share a **host** (which is what the host-only cookie needs) but not an origin; the web origin
    also serves `/api/v1/*` through the Next rewrite. Uploads and SSE use the API origin by design
    (`AD-013`). The runbook states this plainly rather than claiming a single origin.
  - `.env.example`'s `POSTGRES_PASSWORD` is now empty. Existing `.env` files are unaffected; a fresh
    dev copy works through compose's default; the release refuses an empty one.

- **next:** **T-046** ("New JD") is the remaining Q4 feature; **T-044** is optional and needs a
  search key. Two follow-ups are ready to be written: the dev overlay's TCP healthcheck (one line)
  and the web image's `NEXT_PUBLIC_API_URL` build arg (two lines).

## Blocker

## Manager diagnosis

## Manager review
