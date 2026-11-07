# T-013 · Web upload UI + JD paste/upload + privacy banner

- status: ready
- quest: Q1
- depends: T-005, T-011
- owner: -
- updated: -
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

- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean
- [ ] `docker compose up -d` → `http://localhost:3000` shows the landing page with the upload zone,
      the JD field and the privacy banner
- [ ] dropping a PDF calls `POST /api/v1/documents` and shows the file name, size and sha256 prefix
- [ ] a file that is too large shows the API's error message (not a generic "something went wrong")
- [ ] pasting a JD works **and** uploading a JD file works — both create the same job request shape
- [ ] the privacy banner is visible on the landing page and on every page
- [ ] "End session" opens a confirm modal that names what will be deleted, offers **Download
      report** (disabled, with the copy), and only then deletes
- [ ] closing the tab fires the beacon: with the network panel open, a `POST` to
      `/api/v1/session/end` is recorded on `pagehide`
- [ ] the upload UI has loading, empty and error states — no silent failures
- [ ] `pnpm test` covers the client calls (upload, create job, end session) with a mocked fetch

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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
