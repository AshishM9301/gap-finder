# T-040 · The report page: the score, the band, the tabs and the evidence

- status: ready
- quest: Q4
- depends: T-023, T-035
- owner: -
- updated: 2026-11-15
- files: apps/web/src/app/analysis/**, apps/web/src/components/**, apps/web/src/lib/api/**, apps/web/src/lib/**, apps/api/app/api/v1/jobs.py, apps/api/app/schemas/job.py, apps/ai/app/api/v1/sessions_internal.py, apps/web/src/**/*.test.ts

## Goal

The user sees the result. The wizard's **Analyse** button works, the page watches the job while it
runs, and the report appears: the score and the band, the matched / missing / excess split, **four
tabs** — Gaps, Learning plan, Certifications, and Resume tips & Fit — and **evidence popovers**:
a "why?" on a gap opens the JD quote and the document quote it came from.

## Context you need

- **The report already exists as data.** The api serves it verbatim: `GET /api/v1/jobs/{id}/result`
  returns the 16-key payload of `docs/API.md` §4 (score, band, factors, matched, missing, excess,
  certs_required, certs_missing, learning_plan, tips, fit_summary, low_confidence, failed_checks,
  models, created_at). **Do not reshape it** — the api serves `analyses.payload` as-is.
- **The web's client already has the calls**: `createJob`, `getJob`, `getJobResult`,
  `openJobEvents` (the SSE wrapper with the resumable cursor), `cancelJob` (`src/lib/api/client.ts`).
  `fetch()` lives **only** in that file — the ESLint rule bans it everywhere else.
- **The wizard's Analyse button is still disabled** ("Analyse (coming soon)") and the review step
  says *"analysis is not wired yet"* — **both strings are now false** and must go.
- **The session's analyses list**: `GET /api/v1/jobs` exists, but its `JobSummary` carries only
  `{id, status, step, progress_pct, created_at}` — **no score and no band**. The report page's
  job list needs them, so the ai's `GET /internal/sessions/{id}/jobs` must carry the score and the
  band and the api's `JobSummary` must pass them through. **Say in the report what you changed on
  each side.**
- **The evidence is already in the payload**: `matched[]` and `missing[]` carry `jd_evidence` and
  `doc_evidence` (the literal text of the span) and `requirement` (the JD's own wording);
  `certs_required[]` carries `evidence` (the JD's span) and `held_evidence` (the CV's span).
  **The popover shows those strings — it does not fetch anything else.**
- **`low_confidence` and `failed_checks` are user-facing.** A failed check is named
  (`schema`, `evidence`, `coverage`, `arithmetic`, `catalogue`, `freshness`). Show the badge and the
  names — a badge the user cannot act on is noise.
- **The certification's date status must be visible** (the manager's requirement from T-035): the
  freshness check fails when a certification the report claims is held carries **no date**, so the
  page must show *"held ✓ (no date in your CV)"* next to it. The entry carries the CV's span, so
  the page can tell.
- The page is a **client component** (it streams). The api is same-origin through the Next rewrite
  (`/api/v1/*` → the api service). Uploads post straight to the API origin (`AD-013`) — the report
  page does not upload.

## Done when

- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean
- [ ] `cd apps/web && pnpm test` → all pass, and the count is printed in the report
- [ ] the wizard's **Analyse** button is enabled when a resume and a JD exist, and it is disabled
      (with a reason) when they do not — a test asserts both states
- [ ] clicking **Analyse** posts the job and the page shows the **live progress**: the step names
      and the percentage move as the SSE events arrive — a test drives the event stream and asserts
      the rendered steps
- [ ] the SSE stream is **resumable**: a reconnect with `Last-Event-ID` continues where it left off,
      and the page does not re-render the events it already saw
- [ ] the report page shows the **score, the band and the factors** — and the factors are the ones
      the payload carries (a test renders a fixed payload and asserts the numbers)
- [ ] the **matched / missing / excess** split is visible with the counts
- [ ] the **four tabs** exist and show: Gaps (the missing skills, ordered by importance, with their
      courses and certifications), Learning plan (the steps, in order, with the hours and the free
      flag), Certifications (each with required/preferred, held, the issuer and the evidence), and
      Resume tips & Fit (the tips and the fit summary)
- [ ] a "why?" on a gap opens a popover with **the JD quote and the document quote** — the strings
      the payload carries; a test asserts both appear
- [ ] the **low-confidence badge** and the failed check names are shown when the gate failed, and
      nothing is shown when it passed
- [ ] a held certification with **no date** in the CV's span shows the date status ("no date in
      your CV") — a test asserts it
- [ ] the report page **never fetches the document**: the only strings on the page are the payload's
      — a test plants a marker outside the payload and asserts it is absent
- [ ] the session's analyses list shows the **score and the band** of each analysis — the api's
      `JobSummary` carries them and the ai's session-jobs endpoint supplies them (a test on both
      sides)
- [ ] the page handles the states: **no job yet**, **queued**, **running**, **done**, **failed**
      (the job's `error` is shown as it is — a fixed, user-safe sentence), **cancelled**
- [ ] a failed job shows the error and a way forward — **no** blank screen, no raw exception
- [ ] the end-to-end check against the running stack: upload → Analyse → the progress → the report
      with a score, a band and the tabs — and the manager's own report shows a screenshot-free
      description of what the page rendered (the numbers it showed)

## Files you may touch

- `apps/web/src/app/analysis/**` (the report route) and `apps/web/src/app/page.tsx` (the wizard's
  analyse action)
- `apps/web/src/components/**` (the report components, the tabs, the popovers, the progress)
- `apps/web/src/lib/api/**` (the typed calls and the types) and `apps/web/src/lib/**` (the helpers)
- `apps/web/src/**/*.test.ts` (the tests)
- `apps/api/app/api/v1/jobs.py`, `apps/api/app/schemas/job.py` (the summary carries the score/band)
- `apps/ai/app/api/v1/sessions_internal.py` (the session's jobs carry the score/band)

## Do not touch

- `apps/ai/app/analysis/**`, `apps/ai/app/evaluation/**`, `apps/ai/app/scoring/**`,
  `apps/ai/app/matching/**` — the report is built and gated; the page **displays** it.
- `docs/API.md` §4 — the payload's shape is the contract.
- `apps/api/app/services/job_dispatch.py` — the relay's contract.
- The pinned dependency versions.

## Notes / gotchas

- **Do not reshape the payload.** The api serves `analyses.payload` verbatim; the page reads the
  16 keys. If a key you need is missing, **say so in the report** — do not invent a second shape.
- **The band is not a percentage.** `strong` / `moderate` / `weak` are the bands; the score is the
  number. A gauge that shows "moderate" as 62 % is lying about the product.
- **The tips are aimed at the gaps** (T-033): a tip that names a skill the report does not list as
  missing is noise. Do not "fix" the tips on the page.
- **The learning plan's order is the signal.** The contract's plan entry has no `required` flag, so
  the required steps come **first** and the nice-to-haves after. The page must preserve the order —
  do not re-sort it by hours or by name.
- **A gap with no course** (`est_hours: 0`, `free: false`) is still a gap: show it, with the
  honest "no course in the catalogue yet" rather than a blank.
- **The unmapped requirements are a question, not a gap.** The payload does not carry them (the
  report shows them in the narrative); do not invent a fourth bucket on the page.
- **The SSE stream closes** on the terminal event — close the EventSource on `done`/`failed`, or the
  browser keeps a connection open for nothing.
- **The page is a client component** and the report arrives by polling/SSE — do not put it behind a
  server component that would try to read the session cookie on the server.
- **The progress must not lie**: the steps come from the events, the percentage from the event's
  `progress_pct`.

## Research notes

- **The web's state today:** `src/app/page.tsx` is the wizard, `src/app/status/page.tsx` is the
  public status page, and there is **no report route** — the whole page is new.
- **The client already has** `createJob`, `getJob`, `getJobResult`, `cancelJob`, `downloadJob` and
  `openJobEvents`; `JobReport` is currently typed as `JsonObject` — a typed report interface is
  worth writing here.
- **`GET /api/v1/jobs`** (the session's analyses) exists and returns `list[JobSummary]`, but the
  summary has no score or band — the ai's `GET /internal/sessions/{id}/jobs` is the source.
- **The freshness badge** needs the date status on the page — the manager's requirement from T-035,
  recorded in `docs/ARCHITECTURE.md` §7.

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
