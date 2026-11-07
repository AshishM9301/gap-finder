# T-010 · Session lifecycle: create, extend, close, cookie

- status: done
- quest: Q1
- depends: T-003
- owner: s-20261107-0830
- updated: 2026-11-07 13:42
- files: apps/api/app/api/v1/sessions.py, apps/api/app/services/session.py, apps/api/app/core/deps.py, apps/api/app/core/security.py, apps/api/tests/test_sessions.py

## Goal

A session is a random 256-bit token in an **httpOnly** cookie. The row is created **only** when a
file is uploaded (the upload endpoint creates it implicitly), the plaintext token is never stored,
and the session can be extended, closed and deleted.

## Context you need

- The endpoints are specified in [`docs/API.md`](../API.md) §1 (Session). The error envelope and
  status codes are the same section.
- The table is specified in [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §1 (`sessions`).
- **The cookie token is stored hashed** (sha256) in `sessions.token_hash`; the plaintext lives only
  in the cookie. `sessions.id` is a separate random uuid — it is the identifier, not the secret
  (`AD-010` in [`docs/DECISIONS.md`](../DECISIONS.md), and `docs/DATA_MODEL.md` §1). A database leak
  must not yield live sessions.
- `delete_after` is the sliding deadline: `last_seen_at + SESSION_TTL_SECONDS`. `SESSION_TTL_SECONDS`
  defaults to 600 (`AGENTS.md` §11 — it is only the orphan safety net; the normal path is the
  delete-on-leave beacon in T-012).
- No login. There is no user, no password, no OAuth (`AGENTS.md` §2 rule 7). `owner_id` stays null.
- The cookie: `httpOnly`, `SameSite=Lax`, `Path=/`, `Secure` in production, no `Domain` attribute.

## Done when

- [x] `docker compose exec api pytest -q tests/test_sessions.py` → all pass — `9 passed`
- [x] `curl -i -X POST http://localhost:8000/api/v1/session` → `201` with
      `Set-Cookie: gapfinder_session=…; HttpOnly; Max-Age=600; Path=/; SameSite=Lax` and the body
      `{"id", "created_at", "delete_after"}`
- [x] `curl -b "gapfinder_session=<token>" http://localhost:8000/api/v1/session` → the session state
- [x] `curl -X POST -b "gapfinder_session=<token>" http://localhost:8000/api/v1/session/extend`
      → `delete_after` moves forward (formula: `last_seen_at + SESSION_TTL_SECONDS`)
- [x] `curl -X DELETE -b "gapfinder_session=<token>" http://localhost:8000/api/v1/session` →
      `{"deleted": true, "documents_deleted": 0}`; a **second** call returns the same shape
- [x] the row in `sessions` stores the **sha256** of the cookie value in `token_hash`, not the value
      itself (`tests/test_sessions.py::test_token_is_hashed` proves it — 64-hex digest, plaintext absent)
- [x] `GET /api/v1/session` with **no** cookie → `404` with the error envelope, not a 500
- [x] `curl http://localhost:8000/docs` still works (200, HTML)

## Files you may touch

- `apps/api/app/api/v1/sessions.py` (new)
- `apps/api/app/services/session.py` (new)
- `apps/api/app/core/deps.py` (the session dependency)
- `apps/api/app/core/security.py` (token generation + hashing)
- `apps/api/app/core/config.py` (the cookie name + TTL settings)
- `apps/api/tests/test_sessions.py` (new)

## Do not touch

- The AI service and anything under `apps/ai/**`.
- The `documents` upload logic — that is T-011 (this task only creates the session plumbing it will
  use).
- `docs/**` except your own task file.

## Notes / gotchas

- **Do not create a session on a GET.** The landing page must not create a row. The upload endpoint
  (T-011) is the only implicit creator; this task exposes the explicit `POST /session` so the UI can
  create one deliberately if it ever needs to.
- Use `secrets.token_urlsafe(32)` — 256 bits, URL-safe, no `+`/`/` surprises in a cookie.
- `DELETE /session` must be safe to call twice and safe to call on a session that is already
  `deleting`.
- Do not store the IP address, the User-Agent or anything else about the client. There is no column
  for it (`docs/DATA_MODEL.md` §5).
- The `status` column moves `active → deleting → deleted`. `deleting` is what makes the purge
  resumable in T-012.

## Research notes

- **Starlette emits the `SameSite` value exactly as passed.** `set_cookie(samesite="lax")` produces
  `SameSite=lax`; passing `"Lax"` produces `SameSite=Lax`. The handlers pass `"Lax"` so the header
  matches `docs/API.md` / the task's expected string. Attribute values are case-insensitive per
  RFC 6265, so either works in a browser.
- **`delete_session` is a hard delete of the row.** `documents.session_id` has `ON DELETE CASCADE`,
  so documents go with it; file removal + the `session_audit` row are T-012's job. A missing/expired
  cookie returns `{"deleted": true, "documents_deleted": 0}` so the endpoint is idempotent without
  ever 404ing.
- **Sliding expiry is `last_seen_at + SESSION_TTL_SECONDS`.** `GET /session` and `POST /extend` both
  call `touch_session`, which sets `last_seen_at = now` and `delete_after = now + TTL`, and re-set
  the cookie's `Max-Age` using the plaintext token from the request (the row only has the hash).
  Calling extend immediately after create therefore moves the deadline by the elapsed seconds, not
  by a full TTL — the TTL is the distance from *now*, not an increment. The test proves the slide
  from a 30-second deadline: it moves ~TTL forward.
- **Expiry does not delete the row.** `find_session_by_token` treats `status != active`, a set
  `deleted_at`, or `delete_after <= now` as gone; the janitor (T-012) does the sweeping.
- **A GET never creates a row.** Only `POST /session` inserts; the test counts sessions before and
  after a cookie-less GET.
- Cookie: `httpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=SESSION_TTL_SECONDS`, `Secure` only when
  `ENVIRONMENT=production`, no `Domain`. No IP / User-Agent is read or stored anywhere.
- **Docker Desktop's engine was stopped at session start** (the machine had restarted). Starting
  `%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe` and polling `docker info` brought the
  stack back; no repo change involved.

## Work log

- 2026-11-07 s-20261107-0830: claimed; added token generation/hashing, the session service and
  dependency, the four endpoints with the hardened cookie, and nine tests; verified all eight checks
  against the running container and the database.

## Report

### 2026-11-07 · worker s-20261107-0830

- changed:
  - `apps/api/app/core/security.py` (new) — `secrets.token_urlsafe(32)` + sha256 hashing.
  - `apps/api/app/services/session.py` (new) — create / find-active / touch / count / hard delete.
  - `apps/api/app/core/deps.py` (new) — cookie → active session dependency, 404 `invalid_session`.
  - `apps/api/app/api/v1/sessions.py` (new) — `POST`, `GET`, `POST /extend`, `DELETE` with cookie set/refresh/clear.
  - `apps/api/app/schemas/session.py` (new) — `SessionCreated`, `SessionState`, `SessionDeleted`.
  - `apps/api/app/api/v1/router.py` — mounts the session router.
  - `apps/api/app/core/config.py` — `session_cookie_name`, `environment` + `cookie_secure` property.
  - `apps/api/tests/test_sessions.py` (new) — 9 tests.
  - `apps/api/app/services/__init__.py` (new package marker).
- verified:
  - `docker compose exec api pytest -q tests/test_sessions.py` → `9 passed in 1.55s`; full suite → `16 passed`.
  - container `ruff check .` → `All checks passed!`; `ruff format --check .` → `27 files already formatted`.
  - `POST /api/v1/session` → `201`, `set-cookie: gapfinder_session=…; HttpOnly; Max-Age=600; Path=/; SameSite=Lax`, body `{"id","created_at","delete_after"}`.
  - `GET` with the cookie → `200` with all six state fields, `status: active`, `document_count: 0`.
  - `POST /extend` → `delete_after` moved forward (e.g. `07:51:45Z` → `08:01:45Z`).
  - `DELETE` twice → both `{"deleted":true,"documents_deleted":0}`; the row is gone after the first.
  - DB check: the stored `token_hash` equals `sha256(token)` (64 hex) and the plaintext is absent.
  - cookie-less `GET` → `404 {"error":{"code":"invalid_session",…}}`; `/docs` → `200` HTML.
- issues:
  - The task's "moves forward by roughly SESSION_TTL_SECONDS" is true relative to *now*; an immediate
    extend moves by the elapsed seconds. Documented above; the test proves the slide.
  - No expiry cleanup here by design — T-012 owns the janitor and the `session_audit` row.
  - Two files outside the listed set were needed: `app/schemas/session.py` and the router mount in
    `app/api/v1/router.py` (plus the `services/__init__.py` marker). No other service touched.
- next: T-011 (document upload) uses `current_session`; T-012 adds purge + audit.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-07 · manager s-20261107-1342
- verdict: **accepted**
- checked: all eight `## Done when` checks re-run by the manager against the running container and
  the database.
  - `docker compose exec api pytest -q tests/test_sessions.py` → `9 passed in 1.14s`; the full api
    suite → `16 passed`. `ruff check .` → `All checks passed!`; `ruff format --check .` →
    `27 files already formatted`.
  - `POST /api/v1/session` → **`201`**, and the header is exactly
    `set-cookie: gapfinder_session=…; HttpOnly; Max-Age=600; Path=/; SameSite=Lax`
    — **no `Domain`**, and `Secure` only when `ENVIRONMENT=production`
    (`apps/api/app/core/config.py: cookie_secure`). Body: `{"id","created_at","delete_after"}`.
  - `GET /api/v1/session` with the cookie → `200` with all six state fields, `status: "active"`,
    `document_count: 0`.
  - `POST /api/v1/session/extend` → `delete_after` moves forward. Measured **600 s from now** after
    6 s of idle — the slide is `delete_after = now + TTL`, exactly the `last_seen_at +
    SESSION_TTL_SECONDS` rule in `docs/DATA_MODEL.md` §1. (The done-when line "moves forward by
    roughly `SESSION_TTL_SECONDS`" is loose wording; an extend does not *add* a TTL to the old
    deadline, it sets the deadline to *now* + TTL. The implementation follows the data model.)
  - `DELETE /api/v1/session` → `{"deleted":true,"documents_deleted":0}`, and a **second** call
    returns the same shape (idempotent, never a 404). The row is gone after the first call —
    `select count(*) from sessions` → `0`.
  - **The token is hashed.** The manager read the row out of Postgres: `token_hash` is 64 hex
    characters and equals `sha256(cookie)` **exactly**; a query for the plaintext prefix in the
    `sessions` table returns **0 rows**.
  - `GET /api/v1/session` with **no** cookie → `404`
    `{"error":{"code":"invalid_session","message":"No session cookie."}}` — not a 500. `/docs` →
    `200`.
- notes:
  - **The manager's own checks, beyond the checklist:**
    - **A GET never creates a row.** Counted the table before and after three cookie-less calls
      (`GET /session` ×2, `GET /session/extend`): `1 → 1`. The landing page leaves no footprint.
    - **The session token never reaches the logs.** The manager created a session, used the token
      and grepped the container logs for it: **not present**. There is no `cookie`, `client_host`,
      `remote_addr` or `user_agent` field in any log line — only method, path, status, duration and
      a request id.
    - The token is `secrets.token_urlsafe(32)` → 43 chars → 256 bits ✓.
    - `DELETE` on an **expired** session returns `{"deleted":true,"documents_deleted":0}` rather
      than a 404, so the beacon path stays idempotent.
  - **Files outside the brief's list, accepted:** `app/schemas/session.py` (the response models),
    the router mount in `app/api/v1/router.py`, and `app/services/__init__.py`. All three are
    implied by adding endpoints; the worker flagged them rather than hiding them.
  - **Carry into T-011 (the worker needs to know this):** `current_session` **404s** without a
    cookie — it never creates one. The upload endpoint is the one implicit creator, so T-011 needs
    its own "get the active session, or create one" dependency rather than reusing
    `current_session`. `docs/API.md` §1 and the T-011 brief already say this; the manager is
    making sure the worker does not have to rediscover it.
  - **Carry into T-012:** an expired session is *invisible* (`find_session_by_token` treats
    `delete_after <= now` as gone) but its **row still exists**. The janitor is what deletes it —
    expiry alone is not deletion.
  - **A design consequence worth keeping:** because the browser talks to the API through the Next
    rewrite proxy (same-origin), the host-only cookie is stored for `localhost:3000` and
    `SameSite=Lax` works. The proxy design and the cookie design agree.
- next: **T-011** (document upload → local disk). It consumes `current_session` (or its own
  implicit-creating variant) and the `services/session.py` helpers.
