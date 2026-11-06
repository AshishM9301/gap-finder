# Q1 · Upload & session

- **status:** planned
- **goal:** a user uploads a document and a job description, and everything is deleted the moment
  they leave.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-010 | Session lifecycle: create, extend, close, cookie | ready | T-003 |
| T-011 | Document upload → local disk (magic bytes, size cap, sha256) | ready | T-003, T-010 |
| T-012 | Delete-on-leave: beacon, purge, janitor sweep, audit row | ready | T-010, T-011 |
| T-013 | Web upload UI + JD paste/upload + privacy banner + end session | ready | T-005, T-011 |
| T-014 | OpenAPI → TypeScript types + the typed client | ready | T-003 |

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

## Notes

- **The privacy promise is the product.** T-012 is the task that makes it true; do not mark it done
  on a "it works when I close the tab" check — the test must assert the files are gone from disk.
- The report does not exist yet, so "Download report" in T-013 is a disabled affordance with the
  right copy. It becomes live in Q4.
- The session is created **only on upload**. Browsing the landing page creates nothing.
- Deleting a session must not delete another session's files — every path is namespaced by
  `session_id`.
