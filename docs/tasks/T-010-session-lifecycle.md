# T-010 · Session lifecycle: create, extend, close, cookie

- status: ready
- quest: Q1
- depends: T-003
- owner: -
- updated: -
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

- [ ] `docker compose exec api pytest -q tests/test_sessions.py` → all pass
- [ ] `curl -i -X POST http://localhost:8000/api/v1/session` → `201` with
      `Set-Cookie: gapfinder_session=…; HttpOnly; SameSite=Lax; Path=/` and the body
      `{id, created_at, delete_after}`
- [ ] `curl -b "gapfinder_session=<token>" http://localhost:8000/api/v1/session` → the session state
- [ ] `curl -X POST -b "gapfinder_session=<token>" http://localhost:8000/api/v1/session/extend`
      → `delete_after` moves forward by roughly `SESSION_TTL_SECONDS`
- [ ] `curl -X DELETE -b "gapfinder_session=<token>" http://localhost:8000/api/v1/session` →
      `{deleted: true, documents_deleted: 0}`; a **second** call returns the same shape (idempotent)
- [ ] the row in `sessions` stores the **sha256** of the cookie value in `token_hash`, not the value
      itself (`docker compose exec api pytest -q tests/test_sessions.py::test_token_is_hashed` proves
      it — the plaintext token appears nowhere in the row)
- [ ] `GET /api/v1/session` with **no** cookie → `404` with the error envelope, not a 500
- [ ] `curl http://localhost:8000/docs` still works (the cookie does not break the docs page)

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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
