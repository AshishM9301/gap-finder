# RUNBOOK

The operational side of gap-finder: a **fresh server**, a **release**, a **backup** and a
**restore** — plus what to do when a job is stuck. Every command here is a script in `scripts/`
or a `docker compose` call against `docker-compose.prod.yml`; there is no third-party service
anywhere in the path (no S3, no hosted database, no error tracker).

---

## 1. The topology, and the one rule that matters

Six services, the same images as the dev stack:

| Service | Published? | What it holds |
|---|---|---|
| `postgres` | **no** (compose network only) | the database (named volume `pgdata`) |
| `redis` | **no** | the queue and the progress bus |
| `api` | **yes** — `GAPFINDER_API_PORT` (8000) | sessions, uploads, the jobs relay, delete-on-leave |
| `ai` | **no** | the chains, the report builder; `/admin/*` is deliberately not public |
| `worker` | **no** | the arq queue worker |
| `web` | **yes** — `GAPFINDER_WEB_PORT` (3000) | the Next app; its `/api/*` rewrite proxies to the api |

**The API and the web app must share one host.** The session cookie is host-only (`AD-010`), and the
browser uploads straight to the API origin (`AD-013`). Both published ports are therefore on the
same hostname, and the cookie is sent to both (a cookie is scoped by **host**, not by port). A
split-host deployment (`app.example.com` + `api.example.com`) would break the session silently —
the cookie is simply not sent. Do not split the hosts.

TLS is not in this overlay. Put a TLS-terminating proxy in front of the two ports and map **one
origin** to both: `/api/*` → `api:8000` and everything else → `web:3000` (do not let it buffer the
SSE stream). Then set `NEXT_PUBLIC_API_URL` to that origin — the release bakes it into the web
bundle (§2) — and `GAPFINDER_ENVIRONMENT=production` so the cookie is `Secure`
(`docs/API.md` §1). On plain HTTP (localhost smoke test) set `GAPFINDER_ENVIRONMENT=development` —
a `Secure` cookie is refused by the browser over http, by design.

**The browser's API origin is a build-time value.** `NEXT_PUBLIC_API_URL` is inlined by Next when the
web image is built; setting it at runtime does nothing. `scripts/release.ps1` therefore passes it as
a build arg when the env sets it, and a rebuild is required after changing it.

---

## 2. First deploy

```powershell
git clone <repo> gap-finder && cd gap-finder
copy .env.example .env
```

Edit `.env`:

| Name | Set it to | Why |
|---|---|---|
| `POSTGRES_PASSWORD` | a **URL-safe** password (letters, digits, `-`, `_`) | the database's own password; the example leaves it empty on purpose |
| `DATABASE_URL` | `postgresql+asyncpg://gapfinder:<the same password>@postgres:5432/gapfinder` | **must agree** with `POSTGRES_PASSWORD` — the release refuses a mismatch |
| `AI_MANAGER_API_KEY`, `AI_WORKER_API_KEY` | your OpenRouter token | without it the stack runs but every analysis fails at its first model call |
| `GAPFINDER_PUBLIC_ORIGIN` | `https://gap.example.com` | the API's CORS allow-list for the upload path |
| `GAPFINDER_DATA_DIR` | e.g. `/var/lib/gapfinder/data` | the user data, **outside the repository** |
| `GAPFINDER_BACKUP_DIR` | e.g. `/var/backups/gapfinder` | where `backup.ps1` writes, outside the repository |
| `GAPFINDER_ENVIRONMENT` | `production` | `Secure` cookies; needs TLS |
| `NEXT_PUBLIC_API_URL` | `https://gap.example.com` on a remote server | **the API origin the browser talks to.** Next inlines it into the web bundle **at build time**, so the release passes it as a build arg. Leave it unset on a same-machine deployment: the bundle then falls back to `http://localhost:8000`, which is where the app's own host expects the api |

Then one command:

```powershell
./scripts/release.ps1
```

It validates the compose file and the env (and **refuses** an empty password, a `DATABASE_URL`
whose password disagrees with `POSTGRES_PASSWORD`, or a data directory inside the repo), builds the
images, starts postgres/redis, applies **both** migrations, seeds the catalogue, and starts the six
services. It prints the two URLs and the verify command.

Finally:

```powershell
./scripts/verify_deploy.ps1 -Live -Job
```

That is the deploy's own acceptance test: the web origin serves the app **and** `/api/v1/*`, the
session cookie comes back, a document uploads to the API origin, a job runs and a report comes back
with a score and a band.

> **Before the first release, if the machine is Windows:** the scripts are PowerShell 5.1+/7
> compatible and call `docker`, `tar` and `curl`. Nothing else is required.

---

## 3. The release (migrate → seed → start)

`scripts/release.ps1` is the **only** place a migration is applied. No container migrates on boot:
the images run `uvicorn` / `arq` only, because two replicas racing one migration is how a schema
breaks. It also builds the web image with `NEXT_PUBLIC_API_URL` as a build arg when the env sets it
(§8), so the browser gets the right API origin. The order is not negotiable:

1. **`api` migrations** (`alembic_version`) — the api's tables first.
2. **`ai` migrations** (`alembic_version_ai`) — separately, in the ai service; the ai's session
   purge reads the api's tables (`AD-012`).
3. **The catalogue seed** (`scripts/seed_catalog.py`) — run **twice** by the script, and the two
   row counts must agree. The catalogue is **data, not a migration**; `alembic downgrade base`
   destroys it, and an unseeded catalogue once produced a **false "strong match"** for everything.
4. **Start** the six services and wait for their healthchecks — the four the release builds
   (`api ai worker web`) are **force-recreated**, not just restarted: compose keys a `build:` service
   on the image **name**, so `up -d` alone leaves the old container (and the old code) running.
5. **Check the code actually running** — `scripts/check-drift.ps1 -ComposeFile docker-compose.prod.yml
   -EnvFile <env>` compares the repository's source hash with every running container and its image,
   and with the `ai`/`worker` pair (one build context, so one code). A release that rebuilt but did
   not replace a container **fails here**, instead of failing days later as a mysterious analysis.

Every step checks its exit code and **stops** on failure — a failed migration means nothing was
started, so you can fix it and re-run. `-SkipBuild` reuses the images; `-SkipSeed` is for a
config-only restart (do not use it on a fresh install).

**The dev script runs the same three steps.** `./scripts/dev.ps1` on a developer machine builds,
migrates both trees, seeds the catalogue and starts the six dev services (it may safely do so
because the dev stack has no replicas) — so a fresh machine is one command there too.

**Rollback.** There is no `-Downgrade` flag on purpose: a downgrade can lose data. If a release must
be undone, restore the last backup (§5) — that is what it is for.

---

## 4. Backup

```powershell
./scripts/backup.ps1                          # -> GAPFINDER_BACKUP_DIR
./scripts/backup.ps1 -BackupDir D:\backups    # or anywhere outside the repo
```

**A backup is three things** and the script writes all three into one directory:

| File | What |
|---|---|
| `db-<stamp>.dump` | `pg_dump --format=custom`; verified with `pg_restore --list` before it is called a backup |
| `files-<stamp>.tar.gz` | `data/uploads/` (the users' documents) and `data/artifacts/` (the reports) |
| `manifest-<stamp>.json` | sizes, sha256, row counts, and both Alembic revisions |

It reads the live database; it never writes to it. It refuses a backup directory inside the
repository. If the manifest's `skill_catalog` is `0`, the backup is of a broken database — the
script says so; restore it and run the release seed.

Schedule it with the host's own scheduler (Task Scheduler, cron). Keep more than one: a backup that
has never been restored is a hope, not a backup — see §5.

---

## 5. Restore

**Restore into a scratch database first.** That is the whole rule: a restore that clobbers the live
database because someone typed the wrong command is worse than no restore.

```powershell
# 1. does it restore?
./scripts/restore.ps1 -From ~/gapfinder-backups -Database gapfinder_restore

# 2. the real thing, with the stack stopped so nothing writes while you restore
docker compose -f docker-compose.prod.yml stop api ai worker
./scripts/restore.ps1 -From ~/gapfinder-backups -Force
docker compose -f docker-compose.prod.yml start api ai worker
```

The script **refuses** to overwrite a database that already has tables unless `-Force` is given, and
refuses to overwrite a non-empty data directory unless `-Force` is given. It creates a missing
database, runs `pg_restore --clean --if-exists --no-owner`, then verifies: the table count, the
`skill_catalog` row count and both Alembic revisions. `-SkipFiles` restores only the database;
`-FilesTo <dir>` unpacks the documents somewhere other than the live data directory.

If the restored catalogue is empty, run the release seed before serving traffic:
`./scripts/release.ps1 -SkipBuild`.

---

## 6. When a job is stuck

The job's state is on `GET /api/v1/jobs/{id}` and its events on `GET /api/v1/jobs/{id}/events`.
The stack's health is on `GET /api/v1/status` (states only — never an address). The per-call ledger
is on `/ops` (`GET /api/v1/ops/usage`) and the job drill-down is `GET /api/v1/ops/jobs/{id}`.

What happens on its own, in order:

1. The worker holds a **lease** on the job. If the worker dies, the lease sweeper **requeues it
   once** and the analysis runs again from the start.
2. If it dies again, the job is **failed** with the fixed sentence *"The analysis was interrupted
   twice."* — the user sees a failed analysis, not a spinner that never ends.
3. Nothing else retries. A failed job is not re-run automatically.

What you do:

| Situation | Action |
|---|---|
| A job is `running` and the lease has expired | wait for one sweep interval (the janitor ticks every 60 s) — the sweeper requeues it |
| A job is `failed` with the "interrupted twice" sentence | the worker or its container is unhealthy: `docker compose -f docker-compose.prod.yml logs --tail 100 worker`, fix it, and ask the user to analyse again |
| A job is `queued` and nothing moves | the worker is down: `docker compose -f docker-compose.prod.yml ps worker`, then `up -d worker` |
| Every job fails at its first step | the model key is missing or wrong: check `AI_MANAGER_API_KEY` / `AI_WORKER_API_KEY` in `.env` and `docker compose ... exec ai env \| grep -c AI_` |

**Never edit job rows by hand.** The ledger (`job_events`, `llm_calls`, `decisions`) is append-only
on purpose; a hand-edited row makes the `/ops` numbers a lie.

---

## 7. The failure modes we know

| Failure | What the user sees | Why it happens | What to do |
|---|---|---|---|
| **Empty catalogue** | a **"strong match"** for a job it cannot possibly match | the seed is a separate step and `alembic downgrade base` drops `skill_catalog`; the pipeline refuses an *empty* catalogue, but a partially seeded one is scored | run the release seed (it is idempotent); the manifest's `skill_catalog` count is the check |
| **A stuck job** | a progress bar that stops moving | the worker died mid-analysis; the lease sweeper requeues it **once**, then fails it | see §6 |
| **The session's hard ceiling** | the session and the uploaded file vanish after **2 h** | `SESSION_MAX_SECONDS=7200` — the idle deadline is **30 min** and slides with activity, the ceiling is absolute (`AD-014`) | expected: the promise is that nothing is kept. The user re-uploads |
| **A stale certification** | the report carries a `low_confidence` badge naming `freshness` | a certification the report says the CV holds has **no date**, so it cannot be proven current (`ARCHITECTURE.md` §7) | expected behaviour — the badge names the check; the report shows the CV's span |
| **Two SQL migrations, one database** | `relation "llm_calls" does not exist`, or a report with no rows | only one Alembic tree was applied (`AD-012`) | `./scripts/release.ps1 -SkipBuild -SkipSeed` applies both in order |
| **The uploads work but the report page is empty** | 404s on `/api/v1/jobs/...` | the web app is up but the api is not | `docker compose -f docker-compose.prod.yml ps`; the web rewrite needs `API_INTERNAL_URL=http://api:8000` (set in the overlay) |
| **A stale container after a rebuild** | the fix "is deployed" and nothing changes — an analysis keeps dying on code that was fixed days ago | compose keys a `build:` service on the image **name**, so `up -d` leaves the old container running (T-051: the worker ran a pre-T-047 image for a day while `ai` had the fix) | `scripts/release.ps1` now force-recreates the four built services and runs `check-drift.ps1`; a manual fix is `docker compose up -d --force-recreate api ai worker web` |
| **A healthcheck says healthy during first boot** | a release that connects to a database that is still initialising | Postgres's entrypoint runs a temporary server that listens on the **socket**; a socket-only probe passes mid-init | the prod overlay probes **TCP** (`pg_isready -h 127.0.0.1`) and the release waits for a real TCP connection before migrating |
| **The running code is not the code you built** | an analysis fails on a document the chain can cite — *"The model cited evidence that is not in the document."* | a `build:` service's image content changed, but **compose keys the container on the image _name_** — so `docker compose up -d` leaves the old container (and the old code) running. On 2026-11-17 this is exactly how the `worker` ran a pre-fix chain while the `ai` had the fix | `./scripts/check-drift.ps1` names the service that drifted. Then **`docker compose build`** *and* **`docker compose up -d --force-recreate <service>`** — a rebuild alone does not replace the container |

---

## 8. Known limits

- **The web bundle's API origin is fixed at build time** (fixed in T-045b, with one rule to know).
  The web image now takes `NEXT_PUBLIC_API_URL` as a **build arg**; `release.ps1` passes it
  automatically from the env, so a remote deployment sets
  `NEXT_PUBLIC_API_URL=https://gap.example.com` and rebuilds. With the value **unset** the bundle
  falls back to `http://localhost:8000`, which is exactly right when the browser runs on the app's
  own machine (the product's posture). Changing the value later needs a rebuild, not a restart — and
  an `up -d` alone will not change it. `verify_deploy.ps1` proves the bundle carries the origin it
  was built with.
- **One host, no TLS in the overlay.** Terminate TLS in front (§1). The web app and the API stay on
  one hostname: the session cookie is host-only, so a second hostname silently loses the session.
- **The `ai` service has no public port**, so `/admin/usage` and `/admin/jobs/{id}` are reachable
  only from inside the stack. `/ops` goes through the api relay.
- **No automatic backups.** §4 is a script and the host's scheduler; that is deliberate (no
  third-party service).

---

## 9. Release checklist

```
[ ] ./scripts/verify_deploy.ps1 -EnvFile <env>            # static: overlay, images, secrets, bundle origin
[ ] ./scripts/backup.ps1                                  # before a release that migrates
[ ] ./scripts/release.ps1                                 # build (with the origin) -> migrate -> seed (twice) -> start -> drift check
[ ] ./scripts/verify_deploy.ps1 -Live -Job                # the deploy's own acceptance test
[ ] ./scripts/restore.ps1 -From <backup> -Database gapfinder_restore    # the backup still restores
```
