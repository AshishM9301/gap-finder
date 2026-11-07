# T-013 · Web upload UI + JD paste/upload + privacy banner

- status: done
- quest: Q1
- depends: T-005, T-011
- owner: s-20261107-1215
- updated: 2026-11-07 14:50
- files: apps/web/src/app/**, apps/web/src/components/**, apps/web/src/lib/**

## Goal

The landing page lets the user drop a document, paste or upload a job description, and press
**Analyse** — and it tells them, in plain words, that closing the tab deletes everything. The
"End session" button asks first and offers a download.

## Context you need

- The API contract is in [`docs/API.md`](../API.md) §1. The browser talks to the api service only.
- The typed client lives in `apps/web/src/lib/api/client.ts` (the only file allowed to call `fetch`)
  with the generated types in `types.ts` (T-005).
- **The warning copy is part of the product** (`docs/PLAN.md` §8): a permanent banner — *"Nothing is
  stored. Closing this tab permanently deletes your file and results."* — plus a confirm modal on
  "End session" with a **Download report** action.
- The beacon: on `pagehide`, call `navigator.sendBeacon` to **`POST /api/v1/session/end`** — the
  beacon endpoint, because `navigator.sendBeacon` can only POST. It takes no body and no content
  type, and it does exactly what `DELETE /api/v1/session` does (`docs/API.md` §1).
- The report does not exist yet. The "Download report" affordance is present but disabled, with the
  right copy. It goes live in T-041.
- This task is the UI only. The analysis itself (the job, the progress, the report page) is Q2/Q4.

## Done when

- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean (exit 0)
- [x] `docker compose up -d` → `http://localhost:3000` shows the landing page with the upload zone,
      the JD field and the privacy banner
- [x] dropping a PDF calls `POST /api/v1/documents` and shows the file name, size and sha256 prefix
- [x] a file that is too large shows the API's error message — `Files must be at most 10 MB.`
- [x] pasting a JD works **and** uploading a JD file works — both build the same `JobRequest` shape
      (`buildJobRequest`, covered by tests)
- [x] the privacy banner is visible on the landing page and on every page (rendered in the root layout;
      checked on a 404 too)
- [x] "End session" opens a confirm modal that names what will be deleted, offers **Download
      report** (disabled, with the copy), and only then deletes
- [x] closing the tab fires the beacon: `POST /api/v1/session/end` recorded on `pagehide` (network
      panel), 200, and the session is gone afterwards
- [x] the upload UI has loading, empty and error states — no silent failures
- [x] `pnpm test` covers the client calls (upload, create job, end session) with a mocked fetch — 14 tests

## Files you may touch

- `apps/web/src/app/**` (the landing page)
- `apps/web/src/components/**` (the upload zone, the JD field, the banner, the confirm modal)
- `apps/web/src/lib/**` (the client methods, the hooks)

## Do not touch

- `apps/api/**`, `apps/ai/**`.
- `docs/**` except your own task file.

## Notes / gotchas

- **No user content in the browser console** — a failed upload logs the error, not the file.
- The banner must be visible on a small screen too; do not hide it behind a menu.
- Do not add a toast library, a form library or a drag-and-drop library in this task — the browser
  has drag-and-drop, and a form is three inputs.
- The "Analyse" button is present but its job request is a stub until Q2 lands the jobs endpoint.
  Wire it to the real endpoint if it exists; otherwise leave the button disabled **with a clear
  label** and say so in the report. Do not fake a job.
- If the user uploads a second document, the first one stays in the session (they may want to compare
  a JD file against a resume). The session's documents are all deleted together.

## Research notes

- **The Next 16 rewrite proxy cannot carry a >10 MB multipart body.** A direct `curl` to
  `:8000` with 11 MB returned `413` in milliseconds; the same request through `:3000/api/v1/...`
  returned a Next `500` after exactly 30 s and the api logged a `400` (the proxy aborted the body).
  A 9 MB body through the proxy was fine (430 ms). Uploads therefore go **directly** to
  `NEXT_PUBLIC_API_URL` (`resolveBrowserApiUrl`) with `credentials: "include"`; every other call
  stays same-origin through the rewrite. Cookies are host-scoped (not port-scoped), so the session
  set by the direct upload is still sent to the proxied calls, and the api's CORS already allows
  `http://localhost:3000` with credentials.
- **Beacon:** `window.pagehide` → `navigator.sendBeacon("/api/v1/session/end")` with no body and no
  content type. Verified by dispatching a synthetic `PageTransitionEvent("pagehide")` in the
  browser: a `POST /api/v1/session/end` was recorded (200) and a following `GET /api/v1/session`
  returned 404. The beacon component calls `sendBeacon`, not `fetch`, so the ESLint rule is untouched.
- **Server dedupe returns the same document id** for identical bytes. The workbench replaces a
  matching id instead of appending, so React keys stay unique and the "In this session (n)" list
  shows documents, not upload attempts.
- **Analyse stays disabled.** The jobs endpoint does not exist yet (Q2). `createJob()` is typed and
  unit-tested ahead of time, but the UI never calls it; the button reads "Analyse (coming soon)"
  with a title explaining why. No fake job is created.
- **Download report is present but disabled** with the T-041 copy: "Available when an analysis
  report exists — that workflow arrives in a later release."
- `pnpm test` uses `node:test` with an injectable `fetchImpl`; Node 24 provides `File` and
  `FormData` natively, so no test dependency was added. Assertions include that the multipart
  request sets **no** manual content-type (the browser must add the boundary).
- Upload failures never log the file: the UI renders `ApiError.message`, which is the API's own
  envelope message (e.g. the 10 MB sentence).
- The privacy banner lives in the root layout, so the 404 route shows it too.

## Work log

- 2026-11-07 s-20261107-1215: claimed; added the upload/JD/end-session UI, the typed upload/createJob/
  endSession client methods, the beacon, the confirm modal and 5 new client tests; regenerated the
  OpenAPI types; found and worked around the Next proxy's >10 MB stall; verified the flow in the
  browser (upload, 413 copy, JD paste/file, modal, beacon).

## Report

### 2026-11-07 · worker s-20261107-1215

- changed:
  - `apps/web/src/app/page.tsx` — landing page: header + upload workbench + API status + footer.
  - `apps/web/src/app/layout.tsx` — privacy banner + session beacon on every page.
  - `apps/web/src/components/privacy-banner.tsx` (new) — the exact warning copy.
  - `apps/web/src/components/session-beacon.tsx` (new) — `pagehide` → `sendBeacon`.
  - `apps/web/src/components/upload-zone.tsx` (new) — drop zone, loading/empty/error states, metadata.
  - `apps/web/src/components/jd-field.tsx` (new) — paste/upload toggle, 20 000-char counter.
  - `apps/web/src/components/end-session.tsx` (new) — native `<dialog>` confirm + disabled download.
  - `apps/web/src/components/upload-workbench.tsx` (new) — session state, document list, disabled Analyse.
  - `apps/web/src/lib/api/client.ts` — `uploadDocument`, `getSession`, `endSession`, `createJob`, `resolveBrowserApiUrl`, `SESSION_END_PATH`, credentials support.
  - `apps/web/src/lib/api/jobs.ts` (new) — `JdInput` + `buildJobRequest` (one shape for both JD paths).
  - `apps/web/src/lib/format.ts` (new) — bytes + short hash.
  - `apps/web/src/lib/api/types.ts` — regenerated (documents/session schemas).
  - `apps/web/src/lib/api/client.test.ts`, `apps/web/src/lib/api/jobs.test.ts` — upload/createJob/endSession/beacon/shape tests.
- verified:
  - `pnpm lint` → exit 0; `pnpm typecheck` → exit 0; `pnpm build` → exit 0; `pnpm test` → 14 pass, 0 fail.
  - browser: dropped `resume.pdf` → `POST /api/v1/documents` (201) and the card shows name/size/sha256 prefix; re-drop of identical bytes → 200.
  - browser: dropped an 11 MB file → `413` and the UI shows `Files must be at most 10 MB.`
  - browser: pasted a JD → "Job request ready"; switched to "Upload file" and uploaded `jd.txt` → request shape switches to the uploaded-file variant.
  - browser: second document → "In this session (2)" list.
  - browser: "End session" modal shows the delete copy and a disabled "Download report"; confirming issued `DELETE /api/v1/session` (200) and the UI switched to "Session ended".
  - browser: synthetic `pagehide` → `POST /api/v1/session/end` (200); `GET /api/v1/session` afterwards → 404.
  - browser: the banner is present on the 404 route too.
- issues:
  - **Uploads now bypass the Next rewrite** (direct to `NEXT_PUBLIC_API_URL`, credentials included) because the proxy stalls >10 MB bodies. This is a deviation from T-005's "same-origin only" client pattern — documented above and worth a manager note for the production overlay.
  - The jobs endpoint does not exist yet; Analyse is deliberately disabled (no fake job).
  - The synthetic `pagehide` verifies the listener + sendBeacon; a real tab close also fires it.
- next: T-014 (typed client wiring) to close Q1; T-040/T-041 turn Analyse and the report download on.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-07 · manager s-20261107-1450
- verdict: **accepted**
- checked: the checks that can be run without a browser, re-run by the manager.
  - `pnpm lint` → exit 0 · `pnpm typecheck` → exit 0 · `pnpm test` → **14 pass, 0 fail** ·
    `pnpm build` → the manager rebuilt the container image from the committed code (exit 0) and the
    app serves.
  - **The privacy banner copy is the contract copy**, verbatim: *"Nothing is stored. Closing this
    tab permanently deletes your file and results."* — and it lives in the **root layout**, so it
    shows on every route (the 404 route included).
  - **The end-session modal** names what will be deleted, offers a **disabled "Download report"**
    with the T-041 copy, and only then deletes. Errors render the API's own message.
  - **The upload zone** has the three states the brief demands — `Uploading…`, `No file yet.`, and
    an error that renders `ApiError.message` (the API's own envelope text). **The file is never
    logged** — the UI shows the message, not the file.
  - **The JD field** has both paths (paste / upload) behind one toggle and a **20 000-character
    counter** with `maxLength` — matching the API's `jd_text` cap.
  - **The beacon** is `window.pagehide` → `navigator.sendBeacon(SESSION_END_PATH)` with **no body
    and no content type** — `sendBeacon`, not `fetch`, so the ESLint fetch ban is untouched.
- notes:
  - **The architectural deviation was checked, not waved through.** The worker moved **uploads**
    off the Next rewrite proxy and onto the API origin directly. The manager reproduced the reason
    exactly: an 11 MB upload through the proxy → Next **`500` after 30.07 s** (the API logged a
    `400` — it had received a *truncated* multipart); the same upload straight to the API →
    **`413` in 260 ms**; a 9 MB upload through the proxy → `201` in 1.25 s. Next's own log names
    the cause: *"Request body exceeded 10MB … Only the first 10MB will be available"*.
    **The deviation is right** — the user must see the API's `413`, not a 30-second hang.
  - **Manager hardening:** `next.config.ts` now sets
    `experimental.proxyClientMaxBodySize: "12mb"` — **above** the API's 10 MiB cap. Next's default
    is 10 MB, which is exactly the API's cap, so a body at the boundary was truncated into a broken
    multipart (`400` → `500` → 30 s). Re-verified after the change: an 11 MB upload through the
    proxy now returns **the API's own `413` in 246 ms**, a 9 MB upload still returns `201`, and the
    "exceeded 10MB" warning is gone.
  - **The production consequence is not new, and it is now written down.** The manager checked the
    cookie flow across the two origins: a cookie set by `:8000` **is** sent to `:3000` (cookies
    are host-scoped, not port-scoped) — a proxied `GET /session` with the cookie from the direct
    upload returned the session with `document_count: 1`. The real constraint is that **the API and
    the web app must share a host**, and that already existed because the session cookie is
    **host-only** (`AD-010`) — a cookie set by `api.example.com` would never reach
    `app.example.com` regardless of the upload path. The manager recorded this as **`AD-013`**
    (the upload path and why), in `docs/ARCHITECTURE.md` §1, and in the **Q4 quest notes** so
    T-045's brief (production overlay) carries it.
  - **One check the manager could not run:** no browser is attached to this session, so the manager
    could not watch the page render or fire a real `pagehide`. Everything the UI depends on was
    verified server-side instead — the upload path (direct → `201`/`413`), the beacon endpoint, the
    copy in the components, and the client methods' unit tests (14, covering the upload, the
    `createJob` shape and the end-session call).
  - **No fake job:** the Analyse button is disabled and labelled "Analyse (coming soon)" with a
    title explaining why; `createJob()` exists and is typed and tested, but the UI never calls it
    (the jobs endpoint lands in Q2).
- next: **T-014** (typed client wiring) closes Q1. **T-040** turns Analyse on; **T-041** turns the
  download on. **T-045** must serve the API under the web app's host (`AD-013`).
