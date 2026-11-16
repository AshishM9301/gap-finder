# T-045b · Three sharp edges the deployment still has

- status: ready
- quest: Q4
- depends: T-045
- owner: -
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

- [ ] the **dev overlay's** postgres healthcheck probes **TCP** (`pg_isready -h 127.0.0.1`), like the
      prod overlay's — and `docker compose config` still parses
- [ ] the **web image** takes the browser's API origin as a **build arg** (or the web `.dockerignore`
      stops excluding the value the build needs), and a build with
      `NEXT_PUBLIC_API_URL=https://gap.example.com` really puts that origin in the bundle — a test
      asserts it (the bundle is inspectable: `grep` the built JS for the origin)
- [ ] the build arg is **documented** in the web's Dockerfile comment and in `docs/RUNBOOK.md` §8,
      and the **default** (no arg) still produces the current behaviour (`http://localhost:8000`) so
      the same-machine deployment is unchanged
- [ ] the release **pre-flight** refuses an env file that leaves the provider **model names** unset
      (or that sets a key without a model) — with a message that names what is missing
- [ ] the pre-flight still accepts a complete env file (the release works)
- [ ] `scripts/verify_deploy.ps1` gains a check for the web image's API origin (the bundle carries the
      origin it was built with) — or a note saying why it cannot
- [ ] `docs/RUNBOOK.md` §8's "known limits" is updated: the remote-origin item is now **fixed** (or
      says exactly what the operator must do at build time)
- [ ] the **dev** stack still comes up on this machine (`./scripts/dev.ps1` → exit 0, six services up)
- [ ] nothing in `apps/api/app/**` or `apps/ai/app/**` changed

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

## Report

## Blocker

## Manager diagnosis

## Manager review
