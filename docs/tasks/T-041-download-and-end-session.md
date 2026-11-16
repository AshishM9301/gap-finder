# T-041 · Download the report (Markdown + JSON) and "End session" from the report page

- status: done
- quest: Q4
- depends: T-040, T-012
- owner: s-20261115-1628
- updated: 2026-11-16 10:00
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

- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean (exit 0 each); the
      build's route table includes `ƒ /analysis/[jobId]`
- [x] `cd apps/web && pnpm test` → **48 passed, 0 failed**
- [x] `GET /api/v1/jobs/{id}/download?format=json` → **`application/json`** and the body parses;
      the parsed body **equals** `/result`'s (the api test compares the objects, and the live check
      saw 16 keys). Note: the live code already sent `application/json` — the old test only called
      `.json()` and never asserted the content type; it does now
- [x] `?format=md` → `text/markdown` with the score, the band, the factors, every gap (with its JD
      evidence and courses), the learning plan, the certifications (issuer and evidence), the tips,
      the fit summary, and the low-confidence badge with the check names when the gate failed
- [x] the Markdown is the page: the api test asserts every payload value the page renders appears
      in the file (score, band, matched quote, gap, course, cert, plan step, hours, prereq, tip,
      fit, badge)
- [x] the report page has **two** download buttons — live hrefs
      `/api/v1/jobs/{id}/download?format=md` and `…?format=json`, both `download`; `downloadPath`
      is unit-tested
- [x] **"End session" is on the report page**; the modal comes first and names what goes ("your
      uploaded files, the job description, every analysis and the report — permanently")
- [x] after ending, the page returns to `/` and the report is **404** (live: `/result` → 404)
- [x] the session's data is gone — live DB: `jobs=0, analyses=0, events=0, tasks=0, llm_calls=0`
      for the job, and `data/artifacts/{job}` no longer exists
- [x] another session's download is **404** — the api test covers result/download scoping
- [x] the end-to-end check against the running stack: report → Markdown download → JSON download →
      "End session" → the report 404 and the data gone (the live run above)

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

- **`?format=json` must be JSON — and it always was.** The manager's brief claimed a defect here
  ("the file lies about its own type"). **That claim was wrong**: the api had the `format == "json"`
  branch from the start, and the manager's live check only exercised the **default** (`?format=md`,
  which correctly returns Markdown). The claim came from reading half the function. The worker did
  not "fix" a non-defect — it **wrote the test that pins the content type**, so a regression would
  be visible now. **That is the right answer to a wrong brief.**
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

- **The manager's brief named a JSON defect that never existed.** The api's download endpoint has
  had `if format == "json": body = json.dumps(report); media = "application/json"` since T-029.
  The manager's live check (during T-040) fetched the **default** — `?format=md` — which correctly
  answers `text/markdown`, and the manager read only the `else:` branch of the function and
  concluded the json branch was missing. **The claim was an inference from a partial read, and it
  was false.** The worker checked, found the branch, and **did not change working code** — it
  added the test that asserts the content type and the body's equality with the `/result` payload,
  so the thing the manager was worried about is now **pinned**.
- **The Markdown renderer was the real gap**: it printed the matched/missing/excess lists as raw
  JSON and had no factors, certifications, tips, fit summary or badge. It now renders the whole
  report: score/band/created/models, the low-confidence badge with the failed check names, the six
  factors, matched with both quotes, every gap with its JD quote, courses (name, provider, hours,
  price, URL), certifications, the plan (step, skill, hours, free/paid, prerequisites), the tips
  and the fit summary.
- **The download is a same-origin navigation**, not a `fetch`: the report page renders two `<a
  download>` links to `downloadPath(jobId, format)` (the Next rewrite forwards the session cookie),
  and the api's `content-disposition` names `report.md` / `report.json`. `downloadPath` is the one
  place the URL is built and is unit-tested.
- **End session is reused, not rewritten**: the wizard's `EndSession` modal is rendered on the
  report page; `onEnded` does `router.push("/")`. The modal's copy now says it deletes "every
  analysis and the report" and points at the download first; the stale disabled "Download report —
  arrives in a later release" placeholder is gone.
- **The beacon still ends the session on pagehide** (`AD-014`/T-012), so a manual reload of the
  report page ends it — expected, and the report page now has the explicit control too.
- **The live check's data sweep**: after "Delete everything", `jobs`, `analyses`, `job_events`,
  `tasks` and `llm_calls` are all 0 for the job and `data/artifacts/{job}` is gone. The upload
  folder is removed by the same purge (T-012).

## Work log

- 2026-11-15 s-20261115-1628: claimed; grew the api's Markdown renderer to the whole report, added
  the JSON content-type/payload-equality tests and the cross-session download test, put the two
  download links and the End-session control on the report page, and ran the live download + end
  flow with a DB sweep.

## Report

### 2026-11-15 · worker s-20261115-1628

- changed:
  - `apps/api/app/api/v1/jobs.py` — `_to_markdown` renders the whole report (factors, both quotes,
    courses, certs, plan, tips, fit, badge); the JSON branch is unchanged and now tested.
  - `apps/api/tests/test_jobs.py` — a full-report fixture, the JSON content-type + body equality,
    the Markdown content assertions, and another session's download → 404.
  - `apps/web/src/lib/api/client.ts` — `downloadPath(jobId, format)`, used by `downloadJob` and the
    page's links.
  - `apps/web/src/components/report/report-page.tsx` — two download links (when the report is
    ready) and `<EndSession onEnded={() => router.push("/")} />` in a control bar.
  - `apps/web/src/components/end-session.tsx` — the confirmation names the analyses and the report,
    and the stale disabled download placeholder is removed.
  - `apps/web/src/lib/report/view.test.ts` — the `downloadPath` test.
- verified:
  - `pnpm test` → `48 passed`; `pnpm lint` / `pnpm typecheck` / `pnpm build` → exit 0.
  - api suite → `76 passed`; `ruff check .` / `ruff format --check .` → clean.
  - live: both downloads returned the right content types and file names; the Markdown contained
    the score, gaps, plan, certs, tips and fit; the JSON parsed to 16 keys.
  - live "Delete everything": the page returned to `/`, `/result` → **404**, and the job's rows
    (`jobs`, `analyses`, `job_events`, `tasks`, `llm_calls`) were all **0**; the artefact folder was
    deleted.
- issues:
  - **The reported JSON defect did not reproduce** — the live endpoint already answered
    `application/json`; the old test would not have caught it either way. The new test asserts the
    content type, so a regression is visible now.
  - The **Markdown is a rendering, not a byte copy**: the file carries the payload's values but
    formats them; the JSON download is the payload verbatim (the test compares parsed objects).
  - A page reload still ends the session (the `pagehide` beacon); the report page now also ends it
    explicitly.
- next: T-042 (`/ops`), then T-043 (the golden dataset + CI).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-16 · manager s-20261116-1000 — T-041 verification (the download + "End session") — **accepted**

- verdict: **accepted** — and the manager's own brief contained a **false claim**, which the worker
  caught and handled better than the manager wrote it.
- checked: every `## Done when` line re-run by the manager, the downloads fetched **and opened in
  a real browser**, and the purge measured in the database.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pnpm test` / lint / typecheck / build | **48 passed** · exit 0 · exit 0 · exit 0 |
| the api suite / ruff | **76 passed** · `All checks passed!` · `50 files already formatted` |
| the **Markdown** download | `content-type: text/markdown; charset=utf-8`, `filename="report.md"`, 2545 bytes — and the body renders the **whole** report: the score and the band, the created time, the models, the **six factors**, the matched with **both** quotes, every gap with its JD quote + its courses (name, provider, hours, free, URL) + its certifications, the excess, the certifications (required/held/issuer + both quotes), the **learning plan** (step, hours, free, prerequisites), the tips and the fit summary |
| the **JSON** download | `content-type: application/json`, `filename="report.json"`, parses to the **16 keys** — and the parsed body is **identical to the `/result` payload** ✓ |
| **the download in a real browser** | the manager clicked **"Download Markdown"** on the report page: the browser downloaded **`report.md` (text/markdown, 2466 bytes, completed)** and the file is the report (56 lines, the score/band, the factors, the matched with both quotes) ✓ |
| another session's download | **404** ✓ — the session boundary holds |
| **the file's encoding** | the em dash and the curly quotes are **intact UTF-8** (the console mangles them; the file does not) |
| **"End session"** | the confirmation comes **first** and says what goes: *"This deletes your uploaded files, the job description, every analysis and the report — permanently. Nothing can be recovered. **Download the report first if you want to keep it.**"* — with **Cancel** / **Delete everything** ✓ |
| **the purge, measured** | before: 1 job, 1 analysis, 13 events, 1 task, 3 llm_calls, **4 artefact files**; after `DELETE /api/v1/session`: **every one is 0**, the artefact folder is **gone**, and `/result` → **404** ✓ |
| the stale placeholder | the disabled *"Download report — arrives in a later release"* is gone from the modal ✓ |

### The manager's brief was wrong, and the worker did the right thing with it

The brief told the worker: **"`?format=json` returns Markdown today — a file that lies about its own
type. Fix it first."** That claim was **false**:

- the api has had `if format == "json": body = json.dumps(report); media = "application/json"` since
  T-029 — the branch was there;
- the manager's "live verification" fetched the **default** (`?format=md`, which correctly answers
  `text/markdown`) and read only the `else:` half of the function.

The worker **checked, found the branch, and did not "fix" working code**. It wrote the test that
**pins the content type and the body's equality with the `/result` payload** — so the thing the
manager was worried about is now covered, and the report says plainly that the claimed defect did
not reproduce. **That is the correct response to a wrong brief**, and the manager has corrected the
brief, the quest's notes and the board.

**The real gap was the Markdown renderer**, and that is now fixed: it used to print the
matched/missing/excess lists as raw JSON and had no factors, certifications, tips, fit summary or
badge.

**Accepted.** The user leaves with the report — in the format they asked for, matching the page —
and "End session" really deletes everything.

