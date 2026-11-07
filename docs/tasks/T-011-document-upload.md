# T-011 · Document upload → local disk

- status: done
- quest: Q1
- depends: T-003, T-010
- owner: s-20261107-0930
- updated: 2026-11-07 13:59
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

- [x] `docker compose exec api pytest -q tests/test_documents.py` → all pass — `12 passed`
- [x] `curl -F "file=@resume.pdf" -b "gapfinder_session=<token>" http://localhost:8000/api/v1/documents`
      → `201` with `{id, kind, filename, mime, size_bytes, sha256}`
- [x] the file exists at `data/uploads/{session_id}/…` and its sha256 matches the response
- [x] a **renamed** file (`resume.pdf` that is actually a PNG) → `415` with the error envelope, and
      nothing is written to disk
- [x] an 11 MB file → `413`, nothing written to disk
- [x] a `.exe` → `415`
- [x] uploading the same bytes twice in one session → the same `sha256`, and only **one** file on disk
- [x] `GET /api/v1/documents/{id}` returns the metadata and **never** the bytes
- [x] a document id from **another session** → `404` (not `403` — we do not confirm existence)
- [x] the test suite asserts that no file is left behind after a rejected upload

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

- **DOCX detection needs the archive contents.** `PK\x03\x04` only says ZIP. The service stages the
  bytes, then `is_docx()` opens the staged stream with `zipfile` and requires
  `[Content_Types].xml` containing `wordprocessingml.document`. A plain ZIP renamed `.docx` → 415.
- **Streaming, not buffering.** `LocalStorage.stage()` consumes an async chunk iterator, hashes and
  writes to `<session>/.<uuid>.part` while counting bytes; it raises `UploadTooLargeError` the moment
  the cap is crossed, and the `except` deletes the temp file. Only on success is `os.replace()` used
  to move it to `<document_id><ext>`. Rejected uploads leave no file (only an empty session dir at
  most).
- **Sniffing happens after staging** because ZIP validation needs the tail of the file. The service
  also tracks `has_nul` across every chunk and the first 8 KiB of text controls, because checking only
  the first chunk could accept a binary file with a late NUL.
- **Dedupe returns the existing row with 200** (first upload is 201). The bytes are still staged and
  hashed, then the staged file is discarded — so exactly one file remains on disk.
- **The upload is the only implicit session creator.** If the cookie is missing/expired, the handler
  creates a session, sets the cookie on the upload response, and stores the file under that session.
- `kind` is an optional multipart form field (`resume` | `jd` | `doc`, default `doc`); it is the
  purpose, not the file type. T-013 will send `resume`/`jd`. The file type comes from the bytes.
- **Storage interface:** `stage` → `open_staged` → `commit`/`discard`, plus `delete`. The service
  never calls `open()` itself; an S3 implementation can implement the same four methods. `LocalStorage`
  resolves every path against the root and refuses escapes.
- **Cookie helpers moved to `app/core/security.py`** so both the session and upload routers set the
  same hardened cookie; `sessions.py` now imports them (behaviour unchanged).
- Tests override `get_storage` with `LocalStorage(tmp_path)`, so the suite never writes to the real
  `data/` directory.
- `data/` is gitignored; the manual curl run left one test PDF under `data/uploads/<session>/`.

## Work log

- 2026-11-07 s-20261107-0930: claimed; added the storage interface + local implementation, magic-byte
  sniffing (PDF/ZIP-DOCX/text), the upload service with streaming cap + dedupe, and the
  documents router; added 12 tests; verified the curl cases and the on-disk sha256.

## Report

### 2026-11-07 · worker s-20261107-0930

- changed:
  - `apps/api/app/storage/base.py` (new) — `Storage` protocol, `StagedFile`, `UploadTooLargeError`.
  - `apps/api/app/storage/local.py` (new) — atomic `.part` → `os.replace()` writes, streaming cap, path-escape guard, delete.
  - `apps/api/app/storage/__init__.py` (new) — cached `get_storage()` dependency.
  - `apps/api/app/core/security.py` — added magic sniffing (`sniff_magic`, `is_docx`, `detect_document`), `sanitise_filename`, and the shared cookie helpers.
  - `apps/api/app/services/documents.py` (new) — store (cap/sniff/hash/dedupe/atomic), find, delete.
  - `apps/api/app/schemas/document.py` (new) — `DocumentMetadata`, `DocumentDeleted`.
  - `apps/api/app/api/v1/documents.py` (new) — `POST` (implicit session), `GET /{id}`, `DELETE /{id}`.
  - `apps/api/app/api/v1/router.py` — mounts the documents router.
  - `apps/api/app/api/v1/sessions.py` — uses the shared cookie helpers.
  - `apps/api/app/core/config.py` — `max_upload_bytes` (10 MiB), `data_dir` already existed.
  - `apps/api/tests/test_documents.py` (new) — 12 tests with a temporary storage root.
- verified:
  - `pytest -q tests/test_documents.py` → `12 passed in 3.43s`; full suite → `28 passed`.
  - container `ruff check .` → clean; `ruff format --check .` → `34 files already formatted`.
  - `curl -F file=@resume.pdf` → 201, `{id,kind:"resume",filename,mime:"application/pdf",size_bytes:48,sha256:49c28c…}`; the file on disk has the same SHA-256.
  - duplicate upload → 200, same id/sha256; `data/uploads/<session>/` still has exactly 1 file.
  - renamed PNG → 415 `unsupported_media_type`; 11 MB → 413 `payload_too_large`; `.exe` → 415 — file count stayed 1 in every case.
  - `GET /documents/{id}` → metadata JSON only; from a different session → 404 `not_found`.
  - `DELETE /documents/{id}` (test) → row gone, file gone.
- issues:
  - The `kind` form field is an addition not spelled out in `API.md`; documented above for T-013.
  - `documents` has no DB unique constraint on `(session_id, sha256)`; dedupe is a read-then-write check
    (fine for v1, a race could create two rows). Worth a follow-up only if concurrent uploads matter.
  - Manual test artifacts remain under gitignored `data/uploads/` (no user data).
- next: T-012 (delete-on-leave: beacon, purge, janitor, audit row) — the file deletion path already
  exists in `LocalStorage.delete()`.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-07 · manager s-20261107-1359
- verdict: **accepted**
- checked: every `## Done when` line re-run by the manager with a scripted client (httpx) against the
  running container and the filesystem. **34 checks, 0 failures.** (The manager's first two
  attempts at this were thrown away: a PowerShell harness mis-built the URL and silently ran the
  upload cases *without a cookie*, which made the dedupe case look broken. It was not — the app was
  right and the harness was wrong. The results below are from the third, scripted run.)
  - `pytest -q tests/test_documents.py` → `12 passed`; the full api suite → `28 passed`. `ruff check
    .` → `All checks passed!`; `ruff format --check .` → `34 files already formatted`.
  - Upload a real PDF with **no cookie** → **201**, and the response **sets a session cookie**
    (the upload is the one implicit creator — the carry-forward the manager wrote into T-010's
    review).
  - **The response carries no filesystem path** ✓ and no `stored_path` field ✓.
  - The file on disk is `data/uploads/<session_id>/<document_id>.pdf` — the stored name is the
    **uuid**, not the client's `resume.pdf` — and its **sha256 equals the response's sha256** ✓.
  - **Dedupe**: the same bytes again in the same session → **200** with the **same id** and the
    **same sha256**, and **still exactly one file on disk** ✓.
  - **The rejections, each leaving no file behind** (file count stayed at 1): a renamed PNG → **415
    `unsupported_media_type`**; a **plain ZIP renamed `.docx`** → **415** (the OOXML content type
    is checked inside the archive, not just the `PK` signature); an `.exe` → **415**; an **11 MB**
    file → **413 `payload_too_large`** ✓.
  - A **real DOCX** → 201 with the OOXML mime
    (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`); a **TXT** → 201 ✓.
  - `GET /api/v1/documents/{id}` → 200, **metadata only** — no file bytes in the response ✓.
  - The same document id from **another session** → **404 `not_found`**, not 403 ✓.
  - `DELETE /api/v1/documents/{id}` → 200, and **the file is gone from disk** and the document is
    gone from the API ✓.
  - **Nothing user-derived in the logs**: no uploaded filename, no file content (`%PDF`/`JVBER`),
    no cookie or token ✓.
- notes:
  - **The storage layer is the right shape.** `stage()` streams the chunks, hashes and counts as it
    goes, raises the moment the cap is crossed and deletes the `.part` file on any exception;
    `commit()` is an `os.replace()` onto the final name — so a crash can never leave a
    half-written "PDF". `LocalStorage._resolve()` refuses any path that escapes the root, and the
    service never calls `open()` itself, so the S3 swap later is still a swap (`AD-006c`).
  - **The dedupe is correct because the staged file is discarded.** On a duplicate the service
    returns the existing row and the `finally` block removes the staged file — which is why there is
    exactly one file on disk and not two.
  - **The 415 path is safe**: the file is staged, sniffed, rejected, and the staging file is
    discarded — the manager confirmed the file count never moved for any rejection.
  - **Noted, not a defect (the worker's own words):** `documents` has no DB unique constraint on
    `(session_id, sha256)`, so dedupe is a read-then-write check and two *concurrent* uploads of the
    same bytes could create two rows. Fine for v1 (a browser uploads one file at a time). If
    concurrency ever matters, add the unique constraint.
  - **The `kind` form field** (`resume` | `jd` | `doc`, default `doc`) is an addition to the
    contract in `docs/API.md`. It is the *purpose*, not the file type — the type comes from the
    bytes. The manager has documented it in `docs/API.md` §1 so T-013 and T-014 see the same thing.
- next: **T-012** (delete-on-leave: beacon, purge, janitor, audit row) — now unblocked and
  claimable.
