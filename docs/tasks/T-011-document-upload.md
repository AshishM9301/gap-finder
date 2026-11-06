# T-011 · Document upload → local disk

- status: ready
- quest: Q1
- depends: T-003, T-010
- owner: -
- updated: -
- files: apps/api/app/api/v1/documents.py, apps/api/app/services/documents.py, apps/api/app/storage/**, apps/api/app/core/security.py, apps/api/tests/test_documents.py

## Goal

A user uploads a PDF / DOCX / TXT and it lands on **local disk** inside their session's folder. The
file type is decided by the bytes, not by the name or the header. Oversized and unsupported files are
rejected with the documented status codes.

## Context you need

- The endpoint is specified in [`docs/API.md`](../API.md) §1 (Documents). The upload rules are the
  same section: max **10 MB** → `413`; PDF/DOCX/TXT/MD by **sniffed magic bytes** → `415` otherwise.
- The row and the path layout are in [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §1 (`documents`):
  `data/uploads/{session_id}/{uuid}.{ext}` — the path is **server-built**, never derived from the
  client's filename.
- The storage interface lives in `apps/api/app/storage/` (`local` implementation now, `s3` later —
  see `AD-006c` in [`docs/DECISIONS.md`](../DECISIONS.md)). The service code talks to the interface,
  never to `open()` directly.
- The upload **creates the session implicitly** if there is none (this is the only implicit session
  creation — see `AGENTS.md` §2 rule 7).
- SHA-256 of the bytes is stored, so the same file uploaded twice in a session is deduplicated.

## Done when

- [ ] `docker compose exec api pytest -q tests/test_documents.py` → all pass
- [ ] `curl -F "file=@resume.pdf" -b "gapfinder_session=<token>" http://localhost:8000/api/v1/documents`
      → `201` with `{id, kind, filename, mime, size_bytes, sha256}`
- [ ] the file exists at `data/uploads/{session_id}/…` and its sha256 matches the response
- [ ] a **renamed** file (`resume.pdf` that is actually a PNG) → `415` with the error envelope, and
      nothing is written to disk
- [ ] an 11 MB file → `413`, nothing written to disk
- [ ] a `.exe` → `415`
- [ ] uploading the same bytes twice in one session → the same `sha256`, and only **one** file on
      disk
- [ ] `GET /api/v1/documents/{id}` returns the metadata and **never** the bytes
- [ ] a document id from **another session** → `404` (not `403` — we do not confirm existence)
- [ ] the test suite asserts that no file is left behind after a rejected upload

## Files you may touch

- `apps/api/app/api/v1/documents.py` (new)
- `apps/api/app/services/documents.py` (new)
- `apps/api/app/storage/**` (new — the interface + the local implementation)
- `apps/api/app/core/security.py` (the magic-byte sniffing)
- `apps/api/app/core/config.py` (the size cap, the allow-list, the data dir)
- `apps/api/tests/test_documents.py` (new)

## Do not touch

- `apps/ai/**`.
- The delete-on-leave behaviour — that is T-012 (this task only stores).
- `docs/**` except your own task file.

## Notes / gotchas

- **Magic bytes, not extensions.** PDF starts with `%PDF`; DOCX is a ZIP (`PK\x03\x04`) — which means
  a ZIP that is not a DOCX must be rejected, so check the OOXML content type inside the archive, not
  just the ZIP signature. TXT/MD are plain text with no NUL bytes.
- Never trust `filename` from the client. Sanitise it for display only; the stored name is a UUID.
- The size cap must be enforced **while streaming**, not after the whole file is in memory.
- The upload must be atomic: write to a `.tmp` file in the same directory, then `os.replace()` into
  place. A crash must not leave a half-written "PDF".
- `python-multipart` is already pinned (T-001). Do not add a second upload library.
- The response must not include the absolute path on disk.

## Research notes

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
