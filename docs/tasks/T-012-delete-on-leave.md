# T-012 · Delete-on-leave: beacon, purge, janitor, audit row

- status: done
- quest: Q1
- depends: T-010, T-011
- owner: s-20261107-1040
- updated: 2026-11-07 14:20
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

- [x] `docker compose exec api pytest -q tests/test_purge.py` → all pass — `9 passed`
- [x] upload a file, then `DELETE /api/v1/session` → `{deleted: true, documents_deleted: 1}` and the
      file folder is gone from `data/uploads/`
- [x] the test asserts **zero rows** for that session in every user-scoped api table and **zero
      files**; the AI-owned tables are reached through the (not yet built, T-023) purge endpoint and
      skipped defensively on 404
- [x] `docker compose exec api pytest -q tests/test_purge.py::test_orphan_sweep` → a session past
      `delete_after` is swept without any request
- [x] a session deleted **twice** does not raise and does not double-count the audit row
- [x] a crash mid-purge leaves `status = deleting`, and the next sweep finishes it (test simulates
      the crash then runs the sweep; data is gone)
- [x] the audit row exists after a purge and contains **no** filename, text or plaintext session id —
      only `sha256(sessions.id)`
- [x] deleting one session never touches another session's file (two sessions, one deleted)
- [x] `GET /api/v1/admin/janitor` → last sweep time, rows swept, failures
- [x] `POST /api/v1/session/end` (the beacon) → `{deleted: true, documents_deleted: n}` with no body
      and no content type; without a cookie it deletes nothing and returns the same idempotent shape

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

- **The AI service has no purge endpoint yet** (Q2/T-023). The client calls
  `POST {AI_SERVICE_URL}/internal/sessions/{id}/purge` (shape documented in `docs/API.md` §2) and
  `GET {AI_SERVICE_URL}/internal/sessions/{id}/usage` (a forward contract for `{job_count,
  tokens_used, cost_usd}`). Any non-2xx or connection error is swallowed: the purge continues and
  the audit row carries zeroed AI figures. The AI-owned rows therefore are **not** asserted to be
  zero by this task's tests — T-023 implements the endpoint, and its own tests cover that side.
- **Purge order** is exactly the brief's: `status=deleting` (committed marker) → AI purge → delete
  `documents` rows → delete the whole `uploads/{session_id}/` folder → insert the audit row →
  delete the `sessions` row. The marker makes a crash resumable; the audit insert checks the
  hash-keyed row first, so a resumed purge never double-counts.
- **Counts are taken before the rows are deleted.** If a crash happens after the documents are gone
  but before the audit insert, the resumed run writes a zero-count audit row (an undercount, not a
  PII leak). Acceptable; no column exists to stash the pre-delete totals.
- **Files:** `Storage.delete_session()` was added to the protocol; `LocalStorage` runs
  `shutil.rmtree` for the whole session folder via `asyncio.to_thread` (this also removes leftover
  `.part` staging files, which a per-`stored_path` delete would miss).
- **Janitor:** a plain `asyncio` task started in the FastAPI lifespan (no scheduler dependency),
  interval `JANITOR_INTERVAL_SECONDS` (default 60). It sweeps `status=deleting` **or**
  `status=active and delete_after <= now`, catches every exception per session, and records
  per-tick `rows_swept` / `failures` exposed by `GET /api/v1/admin/janitor`.
- **Beacon:** `POST /api/v1/session/end` shares `_purge()` with `DELETE /session`; it takes no body
  and no content type. `SameSite=Lax` keeps the cookie off cross-site POSTs, so an anonymous beacon
  is a no-op that still returns the idempotent shape.
- The `/admin/sessions` list is implemented too (id/status/ages/counts only, no token hash), per
  `docs/API.md` §1.
- During manual verification the janitor's own tick swept two long-expired test sessions
  (`rows_swept=2`, `failures=0`) — the safety net demonstrably works without a request.

## Work log

- 2026-11-07 s-20261107-1040: claimed; added the transactional purge service, the defensive AI
  usage/purge client, the janitor loop + per-tick state, the beacon endpoint, the admin endpoints
  and nine tests; verified delete/beacon/sweep/audit against the running stack.

## Report

### 2026-11-07 · worker s-20261107-1040

- changed:
  - `apps/api/app/services/session_purge.py` (new) — ordered hard delete, resumable marker, audit row.
  - `apps/api/app/services/usage.py` (new) — defensive AI usage fetch + AI purge call, zeros on failure.
  - `apps/api/app/janitor/sweep.py` (new) — `sweep_once`, `run_janitor`, per-tick snapshot.
  - `apps/api/app/janitor/__init__.py` (new).
  - `apps/api/app/api/v1/admin.py` (new) — `GET /admin/janitor`, `GET /admin/sessions`, `POST /admin/sessions/{id}/purge`.
  - `apps/api/app/api/v1/sessions.py` — `DELETE /session` now purges; new `POST /session/end` beacon sharing `_purge`.
  - `apps/api/app/api/v1/router.py` — mounts the admin router.
  - `apps/api/app/main.py` — starts/stops the janitor in the lifespan.
  - `apps/api/app/core/config.py` — `janitor_interval_seconds` (default 60).
  - `apps/api/app/storage/base.py`, `apps/api/app/storage/local.py` — `delete_session()`.
  - `apps/api/tests/test_purge.py` (new) — 9 tests.
- verified:
  - `pytest -q tests/test_purge.py` → `9 passed in 4.54s`; full suite → `37 passed`.
  - container `ruff check .` → clean; `ruff format --check .` → `40 files already formatted`.
  - manual: upload → `DELETE /session` → `{"deleted":true,"documents_deleted":1}`; `data/uploads/<sid>` gone; `sessions` count for the id = 0; `session_audit` row = `sha256(id)|1|48`.
  - `GET /api/v1/admin/janitor` → `{"last_swept_at":"2026-11-07T08:38:05Z","rows_swept":2,"failures":0,"running":true,"interval_seconds":60}`.
  - beacon with cookie → `{"deleted":true,"documents_deleted":1}`, folder gone; beacon with no cookie → `{"deleted":true,"documents_deleted":0}`.
  - tests cover: zero rows/files, orphan sweep, double delete (one audit row), crash resume, PII-free audit, cross-session isolation, admin purge.
- issues:
  - AI-side purge/usage endpoints do not exist yet (T-023); calls are defensive and the ai-owned
    zero-row assertion is deferred to that task. Noted in the research notes.
  - Files outside the listed set were needed: `app/main.py` (lifespan), `app/api/v1/router.py`
    (mount), `app/storage/{base,local}.py` (folder delete).
  - Test runs can leave a few active session rows until their 10-minute TTL; the janitor sweeps
    them (observed working). No user content is involved.
- next: T-013 (web upload UI + the `pagehide` beacon) and T-014 (typed client wiring); T-023 adds the
  AI-side purge endpoint.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-07 · manager s-20261107-1420
- verdict: **accepted** (with one manager-applied defect fix — see below)
- checked: every `## Done when` line re-run by the manager against the running stack, the database
  and the filesystem.
  - `pytest -q tests/test_purge.py` → `9 passed`; the full api suite → `37 passed` (39 after the
    manager's logging test). `ruff check .` → `All checks passed!`; `ruff format --check .` →
    `40 files already formatted`.
  - **The privacy promise, end to end**: upload a file → `DELETE /api/v1/session` →
    `{"deleted":true,"documents_deleted":1}` → the session's **folder is gone from disk**, **zero
    `documents` rows**, **zero `sessions` rows**, and **one audit row**.
  - **The audit row is PII-free and correct.** The manager read it out of Postgres:
    `<sha256>|1|193|0|0|0.0000` — the hash is **exactly sha256(`sessions.id`)** (`AD-010`), the
    document count and bytes are right, the AI figures are zero (the AI endpoints do not exist
    yet), and the row contains **no filename, no text and no session id in the clear**.
  - **Idempotence**: a second `DELETE` returns `{"deleted":true,"documents_deleted":0}` and there
    is **still exactly one** audit row for that session — no double count.
  - **The beacon** `POST /api/v1/session/end` → `{"deleted":true,"documents_deleted":1}`, folder
    gone, rows gone. With **no cookie** → `{"deleted":true,"documents_deleted":0}` and it deletes
    nothing — the cross-site-safe no-op the contract promises (`SameSite=Lax`).
  - **Cross-session isolation**: two independent sessions (two clients, two cookie jars) — deleting
    A leaves **B's file on disk**, **B's row** and B's working session **intact**.
  - **The janitor really sweeps, without a request.** The manager pushed a session's
    `delete_after` into the past and waited for a real tick: the session was purged, its folder
    gone, and it got an audit row. Then the manager marked a session `status='deleting'` (the
    crash marker): **the janitor finished it** — row gone, folder gone, audit row written.
    `GET /api/v1/admin/janitor` → `{"rows_swept":1,"failures":0,"running":true,"interval_seconds":60}`.
  - `GET /api/v1/admin/sessions` → 200 and **no `token_hash`** in the payload.
- notes:
  - **Defect found by the manager and fixed (the worker could not have seen it).** The api's logs
    contained **session ids in the clear** — not from the request path, but from **httpx's own
    INFO log line**, which prints the full URL of the outbound call:
    `"HTTP Request: GET http://ai:8001/internal/sessions/12ac95b4-…/usage"`. That defeats the
    reason the audit row stores `sha256(sessions.id)` — "we do not keep session ids in the clear".
    The manager fixed it in both services (`app/core/logging.py`:
    `logging.getLogger("httpx").setLevel(logging.WARNING)`) and added
    `apps/api/tests/test_logging.py` as a regression guard. Re-verified: **0 uuids** in the api's
    logs, no httpx lines in either service.
  - **The manager's own harness failed the first time — and the app was right.** The first run
    reported 5 failures. Four were the harness (it counted audit rows across *all* sessions, let
    httpx's cookie jar put both "independent" uploads in one session, and compared the janitor's
    per-tick counter in a way that could not distinguish "swept 1" from "swept 1 again"). The
    fifth was the real defect above. The re-run, with separate clients and the counting fixed:
    **19 checks, 0 failures**.
  - **The purge order is right and the marker works**: `deleting` → AI rows → api rows → **the
    session's whole folder** (so interrupted `.part` staging files go too) → audit row → session
    row. The audit insert checks the hash-keyed row first, so a resumed purge never double-counts.
  - **The AI calls are properly defensive**: `POST {ai}/internal/sessions/{id}/purge` and
    `GET {ai}/internal/sessions/{id}/usage` both return **404** today (T-023 has not built them)
    and both are swallowed — the purge completes and the audit row carries zeroed AI figures.
  - **The admin surface exposes no secrets**: ids, status, ages and counts only — no token hash,
    no filename, no content.
  - **Noted by the worker and accepted:** the counts are taken *before* the rows are deleted, so a
    crash between the delete and the audit insert writes a **zero-count** audit row — an undercount,
    never a leak. There is no column to stash the pre-delete totals.
- next: **T-013** (web upload UI + the `pagehide` beacon) and **T-014** (typed client wiring).
  **T-023** must implement the AI-side `POST /internal/sessions/{id}/purge` and
  `GET /internal/sessions/{id}/usage` that this task calls defensively.
