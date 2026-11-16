# Q4 · Report & polish

- **status:** closed (2026-11-16 — every task verified by the manager; **T-044** stays optional and
  parked in the backlog until a search key exists)
- **goal:** the report page, the download, the `/ops` page, the golden-eval CI gate, and a
  production compose overlay.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-040 | The report page: the score, the band, the tabs and the evidence | done | T-023, T-035 |
| T-041 | Download the report (md + json) + "End session" from the report page | done | T-040, T-012 |
| T-042 | The `/ops` page: spend, latency, failures, per-job drilldown | done | T-020 |
| T-043 | The golden dataset + the pytest gate + CI | done | T-035 |
| T-043b | The two defects the golden dataset found | done | T-043 |
| T-044 | Live course / certification search (needs a search API key) | ready (optional) | T-034 |
| T-045 | Production compose overlay, migrations as a release step, backup runbook | done | T-002 |
| T-045b | Three sharp edges the deployment still has | done | T-045 |
| T-046 | "New JD": analyse the same resume against another job description | ready | T-040 |

Each task has a file with runnable `## Done when` checks: [`T-040`](../tasks/T-040-the-report-page.md) ·
[`T-041`](../tasks/T-041-download-and-end-session.md) ·
[`T-042`](../tasks/T-042-the-ops-page.md) ·
[`T-043`](../tasks/T-043-the-golden-dataset-and-ci.md) ·
[`T-044`](../tasks/T-044-live-course-search.md) ·
[`T-045`](../tasks/T-045-production-compose-and-runbook.md) ·
[`T-046`](../tasks/T-046-new-jd.md)

## Acceptance

- The report page shows the score, the band, the matched/missing/excess split and the four tabs;
  every gap opens the JD quote and the document quote it came from.
- The report downloads as Markdown and as JSON, and the file matches what the page showed.
- `/ops` answers "what did we spend today, per model" without a third-party tool.
- The golden dataset (≥ 20 labelled resume/JD pairs) runs in CI **with no API key** and fails the
  build when match recall or citation correctness drops below the recorded baseline.
- A fresh server: clone → set the env → **`./scripts/release.ps1`** → the app works and the
  database is migrated and seeded. (The acceptance line used to say
  `docker compose -f docker-compose.prod.yml up -d`; that was written before T-045, which decided
  that **no container migrates on boot** — the release step is *migrate → seed → start*, see
  [`RUNBOOK.md`](../RUNBOOK.md).)

## Notes

- T-044 is optional. The catalogue-only path must be good enough to ship without it.
- The CI gate must be **free and offline**. If a test needs a provider key, it does not belong in
  the gate — it belongs in a nightly job.
- `/ops` reads the AI service's `/admin/*` endpoints. It is a local tool, not a public page.
- The prod overlay keeps the same images and swaps the volume path and the env. Nothing else
  changes.
- **The cost table is still `0` ("unknown")** — the prices are per **model**, not per role (the
  flash model is ~40× cheaper than the pro one), and the user will price them later. **`/ops`
  shows tokens and calls as the primary figures** and labels the spend as unknown until the prices
  land. A page that shows "$0.00 spent" reads as "we spend nothing", which is a different and
  wrong claim.
- **The report page must show the certification's date status.** The **freshness** check fails when
  a certification the report claims is held carries **no date**, so most reports that mention a
  certification carry the badge — and a badge the user cannot act on is noise. The entry carries the
  CV's span, so the page can say *"held ✓ (no date in your CV)"*. The rule itself is the contract
  (`docs/ARCHITECTURE.md` §7, which records the trade-off).
- **The download's `?format=json` always returned JSON** — the manager's T-041 brief claimed a
  defect here ("the file lies about its own type") and the claim was **wrong**: the api had the
  branch from the start, and the manager's live check only exercised the default (`?format=md`).
  The worker did not "fix" a non-defect; it **wrote the test that pins the content type**. The
  real gap was the **Markdown renderer**, which now renders the whole report.
- **The wizard's "Analyse" button is still disabled** and the review step still says *"analysis is
  not wired yet"*. Both strings are false now — T-040 replaces them.
- **The session's analyses list has no score or band** (`JobSummary` carries only the id, the
  status, the step, the progress and the created time). T-040 adds them, and T-046 shows them.
- **T-045 must serve the API under the web app's host.** The session cookie is **host-only**
  (`AD-010`), so the API and the web app already have to share a host — and the upload posts
  straight to the API origin (`AD-013`). A reverse proxy that routes `/api/*` to the api service
  satisfies both at once. A split-host deployment (web on `app.example.com`, api on
  `api.example.com`) breaks the session cookie and would need a `Domain` on the cookie first.
- **The catalogue is data, not a migration.** `alembic downgrade base` **destroys** it, and an
  empty catalogue once produced a **false "strong match"** — so the release step must seed it.
- **T-046 · "New JD"** — the flow, as designed with the user:
  1. the wizard ends at **Analyse** and the analysis/report view appears;
  2. at the **top of that view** there is a button — *"New JD"*;
  3. clicking it opens a **JD textarea** (the same field the wizard uses);
  4. the user pastes a JD and the app **analyses the same resume against it** — the resume is
     **not** re-uploaded;
  5. the earlier analyses **stay in the session** and can be re-opened from a list.

  It needs the report page (T-040) and the session's job list (Q2/T-023). It does **not** need a
  new API contract for creating the job — `POST /api/v1/jobs` already takes
  `{document_id, jd_text}` — but it does need `GET /api/v1/jobs` (the session's analyses) and the
  report page to host the button.
