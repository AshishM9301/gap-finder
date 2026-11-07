# Q1 · Upload & session

- **status:** done
- **goal:** a user uploads a document and a job description, and everything is deleted the moment
  they leave.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-010 | Session lifecycle: create, extend, close, cookie | done | T-003 |
| T-011 | Document upload → local disk (magic bytes, size cap, sha256) | done | T-003, T-010 |
| T-012 | Delete-on-leave: beacon, purge, janitor sweep, audit row | done | T-010, T-011 |
| T-013 | Web upload UI + JD paste/upload + privacy banner + end session | done | T-005, T-011 |
| T-014 | OpenAPI → TypeScript types + the typed client | ready | T-003, T-015, T-016 |
| T-015 | API: the session lifetime model (idle timeout + hard ceiling) | ready | T-010, T-012 |
| T-016 | API: the status endpoint (states only, never addresses) | ready | T-004 |
| T-017 | Web: the wizard (upload → Next → JD → Next → Analyse) + the heartbeat | done | T-013, T-014, T-015 |
| T-018 | Web: the status page (its own route, public) | ready | T-014, T-016 |

## Acceptance

- A user can drop a PDF, see it accepted, and see it listed as a document.
- A file that is not really a PDF (renamed) is rejected with `415`; a file over the **10 MB** cap is
  rejected with `413`.
- The session cookie is httpOnly; the cookie token is stored hashed in `sessions.token_hash`
  (`AD-010`) and the plaintext lives only in the cookie.
- Closing the tab deletes the file and the rows. A test asserts **zero rows and zero files remain**.
- A browser that never sends the beacon is still cleaned up by the janitor within the TTL.
- The UI says, in plain words, that closing the tab deletes everything — and the "End session"
  button asks before doing it and offers "Download report" (no report yet, but the affordance and
  the copy are in place).
- **The session has two clocks** (`AD-014`): an **idle timeout** (30 min) that the client's
  heartbeat refreshes, and a **hard ceiling** (2 h) that nothing refreshes. A session that is
  heartbeating still reaches its ceiling.
- **The heartbeat only fires on real activity** — pointer/key/scroll/touch, the analysis view, or a
  running analysis — throttled to one per ~3 min. An idle tab sends nothing and is swept.
- **The status page** (`/status`) is public, works when the API is down, and shows
  `api`/`db`/`redis`/`ai` as **states only** — no URL, no DSN, no hostname, no port.
- The landing page is a **three-step wizard**: upload → **Next** → JD → **Next** → **Analyse**.

## Notes

- **The quest is complete** (2026-11-08). T-010 … T-018 are all `done` and every acceptance line
  was re-run by the manager against the running stack. Two things came out of it that the next
  quest inherits: the **two session clocks** (`AD-014`) and the **status endpoint that reports
  states, never addresses** (T-016).
- **The privacy promise is the product.** T-012 is the task that makes it true; do not mark it done
  on a "it works when I close the tab" check — the test must assert the files are gone from disk.
- The report does not exist yet, so "Download report" in T-013 is a disabled affordance with the
  right copy. It becomes live in Q4.
- The session is created **only on upload**. Browsing the landing page creates nothing.
- Deleting a session must not delete another session's files — every path is namespaced by
  `session_id`.
- **There is no tab-close dialog.** The browser's own "Leave site?" prompt cannot be customised, so
  the words live in the **privacy banner** and the close is silent and immediate.
- **The "New JD" flow** — analyse the same resume against another job description — needs the
  report page, so it lives in **Q4** (T-046). Its design is recorded in the Q4 quest notes.
