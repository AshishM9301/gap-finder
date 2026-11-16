# T-045b · Three sharp edges the deployment still has

- status: review
- quest: Q4
- depends: T-045
- owner: s-20261116-1116
- updated: 2026-11-16
- files: docker-compose.yml, apps/web/Dockerfile, apps/web/.dockerignore, scripts/release.ps1, scripts/verify_deploy.ps1, docs/RUNBOOK.md

## Goal

Three small things that make a deployment fail in a confusing way. All three were found while
verifying T-045; none of them is a product defect, and each is a handful of lines.

## Context you need

- **1. The dev overlay still probes postgres over the unix socket.** The prod overlay was fixed to a
  **TCP** probe, because the postgres entrypoint's **temporary init server listens on the unix socket
  only**: a socket-based `pg_isready` reports "ready" while `initdb` / `init.sql` is still running
  and the real server is about to restart. The manager saw this live — the first prod release died at
  the api migration with `ConnectionRefusedError … 5432` even though `up -d --wait` had reported
  postgres healthy. `docker-compose.yml` (the **dev** overlay) still has the socket probe, so the
  same trap waits on a **new machine's first `docker compose up`**.
- **2. The web image's `NEXT_PUBLIC_API_URL` is inlined at build time.** Next inlines a
  `NEXT_PUBLIC_*` value into the bundle **when the image is built**. The web Dockerfile takes no
  build arg and the web `.dockerignore` excludes `.env.*`, so the bundle always falls back to
  `http://localhost:8000`. That is **correct for the app's own host** (the product's posture — it
  runs on the user's machine) and **wrong for a remote server**: the browser would upload the resume
  to *its own* localhost. `docs/RUNBOOK.md` §8 says so and gives the SSH-tunnel workaround.
- **3. An env file that leaves the model names unset fails at the first analysis.** The manager's
  own env file carried the provider **keys** but not `AI_MANAGER_MODEL` / `AI_WORKER_MODEL`, so the
  service fell back to the **bare** defaults (`deepseek-v4-pro`) and the gateway rejected the call —
  the job failed with *"The profile extraction call failed."* and the ledger showed
  `OpenAIAuthenticationError`. Nothing in the pre-flight noticed: the env file existed, the password
  matched, the data dir was outside the repo and the compose file was valid.

## Done when

- [x] the **dev overlay's** postgres healthcheck probes **TCP** (`pg_isready -h 127.0.0.1`), like the
      prod overlay's — and `docker compose config` still parses → `docker-compose.yml` now says
      `pg_isready -h 127.0.0.1 -U … -d …` with the reason in a comment; `docker compose config` exit
      0; the recreated container's config is
      `["CMD-SHELL","pg_isready -h 127.0.0.1 -U gapfinder -d gapfinder"]` and it reports **healthy**
- [x] the **web image** takes the browser's API origin as a **build arg** (or the web `.dockerignore`
      stops excluding the value the build needs), and a build with
      `NEXT_PUBLIC_API_URL=https://gap.example.com` really puts that origin in the bundle — a test
      asserts it (the bundle is inspectable: `grep` the built JS for the origin) → `ARG
      NEXT_PUBLIC_API_URL` before `RUN pnpm build` in `apps/web/Dockerfile`; a build with the arg
      produced `…(t.internalUrl??"https://gap.example.com"??"http://localhost:8000")` in
      `/app/.next/static/chunks/*.js`, and `verify_deploy.ps1`'s new bundle check passes on it
- [x] the build arg is **documented** in the web's Dockerfile comment and in `docs/RUNBOOK.md` §8,
      and the **default** (no arg) still produces the current behaviour (`http://localhost:8000`) so
      the same-machine deployment is unchanged → Dockerfile comment + §1/§8/§9; a no-arg build's
      bundle still carries `http://localhost:8000` (checked by grep and by `verify_deploy.ps1` with
      the repo's own `.env`)
- [x] the release **pre-flight** refuses an env file that leaves the provider **model names** unset
      (or that sets a key without a model) — with a message that names what is missing → it refuses
      with `the env file sets a provider key but not its model name(s): AI_MANAGER_MODEL,
      AI_MANAGER_FAST_MODEL, AI_WORKER_MODEL, AI_WORKER_FAST_MODEL.` and exit 1
- [x] the pre-flight still accepts a complete env file (the release works) → the full release ran:
      `models: manager minimax/minimax-m3.1-flash / minimax/minimax-m3`, `worker
      deepseek/deepseek-v4-pro / deepseek/deepseek-v4.1-flash-1017`, `browser API origin:
      https://gap.example.com (baked into the web bundle)`, then 0002/0006, the seed 350 ×2 and six
      healthy services
- [x] `scripts/verify_deploy.ps1` gains a check for the web image's API origin (the bundle carries the
      origin it was built with) — or a note saying why it cannot → `the web bundle carries the API
      origin it was built with` (greps `/app/.next/static` in the built image; SKIPs with a reason
      when the image is not built yet)
- [x] `docs/RUNBOOK.md` §8's "known limits" is updated: the remote-origin item is now **fixed** (or
      says exactly what the operator must do at build time) → §8's first item is "fixed in T-045b",
      with the build-arg rule and "changing it needs a rebuild, not a restart"; §1 and §2 say the
      same
- [x] the **dev** stack still comes up on this machine (`./scripts/dev.ps1` → exit 0, six services up)
      → exit 0, six services up, `http://localhost:3000/api/v1/health` →
      `{"status":"ok","db":"ok","redis":"ok"}`
- [x] nothing in `apps/api/app/**` or `apps/ai/app/**` changed → `git diff --stat` touches only the
      web Dockerfile, the dev compose file, three docs and the two scripts

## Files you may touch

- `docker-compose.yml` (the dev overlay's healthcheck)
- `apps/web/Dockerfile`, `apps/web/.dockerignore` (the build arg)
- `scripts/release.ps1` (the pre-flight), `scripts/verify_deploy.ps1` (the check)
- `docs/RUNBOOK.md`

## Do not touch

- `docker-compose.prod.yml` — it is verified and working (the manager ran the whole deployment).
- `apps/api/app/**`, `apps/ai/app/**` — this is deployment, not code.
- The pinned dependency versions.

## Notes / gotchas

- **The dev overlay is not "just the dev overlay".** A new machine's first `docker compose up` hits
  the same init race the prod overlay already fixed.
- **A build arg is a build arg.** Changing `NEXT_PUBLIC_API_URL` at *runtime* does nothing — Next
  inlined it. The value must be present **when the image is built**.
- **Do not break the same-machine deployment.** The default (no build arg) must keep
  `http://localhost:8000` — that is where the app's own host expects the api.
- **The pre-flight should fail loudly, early.** "The analysis failed" forty seconds into the first
  job is a much worse experience than "your env file does not set AI_WORKER_MODEL".
- **Do not invent a third-party service.** No CDN for the web, no hosted Postgres, no error tracker.

## Research notes

- **All three were found by the manager while verifying T-045** (2026-11-16). The first two the
  worker flagged; the third the manager hit by accident while writing its own env file.
- **The prod overlay's TCP healthcheck** and `release.ps1`'s independent TCP wait are the pattern to
  copy: the entrypoint's temporary init server listens on the unix socket only, so a socket probe
  lies.
- **The web bundle's origin** can be checked without running anything:
  `docker compose build web` then `grep -r "NEXT_PUBLIC_API_URL\|localhost:8000" the built chunk` —
  the value is inlined as a literal.

## Work log

- 2026-11-16 s-20261116-1116: claimed. Fixed the dev probe, added the web build arg (and the
  release plumbing for it) and the model-name pre-flight; added the bundle check to
  `verify_deploy.ps1`; updated the Dockerfile comment and RUNBOOK §1/§2/§8/§9.

## Report

### 2026-11-16 · worker s-20261116-1116

- **changed**
  - `docker-compose.yml` — the postgres healthcheck is now a **TCP** probe
    (`pg_isready -h 127.0.0.1`), with the init-server reason in a comment. Nothing else in the dev
    overlay changed.
  - `apps/web/Dockerfile` — `ARG NEXT_PUBLIC_API_URL` immediately before `RUN pnpm build`, with a
    comment explaining that Next inlines it at build time, that unset keeps the
    `http://localhost:8000` fallback, and how a remote build passes it. No `ENV`: the value stays
    a build-time constant, out of the runtime image.
  - `scripts/release.ps1` — the pre-flight now **refuses** an env file that sets a provider key but
    leaves that role's model name(s) empty (naming each missing variable), prints the resolved
    models, and warns when `GAPFINDER_PUBLIC_ORIGIN` is remote while `NEXT_PUBLIC_API_URL` is unset.
    The build step passes `--build-arg NEXT_PUBLIC_API_URL=…` to the **web** image when the env sets
    it, and builds api/ai/worker normally; with it unset it builds everything with no arg (the
    current behaviour).
  - `scripts/verify_deploy.ps1` — a new check: the built web image's `/app/.next/static` carries the
    API origin the env says it was built with (`SKIP` with a reason when the image is not built).
  - `docs/RUNBOOK.md` — §1 (the origin is a build-time value, one origin in front), §2 (the env-table
    row for `NEXT_PUBLIC_API_URL`), §3 (the release builds with it), §8 (the remote-origin limit is
    **fixed**, with the rule), §9 (the checklist).
  - `docs/tasks/README.md` + this file — the row, the work log, this report.

- **verified** (real output, in order)
  - `docker compose config --quiet` → exit 0; `docker compose up -d postgres` recreated the
    container and `docker inspect … .Config.Healthcheck.Test` → `["CMD-SHELL","pg_isready -h
    127.0.0.1 -U gapfinder -d gapfinder"]`; it reports **healthy**.
  - **the bundle, with no arg** (the same-machine default):
    `docker compose build web` → `docker run --rm --entrypoint grep gap-finder-web:latest -r -l -F
    "http://localhost:8000" /app/.next/static` → `/app/.next/static/chunks/2ymm_f3nog1db.js`
    (found).
  - **the bundle, with the arg**:
    `docker compose build --build-arg NEXT_PUBLIC_API_URL=https://gap.example.com web` →
    `grep -o -E '.{30}(https://gap\.example\.com|http://localhost:8000).{20}'` →
    ```
    (t={}){return(t.internalUrl??"https://gap.example.com"??"http://localhost
    ```
    i.e. the origin is inlined where the code uses it and the old literal survives only as the dead
    `??` fallback.
  - **the pre-flight refusal** (an env with the keys but no model names):
    ```
    == pre-flight
    release failed: the env file sets a provider key but not its model name(s): AI_MANAGER_MODEL,
             AI_MANAGER_FAST_MODEL, AI_WORKER_MODEL, AI_WORKER_FAST_MODEL.
    …exit=1
    ```
  - **the pre-flight accepts a complete env, and the release works end to end** (fresh project,
    fresh volumes, `NEXT_PUBLIC_API_URL=https://gap.example.com`):
    ```
    models:    manager minimax/minimax-m3.1-flash / minimax/minimax-m3
               worker  deepseek/deepseek-v4-pro / deepseek/deepseek-v4.1-flash-1017
    browser API origin: https://gap.example.com (baked into the web bundle)
    → 0002 (head)   → 0006 (head)   skill_catalog: 350 rows (stable across two runs)
    release complete: web http://localhost:3100  api http://localhost:8100/api/v1/health
    ```
  - `./scripts/verify_deploy.ps1 -EnvFile <prod env> -Live -Job` → **22 passed, 0 failed**, including
    `the web bundle carries the API origin it was built with` (`https://gap.example.com`) and the
    live path (session cookie on the web origin, upload **201**, job **202 → done**, report **200
    score=100.0 band=strong**).
  - **the default is restored and checked:** the prod stack torn down, `docker compose build web`
    again (no arg), then `./scripts/verify_deploy.ps1 -EnvFile .env` → **12 passed**, and its bundle
    check looked for and found **`http://localhost:8000`**.
  - **dev still works:** `./scripts/dev.ps1` → exit 0, six services up;
    `http://localhost:3000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`.
  - `docker compose exec -T ai pytest -q tests/golden` → `15 passed` (nothing in `apps/**` changed,
    but the stack was rebuilt on this machine).
  - `git diff --stat` → the web Dockerfile, `docker-compose.yml`, three docs and two scripts; **no**
    `apps/api/app/**` or `apps/ai/app/**`.

- **issues**
  - **One of my own assertions was wrong, and it is worth recording:** I first made
    `verify_deploy.ps1` assert that a configured origin *removes* `http://localhost:8000` from the
    bundle. It does not — webpack inlines the value into the `??` expression and leaves the old
    string as dead code. The honest check is the positive one the brief asks for (the configured
    origin is in the bundle); the fallback's presence proves nothing either way. The script prints a
    note saying so, so nobody "fixes" it back.
  - **The `NEXT_PUBLIC_API_URL` row in `.env.example`** still reads `http://localhost:8000` (a dev
    value, unchanged by this task). On a remote server the operator replaces it with the public
    origin; the release bakes it and warns if the public origin is remote while it is unset.
  - **`docker-compose.prod.yml` was not touched**, as the brief requires: the build arg reaches the
    web image through `release.ps1`'s `build --build-arg`, so the overlay stays exactly as the
    manager verified it.
  - The dev overlay's probe change only takes effect when the postgres container is **recreated**
    (`docker compose up -d postgres` did that here); an operator on an older container sees the old
    probe until then.

- **next:** **T-046** ("New JD") is the last Q4 feature. Nothing else is open from this one.

## Blocker

## Manager diagnosis

## Manager review
