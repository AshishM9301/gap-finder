# T-046 · "New JD": analyse the same resume against another job description

- status: done
- quest: Q4
- depends: T-040
- owner: -
- updated: 2026-11-16 23:58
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

- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean → lint `0`, typecheck
      `0` (`Types generated successfully`), build `0` (5 routes)
- [x] `cd apps/web && pnpm test` → all pass, and the count is printed in the report → **`tests 74 /
      pass 74 / fail 0`** (56 before, +18 new)
- [x] the report page has a **"New JD"** button at the **top** — a test renders the page and
      asserts the button is there and is above the report's content → `structure.test.ts` reads the
      page's return block and asserts `New JD` comes before `{body}` (the report) and before
      `<PreviousAnalyses`; the page renders it in the top action bar
- [x] clicking it opens a **JD textarea** — the same field the wizard uses (a test asserts the
      same component is rendered) → `NewJdPanel` imports and renders `JdField` from
      `../jd-field` (the wizard's component); `structure.test.ts` asserts both
- [x] pasting a JD and submitting it **analyses the same resume**: the request carries the **same**
      `document_id` and the new `jd_text` — a test asserts the request body (and that **no second
      upload** happens) → `new-jd.test.ts` (the request's keys are exactly `document_id` + `jd_text`,
      no file; the same id; blank text is null); live: `document_count` was **1** after the upload
      and **1** after the second analysis
- [x] the new analysis **replaces the report view** and the progress runs again (the SSE stream is
      reopened for the new job) → the panel calls `onStarted(id)` → the page `router.push`es to
      `/analysis/{id}`; `ReportPage`'s effect keys on `jobId`, so the new job's stream/poll starts.
      Live: the second job ran and its report came back (43.8 / weak)
- [x] the **earlier analyses stay in the session** and can be **re-opened** from a list: the list
      shows each analysis (the score, the band, the created time) and clicking one opens its
      report — a test asserts the list and the navigation → `analyses.test.ts` (score/band label,
      the `/analysis/{id}` href, the payload order, the current marker); live: 2 rows, and job 1's
      result answered **200** after job 2
- [x] the list is **empty-safe**: a session with no analyses shows an empty state, not a crash →
      `analysisRows([])` is `[]` and the component renders "No analyses yet."
- [x] the analyses list shows the **score and the band** — the api's `JobSummary` carries them (a
      test on the api side and on the web side) → api `test_the_job_list_carries_the_score_and_band`
      (already, T-040) plus the new field tests; web `a finished analysis shows its score and band`
- [x] a job that is **still running** appears in the list and shows its progress, and re-opening it
      shows the live progress → `analysisRows` gives `state "running"`, `detail "40%"`; opening the
      row goes to the report page, which streams/polls that job
- [x] a **failed** analysis appears in the list with its error — the fixed, user-safe sentence, not
      a stack trace → the ai list carries `Job.error`, `JobSummary.error` carries it through,
      `analysisRows` shows it (fallback "The analysis failed."); all three tested. No live failed
      job was produced in this session (the sentences are asserted at each layer)
- [x] the "New JD" flow **keeps the session alive** while the user reads the report (the heartbeat
      slides the idle deadline on the analysis view) — a test asserts the heartbeat is active there →
      `reportHeartbeat(phase).keepAlive` is true for queued/running/done/failed/cancelled and false
      only for `empty`; the page wires `useSessionHeartbeat({ keepAlive: reportHeartbeat(phase)… })`
      (asserted by `structure.test.ts`)
- [x] **ending the session** from the report page clears the list too — the purge removes the rows
      **and** the files (T-012) and the page returns to the start → live: `DELETE /api/v1/session` →
      `{"deleted":true,"documents_deleted":1}`, then `GET /api/v1/jobs` → **404 invalid_session**;
      rows for that session: **sessions 0, documents 0, jobs 0, analyses 0**; the uploads folder is
      gone. The page's EndSession pushes `/`.
- [x] the end-to-end check against the running stack: a resume → JD 1 → a report → "New JD" → JD 2 →
      a second report → the list shows **both** → re-opening the first works — and the manager's
      report says which numbers it saw → **job 1 score 85.0 / strong** (4 matched, 1 gap), **job 2
      score 43.8 / weak** (1 matched, 4 gaps) on the **same document**; the list had 2 rows, newest
      first (job 2), each with its score and band; re-opening job 1 → 200 with its score;
      `document_count` 1 → 1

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

- 2026-11-16 s-20261116-1240: claimed. Added the resume id + error to the session's job list (ai),
  the error to `JobSummary` and the resume id to `JobState` (api), then the "New JD" button/panel,
  the analyses list on the report page and the heartbeat, with view-model tests.

## Report

### 2026-11-16 · worker s-20261116-1240

- **changed**
  - `apps/ai/app/api/v1/sessions_internal.py` — the session's job list (`SessionJob`) now carries
    `document_id` (the resume the analysis used) and `error` (the fixed, user-safe sentence of a
    failed run). The api needs the first for "New JD"; the page needs the second for the list.
  - `apps/api/app/schemas/job.py` — `JobSummary.error` and `JobState.document_id` (both optional,
    additive).
  - `apps/api/app/api/v1/jobs.py` — the list maps `error`; `_ensure_job` now **returns** the
    session's summary, and `job_status` takes `document_id` from it (the ai's job-status payload does
    not carry the resume, and touching the ai's job API was out of scope).
  - `apps/web/src/lib/api/client.ts` — the two fields on `JobStatus` / `JobSummary`.
  - `apps/web/src/lib/report/new-jd.ts` — `newJdState(documentId)` and `newJdRequest(documentId, jd)`,
    the latter **reusing the wizard's `buildJobRequest`**, so the trim, the blank rule and the
    `jd_text` / `jd_document_id` split cannot drift; it never touches `uploadDocument`.
  - `apps/web/src/lib/report/analyses.ts` — the list's view model: one row per analysis with its
    state, the score/band label, the progress or the failure sentence, the report href and the
    `current` marker; order is the payload's (newest first).
  - `apps/web/src/lib/report/view.ts` — `reportHeartbeat(phase)`: the report view is activity
    (AD-014), so the page keeps the session alive.
  - `apps/web/src/components/report/new-jd-panel.tsx` — the panel: the wizard's `JdField`, then
    `createJob` with the same resume and a new JD, then `onStarted(jobId)`.
  - `apps/web/src/components/report/report-page.tsx` — a **"New JD"** button in the top action bar
    (before the report content), the panel when open (it pushes `/analysis/{id}` on success), the
    heartbeat, and `<PreviousAnalyses currentJobId={jobId} />` under the report.
  - `apps/web/src/components/previous-analyses.tsx` — rewritten on `analysisRows`: score/band,
    progress while running, the error when failed, the current row marked, a 5 s refresh while the
    list is visible, and the "No analyses yet." empty state.
  - tests: `apps/api/tests/test_jobs.py` (fake dispatch carries the resume id / error; two new
    tests), `apps/ai/tests/session_endpoints/test_session_endpoints.py` (the list's new fields; one
    new test), `apps/web/src/lib/report/analyses.test.ts`, `new-jd.test.ts`, `structure.test.ts`
    (new) and a `reportHeartbeat` case in `view.test.ts`.
  - `docs/tasks/README.md` + this file — the row, the work log, this report.

- **verified** (real output)
  - `cd apps/web && pnpm lint` → exit 0 · `pnpm typecheck` → `Types generated successfully`, exit 0 ·
    `pnpm build` → exit 0, five routes · `pnpm test` → **`tests 74 / pass 74 / fail 0`**.
  - `docker compose exec -T api ruff check . && ruff format --check .` → clean (52 files) ·
    `docker compose exec -T ai …` → clean (128 files).
  - `docker compose exec -T api pytest -q tests/test_jobs.py` → **19 passed** (17 + 2 new);
    `… ai pytest -q tests/session_endpoints` → **13 passed** (12 + 1 new).
  - full suites: api **`82 passed`** (80 + 2), ai **`282 passed, 8 skipped`** (281 + 1; the 8 is the
    live provider group, keys blanked).
  - **the end-to-end flow on the running dev stack** (synthetic CV and JDs — no user data):
    ```
    session c2ca2800…  upload 64367088… (sha256 dedeb22e4097…)  session document_count: 1
    job 1 93f0d84f… status=done document_id=64367088…            score=85.0 band=strong gaps=1 matched=4
    job 2 511246e0… accepted (same document) status=done          score=43.8 band=weak   gaps=4 matched=1
    list: 2 analyses
      511246e0… done 43.8 weak   created 2026-11-16T07:19:12Z
      93f0d84f… done 85.0 strong created 2026-11-16T07:18:35Z
    list newest is job 2: True
    re-open job 1 result -> 200 (score present: True)
    session document_count at the end: 1
    ```
    So: **one upload, two analyses of the same resume**, the list newest first with both scores, the
    first report re-openable, and `document_count` never left 1 (no second copy of the CV).
  - **ending the session** (the same flow, then the modal's request): `DELETE /api/v1/session` →
    `{"deleted":true,"documents_deleted":1}`; `GET /api/v1/jobs` → **404 invalid_session**; the
    database had **0** sessions, documents, jobs and analyses for that id; the `uploads/` folder was
    gone.
  - the page itself: the panel is the wizard's `JdField` and the button sits in the top bar (source
    test), the site builds and serves (`/analysis/[jobId]` dynamic route unchanged).

- **issues**
  - **`docs/API.md` is now one step behind** (out of this task's file list): `GET /api/v1/jobs`
    gained `error` and `GET /api/v1/jobs/{id}` gained `document_id`, both optional/additive, so
    nothing breaks — but the contract doc should show them. Flagged for the manager's doc pass.
  - **"a test renders the page" is a source-order test, not a DOM render.** This repo's suite is
    `node --test` over the pure view models (there is no React renderer and no jsdom), so
    `structure.test.ts` reads `report-page.tsx`'s return block and asserts the render order, and the
    view models carry the behaviour. That is honest about *how* the checks are proven; the live E2E
    above is the end-to-end evidence.
  - **The test files were not in the brief's `files:` list**, but its Done-when asks for "a test on
    the api side and on the web side" — so `apps/api/tests/test_jobs.py` and
    `apps/ai/tests/session_endpoints/test_session_endpoints.py` were extended (the minimum: the
    fake dispatch's new fields and two/one focused tests).
  - **The panel shows the wizard's `JdField` with its own "2 · The job description" heading.** The
    brief insists on the *same* component (and it is the right call — one field, one cap, one
    trim), so the numbering is a cosmetic oddity on the report page; parameterising the heading
    would be a component change this task does not need.
  - The list polls every 5 s while it is visible (the page already polls the job every 1.5 s), so a
    running analysis's row stays current. No live **failed** job was produced in the E2E; the
    failure sentence is asserted at the ai, api and view-model layers instead.
  - `apps/ai/app/api/v1/jobs.py` (the job-status endpoint) was **not** touched — `JobState`'s
    `document_id` is filled by the api from the session list, as the brief allows.

- **next:** Q4's tail is **T-044** (live course/cert search — optional, needs a search key). The doc
  refresh in `docs/API.md` and (optionally) the report page's own heading for the reused JD field
  are the only loose ends this task leaves.


## Blocker

## Manager diagnosis

## Manager review

### 2026-11-16 · manager s-20261116-2358 — T-046 verification ("New JD") — **accepted**

- verdict: **accepted** — the flow works, end to end, **in the browser**, with one upload and two
  analyses of the same resume.
- checked: the worker's own E2E script re-run independently, the whole journey driven **through
  the real UI** in a browser (upload → JD → Analyse → report → **New JD** → JD 2 → second report →
  the list → re-open), the request bodies read out of the network log, the purge proved against the
  database and the disk, and every suite re-run.

**The API flow, re-run by the manager (the worker's own script, unchanged):**

```
session: 2e717936… delete_after=2026-11-16T08:37:48Z
upload:   7fcd210a… sha256=dedeb22e4097…
session document_count after the upload: 1
job 1:    9b9ef2a9… status=done step=done document_id=7fcd210a…
job 1:    score=85.0 band=strong gaps=1 matched=4
job 2:    5f077a43… status=done document_id=7fcd210a…      <- the SAME resume
job 2:    score=43.8 band=weak gaps=4 matched=1
list:     2 analyses
          5f077a43… status=done score=43.8 band=weak  created=2026-11-16T08:08:38Z
          9b9ef2a9… status=done score=85.0 band=strong created=2026-11-16T08:07:49Z
list newest is job 2: True
re-open:  job 1 result -> 200 (score present: True)
session document_count at the end: 1
```

**The same flow, driven through the real UI in the browser** (the manager's own session, the
synthetic CV):

| step | what the browser showed |
|---|---|
| upload | the zone accepted the file, **Next** went live, the list showed the empty state **"No analyses yet."** |
| analyse | the app pushed to `/analysis/{id}` (a client-side route change) and streamed the progress: **35%**, "Extracting the candidate profile." |
| the report | **85.0 / 100 · Strong fit**, the four tabs (Gaps / Learning plan / Certifications / Resume tips & Fit), the download links |
| **New JD** | the button sits in the **top action bar** (screenshot), `aria-expanded` flips, and it opens a panel with **the wizard's own field**: the same `JdField` component, the same **20 000** cap, the same "Paste text / Upload file" modes |
| the second analysis | the network log shows **both** job POSTs carrying the **same** `document_id` (`a4d921ba-…`) and the new `jd_text` — and **exactly one** `POST /api/v1/documents` in the whole session: **the resume is never uploaded twice**. `document_count` stayed **1** |
| the second report | the view **replaced** itself: **43.8 / 100 · Weak fit**, 1 matched, 4 gaps, 5 extra — the progress ran again |
| the list | both rows, **newest first**, each with its score and band and its time: *43.8 / 100 · Weak fit* (1:49:31 PM) over *85.0 / 100 · Strong fit* (1:47:20 PM); the current row carries `aria-current="true"` |
| re-opening | clicking the older row switched the route to `/analysis/9c8a2691-…` and the report to **85.0 / 100 · Strong fit** (4 matched, 1 gap) — the marker moved with it |
| the heartbeat | the api's log shows `POST /api/v1/session/heartbeat → 200` **with no user activity at all** (a pure keep-alive tick on the report view) — the reader is not swept out (AD-014) |
| ending the session | `DELETE /api/v1/session` → `{"deleted":true,"documents_deleted":1}`; `GET /api/v1/jobs` → **404**; the database: **sessions 0, documents 0, jobs 0**; the session's uploads **folder gone** — the list dies with the session (T-012) |

**One item the worker could not prove live, the manager proved live:** a **failed** analysis in the
list. The manager's own first CV (a longer, realistic one) made the model cite evidence that is not
in the document, so the job failed — and the list carried the **fixed, user-safe sentence**
(*"The model cited evidence that is not in the document."*), never a stack trace, next to the
successful row. The worker's session produced no failed job, so the sentence was only asserted at
the three layers; it is now **observed**.

**Suites, re-run by the manager:** web **lint 0 / typecheck 0 / test 0 (74 tests, 74 pass, 0 fail)
/ build 0** (five routes) · api **82 passed** · ai **288 passed, 2 skipped** (the two skips are the
documented "the docs are not in the image" ones) · `ruff check` + `ruff format --check` clean in
both services.

**The contract doc was one step behind — the manager fixed it.** The worker flagged it correctly:
`docs/API.md` did not show `GET /api/v1/jobs` at all (a gap from T-029/T-040, not from T-046), nor
the new `document_id` on `GET /api/v1/jobs/{id}`, nor the new `error` on either list. The manager
updated §1 and §2. Two loose ends went to `docs/BACKLOG.md`: the **generated api types are stale**
(`types.ts` predates the jobs endpoints; the web hand-writes those types) and the list shows its
**empty state when the request fails**, not only when the session is really empty (pre-existing).

**The quest's acceptance line was wrong and the manager corrected it:** it still said
`docker compose -f docker-compose.prod.yml up -d` migrates the database, which T-045 decided
against (no boot migration — the release step is *migrate → seed → start*).

**Accepted.** T-046 is done, and with it **Q4 is closed** (T-044 stays optional and parked until
there is a search key).
