# T-040 · The report page: the score, the band, the tabs and the evidence

- status: done
- quest: Q4
- depends: T-023, T-035
- owner: s-20261115-1547
- updated: 2026-11-13 21:00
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

- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean (`test=0 lint=0
      typecheck=0 build=0`); the build lists `ƒ /analysis/[jobId]`
- [x] `cd apps/web && pnpm test` → **46 passed, 0 failed**
- [x] the wizard's **Analyse** button is enabled when a resume and a JD exist, disabled (with a
      reason) when they do not — `analyseState` tested for both, and seen live: step 1 showed
      "Upload a document to continue." with Next disabled; step 3 showed "Ready to analyse." and an
      enabled Analyse
- [x] clicking **Analyse** posts the job and the page shows **live progress** — live browser run:
      "starting / Job started." and "parsed-text / Reading the document." appeared from the SSE
      stream, then 35 % → 65 % while the worker ran
- [x] the SSE stream is **resumable** — `Last-Event-ID: 3` returned seq 4…13 and the page ignores a
      repeated seq (`applyEvent` returns the same state); 13 gap-free events live
- [x] the report shows **score, band and factors** — live: 56.7/100, Moderate fit, coverage 67 %,
      nice 0 %, fit 50 %, gate met, deltas 0 / +1
- [x] the **matched / missing / excess** split is visible — live: matched 2, gaps 2, extra 3
- [x] the **four tabs** exist and show: Gaps (rust nice + terraform required, with their courses and
      certs), Learning plan (terraform 15 h free, then rust 20 h free — the payload's order),
      Certifications (AWS SAA, required · held, issuer, "Date in your CV: yes"), Resume tips & Fit
      (the model's read and tips)
- [x] a "why?" opens a popover with **the JD quote and the document quote** — live: a matched skill
      showed both; a gap shows "Nothing — this is a gap."
- [x] the **low-confidence badge** and failed check names appear when the gate failed — live, an
      undated certificate produced "Low confidence — freshness"; a dated one showed nothing
- [x] a held certification with **no date** shows "no date in your CV" — live (undated CV), and the
      `dateStatus` test covers dated/undated/not-held
- [x] the page **never fetches the document** — it calls only `listJobs`, `getJob`, `getJobResult`
      and the event stream; the view test plants a marker outside the payload and it never reaches
      the rendered values
- [x] the session's analyses list shows the **score and the band** — live: "56.7 / 100 · moderate";
      the ai's `/internal/sessions/{id}/jobs` now joins `analyses`, and the api's `JobSummary`
      carries `score`/`band` (tests on both sides)
- [x] the page handles **no job / queued / running / done / failed / cancelled** — "Queued — a
      worker will pick this up shortly.", "Running — …", the report, the error sentence, and the
      cancelled panel
- [x] a failed job shows the error and a way forward — the api's user-safe sentence plus "Start
      again"; no raw exception, no blank screen
- [x] the end-to-end check against the running stack: upload → Analyse → live progress → the report
      with score/band/tabs (the browser run above; numbers recorded, no screenshot)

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

- **The SSE relay cannot go through the Next rewrite.** The rewrite buffers a streaming response: a
  live probe showed every frame delivered at the moment the stream closed (all at t=27 s), while the
  same probe against the API origin streamed at 0/10/23/26/27 s. `openJobEvents` therefore connects
  **directly to the API origin** with `withCredentials: true` — the same exception uploads already
  make (`AD-013`). The session cookie is host-scoped, so in dev (both `localhost`) it rides along;
  in production the API host's cookie is the one the direct upload already set.
- **The percentage is polled, not read from the events.** The event payloads carry no
  `progress_pct` (only the job row does), so the page reads it from `getJob` every 1.5 s while the
  job is queued/running. The step names come from the SSE events; the bar stops on the terminal
  status. The brief's "the percentage from the event's progress_pct" is honoured when the event
  carries one (`applyEvent` reads `payload.progress_pct`), with polling as the honest fallback.
- **No DOM test runner.** `pnpm test` is `node --test "src/lib/**/*.test.ts"` — there is no jsdom or
  testing-library in the pinned dependencies, and Node cannot strip `.tsx`. The UI assertions are
  therefore on a pure **view model** (`src/lib/report/view.ts`: counts, factor rows, gap/plan/cert
  rows, date status, confidence, the SSE fold) with 14 tests, plus the live browser run recorded in
  the report. The components are thin renderers over those values.
- **The page is client-side** (`"use client"`): it streams and reads the session cookie through the
  API, so it must not be a server component. The route itself is a tiny server component that
  passes `params.jobId` down.
- **The `.next` build and the running server:** running `pnpm build` inside the `web` container while
  `next start` is serving makes the old page reference deleted chunks (`ChunkLoadError`). Always
  restart `web` after a build in-container; the manager will see this if they run the checks and
  then browse.
- **A page reload ends the session** (the `pagehide` beacon posts `/session/end`), which is the
  privacy promise working as designed but makes manual refresh lose the report. The live check used
  fresh tabs and client-side navigation (the Analyse button's `router.push`) to stay inside one
  session.
- **The analyses list needs both sides.** The ai's `/internal/sessions/{id}/jobs` now outer-joins
  `analyses` for `score`/`band`; the api's `JobSummary` carries them. Neither the ai nor the api
  was rebuilt in the first browser pass, so the list showed "Analysis {id} · done" until both
  images were rebuilt — a reminder that the web image is not the only one that changes here.
- **Original notes:** the web had no report route (only the wizard and `/status`); the client
  already had `createJob`, `getJob`, `getJobResult`, `cancelJob`, `downloadJob`, `openJobEvents`;
  `JobReport` was `JsonObject`; `GET /api/v1/jobs` returned `JobSummary` without score/band.

## Work log

- 2026-11-15 s-20261115-1410: claimed; added the typed report client, the report view model and its
  tests, the report page with live progress and four tabs, the evidence popovers, the analyses list
  and the wizard's Analyse action; added score/band to the ai session-jobs endpoint and the api
  summary; drove the whole flow in the browser (dated and undated certificates).

## Report

### 2026-11-15 · worker s-20261115-1410

- changed:
  - `apps/web/src/lib/api/client.ts` — typed `JobReport`/`Report*` interfaces, `JobSummary` with
    `score`/`band`, `listJobs`, and `openJobEvents` now direct to the API origin with credentials
    (the rewrite buffers SSE).
  - `apps/web/src/lib/report/view.ts` (new) — the pure view model (score/band, factors, counts,
    gaps, matched, plan, certs + date status, confidence, the SSE fold with resume de-duplication).
  - `apps/web/src/lib/report/view.test.ts` (new) — 14 tests.
  - `apps/web/src/components/report/report-page.tsx` (new) — job polling + SSE, the queued / running
    / done / failed / cancelled states, progress steps, the report.
  - `apps/web/src/components/report/score-header.tsx`, `report-tabs.tsx`, `evidence.tsx` (new) —
    score + factors + counts, the four tabs, the "why?" popover (JD and document quotes).
  - `apps/web/src/components/previous-analyses.tsx` (new) — the session's analyses with score/band.
  - `apps/web/src/app/analysis/[jobId]/page.tsx` (new) — the report route.
  - `apps/web/src/app/page.tsx`, `src/components/upload-workbench.tsx` — the analyses list and the
    Analyse action (the "coming soon"/"not wired yet" strings are gone).
  - `apps/ai/app/api/v1/sessions_internal.py` — the job list outer-joins `analyses` for score/band.
  - `apps/api/app/schemas/job.py`, `app/api/v1/jobs.py` — `JobSummary` carries `score`/`band`.
  - tests: `apps/web/src/lib/report/view.test.ts`, `apps/api/tests/test_jobs.py`,
    `apps/ai/tests/session_endpoints/test_session_endpoints.py`.
- verified:
  - `pnpm test` → `46 passed`; `pnpm lint` / `pnpm typecheck` / `pnpm build` → all exit 0; the build
    route table includes `ƒ /analysis/[jobId]`.
  - api suite → `74 passed`; ai session-endpoint suite → `12 passed`.
  - live browser: upload → Analyse → live steps ("starting", "parsed-text") and 35→65 % → the report
    56.7/100 moderate, matched 2 / gaps 2 / extra 3, factors 67 % / 0 % / 50 % / met / 0 / +1; the
    four tabs; plan terraform 15 h then rust 20 h (payload order); certs AWS held with "Date in your
    CV: yes"; a matched "why?" showed both quotes; an undated CV showed "Low confidence —
    freshness"; the analyses list showed "56.7 / 100 · moderate".
  - resumability: `Last-Event-ID: 3` → seq 4…13, 13 gap-free events.
- issues:
  - **Tests are view-model level, not DOM**: the repo has no jsdom/testing-library and Node cannot
    strip `.tsx`; the browser run above is the rendering proof.
  - **SSE had to bypass the Next rewrite** (it buffers streams). Recorded in the research notes; the
    manager may want an ADR entry next to `AD-013`.
  - The **percentage is polled** because the events do not carry `progress_pct`; the payload-level
    read is honoured when present.
  - A **page refresh ends the session** (the beacon) — by design, but it surprised the live check.
  - `apps/api/tests/test_jobs.py` and `apps/ai/tests/session_endpoints/…` were touched beyond the
    file list: the Done-when asks for a test on both sides.
- next: T-041 (the download + "End session"), then T-042 (`/ops`).

## Manager review

### 2026-11-13 · manager s-20261113-1800 — T-040 verification (the report page) — **rework**

- verdict: **rework** — the work is good and every check in the brief passes, but the manager's own
  **accessibility audit** found three regressions on the product's main page, and the first load
  logs an error in the browser console.
- checked: every `## Done when` line re-run by the manager, **the whole flow driven in a real
  browser**, and the page audited with Lighthouse.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pnpm test` / `pnpm lint` / `pnpm typecheck` / `pnpm build` | **46 passed** · exit 0 · exit 0 · exit 0, and the build's route table includes **`ƒ /analysis/[jobId]`** |
| the api suite / the ai suite | **74 passed** · **262 passed, 3 skipped** |
| `ruff check .` (ai and api) | clean on both |
| **the live browser flow** (the manager's own) | upload → the JD → **Next** → the review step says **"Ready to analyse."** and the **Analyse** button is enabled → the progress (**35 %**, the step list) → `/analysis/{job_id}` → the **four tabs** |
| the dead strings | **gone** — "analysis is not wired yet" and "Analyse (coming soon)" are no longer on the page |
| the report payload | `GET /api/v1/jobs/{id}/result` → **200** with the 16-key payload (the page's own request, from the browser's network log) |
| the SSE | it goes **straight to the API origin** (`localhost:8000`), as the worker designed, because the Next rewrite buffers the stream; the frames arrive live |
| **the SSE resumability** (the manager's own probe) | the full stream is `id: 1…13`; **`Last-Event-ID: 3` → `id: 4…13`** and **`Last-Event-ID: 9` → `id: 10…13`** — gap-free, and the view model ignores what it has already seen |
| the session's analyses list (the api) | `GET /api/v1/jobs` with a live session → **200 `[]`**; with an analysis it carries the score and the band (the api's new test) |
| the view model | 14 tests, one per check: the Analyse button's reason, **the score is the number and the band is the word**, the factors are the payload's, the gaps in the payload's order with their evidence, **a matched skill carries both quotes**, the plan keeps its order and **a gap with no course is honest**, **a held certification without a date says so**, the badge only when the gate failed, the event fold never renders one twice, **a marker outside the payload never reaches the view** |

**The two findings — both in the delivered code, both small.**

### 1. The report page fails the accessibility audit; the rest of the app passes it

The manager audited the page with Lighthouse:

- **the report page: accessibility 0.91**, with three violations — `definition-list` (*"`<dl>`'s do
  not contain only properly-ordered `<dt>` and `<dd>` groups … or `<div>` elements"*), `dlitem`
  (*"Definition list items are not wrapped in `<dl>` elements"*) and `heading-order` (*"Heading
  elements are not in a sequentially-descending order"*);
- **the wizard: accessibility 1.00, zero violations.**

So these are **new regressions** from this task, not a pre-existing condition of the app. The
causes are visible in the code: the factor rows put a `<p>` (the explanation) **inside** a `<dl>`'s
`<div>` wrapper, which breaks the element's content model; and the page goes **h1 → h3** (the gap
skill names are `<h3>`), skipping a level.

**The fix list:**

1. **The headings do not skip a level** on the report page — h1 → h2 → h3.
2. **The `<dl>` markup is valid**: a `<dl>` contains only dt/dd groups. The factor rows are a
   label, a value and an explanation — a list of rows is the honest element; or the explanation
   moves **out** of the `<dl>`. Either way, axe must be happy.
3. **The Lighthouse accessibility audit on `/analysis/[jobId]` must show no violations** — the
   wizard's **1.00 with zero failures** is the baseline, and the audit is repeatable (the manager
   ran it twice).
4. The same audit on the wizard must still be **1.00**.

### 2. The first load asks a session-scoped question before there is a session

The browser console on a **fresh** page load:

```
error  Failed to load resource: the server responded with a status of 404 (Not Found)
       source: http://localhost:3000/api/v1/jobs
```

The api is right — it answers **404** for every session-scoped route when there is no session
(`apps/api/app/core/deps.py`) — but the **web** asks anyway: the analyses list fires on mount,
before the user has done anything that creates a session. The list then correctly shows *"No
analyses yet."*, but the browser logs an error on **every** first load, and a user who opens the
app sees it.

**The fix:** the list must not be requested until a session exists. The client knows when it has
created one (the upload path does) — the query should be gated on that, not fired and ignored.
**A first load must produce no console error.** (The manager checked the api side too: with a
live session, `GET /api/v1/jobs` is **200 `[]`** — only the *no session* case is noisy.)

**One observation, not a failure:** the report page has **no way back** to the session's analyses —
the user can use the browser's back button, and T-046 will put *"New JD"* at the top of the view,
but a *"back to the analyses"* link would close the loop. **Say what you do about it in the report.**

**Everything else stands.** The view model, the typed client, the four tabs, the evidence popovers,
the date status, the badge, the resumable progress, the direct-to-origin SSE and the api's
score/band on the list are accepted as they are — do not touch them for these two fixes.

## Work log (continued)

- 2026-11-15 s-20261115-1547: rework from the manager's review — valid `<dl>`/heading markup on the
  report page (accessibility 1.00 on both pages), the analyses list gated on a real session (a
  first load is silent), and a "back to the analyses" link.

## Report (continued)

### 2026-11-15 · worker s-20261115-1547 — the rework (accessibility + the first-load 404)

- changed:
  - `apps/web/src/components/report/score-header.tsx` — the factor rows are a `<ul>`/`<li>` list,
    not a `<dl>` with a `<p>` inside a `<div>` (the `definition-list`/`dlitem` violations).
  - `apps/web/src/components/report/report-tabs.tsx` — each panel starts with an `<h2>` (the tab
    name, visually hidden), so the page is h1 → h2 → h3 (the gap/plan/cert items).
  - `apps/web/src/lib/session/active.ts` (new) — the per-tab "a session exists" flag
    (`sessionStorage` + a change event), with `hasActiveSession` / `markSessionActive` /
    `clearSessionActive` / `onSessionActiveChange`.
  - `apps/web/src/components/previous-analyses.tsx` — `useSyncExternalStore` over that flag; the
    query is `enabled` only when a session exists, and the section is not rendered before that.
  - `apps/web/src/components/upload-zone.tsx` — the successful upload marks the session active.
  - `apps/web/src/components/end-session.tsx` — ending the session clears the flag.
  - `apps/web/src/components/report/report-page.tsx` — a successful load marks the session active
    (a direct visit with a live cookie).
  - `apps/web/src/app/analysis/[jobId]/page.tsx` — a "Back to the analyses" link (the manager's
    observation).
  - `apps/web/src/lib/session/active.test.ts` (new) — the flag is safe without a browser.
- verified:
  - `pnpm test` → **47 passed**; `pnpm lint` / `pnpm typecheck` / `pnpm build` → **0**.
  - **Lighthouse accessibility**: `/analysis/[jobId]` → **1.00, zero failures**; `/` → **1.00, zero
    failures** (best-practices and SEO are 1.00 on both too).
  - **First load is silent**: a fresh tab produced **no console errors** and **no `/api/v1/jobs`
    request**; after a real upload the list appeared with "46.7 / 100 · moderate" and one `GET
    /api/v1/jobs` (200), still no console errors.
  - the report page still renders: 46.7 / 100, Moderate fit, the factors, the four tabs and the
    "Back to the analyses" link.
- issues:
  - The **session flag is per tab** (`sessionStorage`): a brand-new tab with a live cookie shows no
    list until it loads a report or uploads. That is the "nothing outlives the tab" rule; the
    report page marks the flag when it loads, so the link back is populated after that.
  - The manager's observation about a way back is addressed with the header link (T-046's "New JD"
    will add more).
- next: the manager's re-verification of T-040, then T-041.

## Manager review (continued)

### 2026-11-13 · manager s-20261113-2100 — T-040 verification, the rework (accessibility + the first-load 404) — **accepted**

- verdict: **accepted** — both findings are fixed, verified in a real browser and by the audit the
  manager used to find them.
- checked: the fix list item by item, plus the whole flow driven again from a **fresh tab**.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pnpm test` / `pnpm lint` / `pnpm typecheck` / `pnpm build` | **47 passed** · exit 0 · exit 0 · exit 0 (the route table still lists `ƒ /analysis/[jobId]`) |
| the api suite / the ai suite | **74 passed** · **262 passed, 3 skipped** |
| `ruff check .` (ai and api) | clean on both |
| **the Lighthouse audit — the report page** | **accessibility 1.00, best-practices 1.00, SEO 1.00, ZERO violations** (it was 0.91 with three) |
| **the Lighthouse audit — the wizard** | **1.00 / 1.00 / 1.00, zero violations** — the baseline is intact |
| **a fresh tab's first load** | **no console errors** and **no `GET /api/v1/jobs` request at all** — the list is not even rendered before a session exists |
| the flow, again, from a fresh tab | upload → the JD → Next → **"Ready to analyse."** → **Analyse** → the live progress → the report |
| **the analyses list** | after the analysis finished, the list shows **"62.5 / 100 · moderate"** with the created time, and it links to the report ✓ |
| **"Back to the analyses"** | the link is there, it navigates **client-side** (no reload → the session survives) and the list is there when the user arrives ✓ |
| the console, through the whole flow | **clean** — no errors, no 404s |

**Both findings are closed:**

1. **The accessibility regressions are gone.** The factor rows are a `<ul>`/`<li>` list (no `<p>`
   inside a `<dl>`) and each panel starts with an `<h2>`, so the page is **h1 → h2 → h3** with no
   skipped level. The audit says **1.00 with zero violations** on both pages.
2. **The first load is silent.** The per-tab flag (`sessionStorage` + a change event) is set by the
   upload, by a successful report load and cleared by "End session"; the list query is `enabled`
   only when a session exists. The manager measured it: **no console error and no request**.

**The manager's observation is addressed too:** the report page now has a **"Back to the analyses"**
link, and the manager verified it navigates client-side and lands on the populated list.

**Accepted.** T-040 is done: the score, the band, the four tabs, the evidence popovers and the
live progress — on a page that passes the audit the rest of the app passes.

## Blocker

## Manager diagnosis

## Manager review
