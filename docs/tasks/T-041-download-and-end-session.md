# T-041 · Download the report (Markdown + JSON) and "End session" from the report page

- status: ready
- quest: Q4
- depends: T-040, T-012
- owner: -
- updated: 2026-11-15
- files: apps/api/app/api/v1/jobs.py, apps/api/app/schemas/job.py, apps/web/src/components/**, apps/web/src/lib/api/**, apps/web/src/app/analysis/**, apps/web/src/**/*.test.ts

## Goal

The user leaves with the report. Two buttons on the report page — **Download Markdown** and
**Download JSON** — and the file **matches what the page showed**. And the **"End session"**
control is on the report page, not only in the wizard: one click and everything the session holds
is gone.

## Context you need

- **The api's download endpoint exists and is half right.** `GET /api/v1/jobs/{id}/download?format=md|json`
  renders the report and sets `content-disposition: attachment; filename="report.{format}"`.
  **But it always renders Markdown**: `?format=json` returns `text/markdown` with a `.json`
  filename — a file that claims to be JSON and is not. The manager verified this live (200,
  `text/markdown`). **Fix that first.**
- The report itself is `analyses.payload`, served verbatim by `GET /api/v1/jobs/{id}/result`.
  The JSON download is **that object**, byte for byte — not a re-serialisation with different keys.
- The Markdown rendering lives in the api (`_to_markdown` in `apps/api/app/api/v1/jobs.py`): the
  score and the band, then the matched / missing / excess / learning-plan sections. **It must grow**
  to cover the whole report — the certifications, the tips, the fit summary and the low-confidence
  badge — so the file and the page say the same thing.
- **"End session"** already exists: the api's `DELETE /api/v1/session` (a hard delete: the rows
  **and** the files) and the beacon `POST /api/v1/session/end`. The wizard has the modal
  (`src/components/end-session.tsx`). **The report page needs the same control**, and it must
  behave the same way: the user is told what is about to be deleted, and the deletion is total.
- `fetch()` lives **only** in `src/lib/api/client.ts` — the ESLint rule bans it everywhere else.
  A file download is a browser navigation (an `<a download>` or `window.location`), not a `fetch`;
  if you do fetch it, it goes through the client.

## Done when

- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean
- [ ] `cd apps/web && pnpm test` → all pass, and the count is printed in the report
- [ ] `GET /api/v1/jobs/{id}/download?format=json` returns **`application/json`** and the body
      **parses as JSON** — and it is the **same object** the `/result` endpoint serves (a test
      compares the parsed bodies, not the strings)
- [ ] `GET /api/v1/jobs/{id}/download?format=md` returns `text/markdown` and a body that contains
      the report's numbers — the score, the band, every gap, the learning plan, the certifications,
      the tips and the fit summary
- [ ] the Markdown **matches the page**: a test renders the payload into Markdown and into the
      page's sections and asserts the same values appear in both — the file is not a summary of the
      page, it is the page
- [ ] the report page has **two** download buttons, and each downloads the right file (the right
      name, the right content type) — a test asserts the hrefs
- [ ] the **"End session"** control is on the report page; clicking it asks for confirmation **first**
      and names what will be deleted (the resume, the analyses, the report)
- [ ] after "End session" the page is **gone**: the report is no longer reachable
      (`GET /api/v1/jobs/{id}/result` → **404**) and the browser is returned to the start
- [ ] the session's data is really gone: the analyses rows, the jobs rows and the **files** — the
      manager's check: the artefact folder is deleted and the rows are 0 (the purge is T-012's, and
      it already removes the artefact folders — T-033 verified it)
- [ ] a download of **another session's** job is **404**, not the file — the session boundary holds
- [ ] the end-to-end check against the running stack: a report → download the Markdown → download
      the JSON → "End session" → the report is 404 and the session's data is gone

## Files you may touch

- `apps/api/app/api/v1/jobs.py` (the download's format handling, the Markdown renderer)
- `apps/api/app/schemas/job.py` (if the response needs a type)
- `apps/web/src/components/**` (the download buttons, the end-session control)
- `apps/web/src/app/analysis/**` (the report route)
- `apps/web/src/lib/api/**` (the typed calls) and `apps/web/src/**/*.test.ts`

## Do not touch

- `apps/ai/**` — the report is built and gated; this task only serves and displays it.
- `apps/api/app/services/session_endpoints.py`, `apps/api/app/services/job_dispatch.py` — the purge
  and the relay are done.
- `docs/API.md` §4 — the payload's shape is the contract.
- The pinned dependency versions.

## Notes / gotchas

- **`?format=json` must be JSON.** The current behaviour is a file that lies about its own type —
  the worst kind of download bug. Fix it and **test the content type**, not just the body.
- **The JSON download is the payload, not a summary of it.** The user downloads the report; the
  page is a view of it. If the two differ, the file is wrong.
- **The Markdown is a rendering, not a copy.** The numbers must be the payload's numbers — the
  score, the band, the factors, the gaps with their evidence, the plan with the hours, the
  certifications with their issuer and their evidence, the tips and the fit summary.
- **The low-confidence badge belongs in the file too.** If the gate flagged the report, the
  download says so and names the checks — a file that hides the doubt is worse than no file.
- **"End session" is irreversible.** The modal comes first, it says what goes, and the deletion is
  the api's (T-012's) — the page must not fake it client-side.
- **The session cookie is host-only** (`AD-010`): the page and the api share a host, so the
  download is a same-origin request and the cookie comes along. Do not build a cross-origin
  download.
- **The file name** should say what it is: `report.md` / `report.json` (the endpoint already does).

## Research notes

- **The manager verified the defect live** (2026-11-15): `GET /api/v1/jobs/{id}/download` returns
  **200 `text/markdown`**, and `?format=json` returns the same Markdown with a `report.json`
  filename.
- The api's `_to_markdown` covers the score, the band, the matched / missing / excess sections and
  the learning plan — **not** the certifications, the tips, the fit summary or the badge.
- The end-session modal already exists in the wizard (`src/components/end-session.tsx`) — the report
  page reuses it, it does not write a second one.

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
