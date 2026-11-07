# T-012 · Delete-on-leave: beacon, purge, janitor, audit row

- status: ready
- quest: Q1
- depends: T-010, T-011
- owner: -
- updated: -
- files: apps/api/app/services/session_purge.py, apps/api/app/janitor/**, apps/api/app/api/v1/sessions.py, apps/api/app/api/v1/admin.py, apps/api/app/services/usage.py, apps/api/tests/test_purge.py

## Goal

When the user leaves, **everything** is gone: the uploaded files, the extracted text, the chunks, the
embeddings, the analysis and the rows. A janitor catches the browsers that never said goodbye. One
PII-free audit row survives so we can still count what happened.

## Context you need

- The privacy promise is the product (`docs/PLAN.md` §8). This task is where it becomes true.
- The endpoints: `DELETE /api/v1/session` (T-010) and the janitor's admin endpoints
  (`docs/API.md` §1, Admin).
- **The beacon endpoint is `POST /api/v1/session/end`** — `navigator.sendBeacon` can only POST, so
  the browser's `pagehide` beacon calls that, not `DELETE`. It takes **no body, no CSRF token and
  no content type**, and it does exactly what `DELETE /api/v1/session` does. It is cross-site safe
  because the session cookie is `SameSite=Lax` — the browser does not attach it to a cross-site
  POST, so a request without the cookie deletes nothing. (Documented in `docs/API.md` §1; T-013
  calls it.)
- The purge is **transactional per table** (`DELETE … WHERE session_id = ?`) and therefore testable.
  A directory sweep is not — that is why the file deletion happens after the rows, and the
  `status = deleting` marker makes a crashed purge resumable (see `AD-004`).
- **Files: delete the session's whole folder** — `data/uploads/{session_id}/` and everything in it,
  including any leftover `.{uuid}.part` staging file from an interrupted upload. Deleting only the
  rows' `stored_path` values would leave the staging files behind.
- The audit row is `session_audit` in [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §1 — **no PII**, only a
  hash of the session id, counts, tokens, cost and duration. The token/cost totals come from the AI
  service's `llm_calls` (the api service asks the AI service — it does not read its tables).
  `session_id_hash` is **sha256 of `sessions.id`** (`AD-010` — `sessions.id` is a random uuid, not
  the cookie token).
- The **orphan sweep**: every 60 seconds, delete sessions that are past `delete_after` (the beacon
  never arrived) and finish any session stuck in `deleting`.
- The beacon is the browser's `pagehide` → `navigator.sendBeacon`. That is the web app's job
  (T-013); this task builds the server side of it.

## Done when

- [ ] `docker compose exec api pytest -q tests/test_purge.py` → all pass
- [ ] upload a file, then `DELETE /api/v1/session` → the response is `{deleted: true,
      documents_deleted: 1}` and **the file is gone from `data/uploads/`**
- [ ] the test asserts **zero rows** for that session in every user-scoped table (api's *and*, via
      the AI service's purge endpoint, the ai service's) and **zero files** on disk
- [ ] `docker compose exec api pytest -q tests/test_purge.py::test_orphan_sweep` → a session whose
      `delete_after` has passed is swept by the janitor without any request
- [ ] a session that is deleted **twice** does not raise and does not double-count the audit row
- [ ] a crash in the middle of the purge leaves `status = deleting`, and the next janitor tick
      finishes it (test: simulate the crash, run the sweep, assert the data is gone)
- [ ] the audit row exists after a purge and contains **no** filename, no text, no session id in the
      clear (only the hash of `sessions.id` — `session_audit.session_id_hash`)
- [ ] deleting one session never touches another session's files (two sessions, delete one, assert
      the other's file still exists)
- [ ] `GET /api/v1/admin/janitor` → the last sweep time, the rows swept and the failures
- [ ] `POST /api/v1/session/end` (the beacon) → `{deleted: true, documents_deleted: n}` with **no
      request body and no content type**; a cross-site request **without** the cookie deletes
      nothing and returns the same idempotent shape

## Files you may touch

- `apps/api/app/services/session_purge.py` (new)
- `apps/api/app/janitor/**` (new — the sweep loop + its scheduler)
- `apps/api/app/api/v1/sessions.py` (the delete path)
- `apps/api/app/api/v1/admin.py` (new — the janitor/admin endpoints)
- `apps/api/app/services/usage.py` (new — the totals for the audit row)
- `apps/api/app/core/config.py` (the sweep interval)
- `apps/api/tests/test_purge.py` (new)

## Do not touch

- `apps/ai/**` — the AI service's purge endpoint is **its own task** (Q2/T-023). This task calls it
  over HTTP; if it does not exist yet, call it defensively (a 404 from the AI service must not break
  the local purge) and note it in the report.
- `docs/**` except your own task file.

## Notes / gotchas

- **Order matters**: mark `deleting` → delete the ai-service rows → delete the api rows → delete the
  files → write the audit row → mark `deleted` → clear the cookie.
- The janitor must be **idempotent** and must never raise out of its loop — one bad session must not
  stop the sweep.
- Use `sendBeacon`-compatible semantics server-side: the beacon is a POST with no body, so the
  endpoint must not require a JSON body or a CSRF token.
- Do not delete `session_audit`. It is the only record that the session ever existed, and it holds no
  PII.
- The `llm_calls` totals come from the AI service. If it is not running, write the audit row with
  zeroed token/cost figures rather than failing the purge.

## Research notes

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
