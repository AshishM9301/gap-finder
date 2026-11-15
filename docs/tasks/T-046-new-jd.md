# T-046 · "New JD": analyse the same resume against another job description

- status: ready
- quest: Q4
- depends: T-040
- owner: -
- updated: 2026-11-15
- files: apps/web/src/app/analysis/**, apps/web/src/components/**, apps/web/src/lib/api/**, apps/web/src/lib/**, apps/web/src/**/*.test.ts, apps/api/app/api/v1/jobs.py, apps/api/app/schemas/job.py, apps/ai/app/api/v1/sessions_internal.py

## Goal

The user has a resume and one JD. They get a report. Then they think of another job — and they do
**not** want to upload the resume again.

At the **top of the report view** there is a button — **"New JD"**. Clicking it opens a **JD
textarea** (the same field the wizard uses). The user pastes a JD and the app **analyses the same
resume against it**. The earlier analyses **stay in the session** and can be re-opened from a list.

## Context you need

- **This does not need a new API contract.** `POST /api/v1/jobs` already takes
  `{document_id, jd_text}` — the same document, a new JD. **The resume is not re-uploaded.**
- **The session's analyses list exists**: `GET /api/v1/jobs` → `list[JobSummary]`. Its summary
  carries `{id, status, step, progress_pct, created_at}` — **no score and no band** (T-040 adds
  them; this task uses them).
- The report page (T-040) is the host of the button and of the list.
- The JD textarea already exists: the wizard's `JdField` component (`src/components/jd-field.tsx`)
  — the same field, the same validation, the same 20 000-character cap (the api's).
- **The analyses list is the session's history**: the jobs belong to the session and die with it
  (T-012's purge removes the rows **and** the files).
- `fetch()` lives **only** in `src/lib/api/client.ts` (the ESLint rule bans it elsewhere).
- The **heartbeat** matters here: the analysis view is activity (`AD-014`) — the wizard already
  slides the idle deadline while the user is on the analysis step. The report view must do the
  same, or a long session dies under the user while they read.

## Done when

- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean
- [ ] `cd apps/web && pnpm test` → all pass, and the count is printed in the report
- [ ] the report page has a **"New JD"** button at the **top** — a test renders the page and
      asserts the button is there and is above the report's content
- [ ] clicking it opens a **JD textarea** — the same field the wizard uses (a test asserts the
      same component is rendered)
- [ ] pasting a JD and submitting it **analyses the same resume**: the request carries the **same**
      `document_id` and the new `jd_text` — a test asserts the request body (and that **no second
      upload** happens)
- [ ] the new analysis **replaces the report view** and the progress runs again (the SSE stream is
      reopened for the new job)
- [ ] the **earlier analyses stay in the session** and can be **re-opened** from a list: the list
      shows each analysis (the score, the band, the created time) and clicking one opens its
      report — a test asserts the list and the navigation
- [ ] the list is **empty-safe**: a session with no analyses shows an empty state, not a crash
- [ ] the analyses list shows the **score and the band** — the api's `JobSummary` carries them (a
      test on the api side and on the web side)
- [ ] a job that is **still running** appears in the list and shows its progress, and re-opening it
      shows the live progress
- [ ] a **failed** analysis appears in the list with its error — the fixed, user-safe sentence, not
      a stack trace
- [ ] the "New JD" flow **keeps the session alive** while the user reads the report (the heartbeat
      slides the idle deadline on the analysis view) — a test asserts the heartbeat is active there
- [ ] **ending the session** from the report page clears the list too — the purge removes the rows
      **and** the files (T-012) and the page returns to the start
- [ ] the end-to-end check against the running stack: a resume → JD 1 → a report → "New JD" → JD 2 →
      a second report → the list shows **both** → re-opening the first works — and the manager's
      report says which numbers it saw

## Files you may touch

- `apps/web/src/app/analysis/**` (the report route, the "New JD" button, the analyses list)
- `apps/web/src/components/**` (the list, the JD dialog, reusing `JdField`)
- `apps/web/src/lib/api/**` (the typed calls) and `apps/web/src/lib/**` (the helpers)
- `apps/web/src/**/*.test.ts`
- `apps/api/app/api/v1/jobs.py`, `apps/api/app/schemas/job.py` (if the list needs more)
- `apps/ai/app/api/v1/sessions_internal.py` (if the session's jobs need more)

## Do not touch

- `apps/ai/app/analysis/**`, `apps/ai/app/evaluation/**` — the report is built and gated.
- `apps/api/app/services/job_dispatch.py` — the relay's contract.
- `apps/api/app/api/v1/sessions.py` — the session's lifecycle is done (T-010/T-012/T-015).
- The pinned dependency versions.

## Notes / gotchas

- **The resume is not re-uploaded.** The whole point is that the document is already in the
  session. A second upload would be a second copy of a user's CV on disk — and the privacy promise
  says one session, one set of files.
- **The JD field is the wizard's field.** A second, slightly different textarea is how the two
  flows drift apart (the 20 000-character cap, the trim, the file mode).
- **The list is the session's history, not a report archive.** It dies with the session.
- **The user can analyse the same resume against the same JD twice** — that is their business; the
  list shows both.
- **The heartbeat matters on the report view**: it is activity, and a session that dies under a
  reading user loses their report (`AD-014`).
- **A failed analysis stays in the list** with its error — hiding it would make the list look
  broken.
- **Do not put "New JD" inside the tabs.** It is the action for the whole view: at the **top**, where
  the user looks for it after reading the first report.

## Research notes

- The flow was designed with the user and is recorded in
  [`docs/quests/Q4-report-and-polish.md`](../quests/Q4-report-and-polish.md) §Notes: the wizard
  ends at **Analyse**, the analysis/report view appears, the button is at the **top** of it, the
  JD textarea is the wizard's field, the **same resume** is analysed, and the earlier analyses stay
  in the session.
- `GET /api/v1/jobs` exists (the session's analyses); its summary has no score or band today —
  **T-040 adds them**, and this task shows them.

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
