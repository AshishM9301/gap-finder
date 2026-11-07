# Q4 · Report & polish

- **status:** planned
- **goal:** the report page, the download, the `/ops` page, the golden-eval CI gate, and a
  production compose overlay.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-040 | The report API + the SSE progress UI + the report page (tabs, evidence popovers) | ready | T-023, T-035 |
| T-041 | Download the report (md + json) + "End session" from the report page | ready | T-040, T-012 |
| T-042 | The `/ops` page: spend, latency, failures, per-job drilldown | ready | T-020 |
| T-043 | The golden dataset + the pytest gate + CI | ready | T-035 |
| T-044 | Live course / certification search (needs a search API key) | ready | T-034 |
| T-045 | Production compose overlay, migrations as a release step, backup runbook | ready | T-002 |

## Acceptance

- The report page shows the score, the band, the matched/missing/excess split and the four tabs;
  every gap opens the JD quote and the document quote it came from.
- The report downloads as Markdown and as JSON, and the file matches what the page showed.
- `/ops` answers "what did we spend today, per model" without a third-party tool.
- The golden dataset (≥ 20 labelled resume/JD pairs) runs in CI **with no API key** and fails the
  build when match recall or citation correctness drops below the recorded baseline.
- A fresh server: clone → set the env → `docker compose -f docker-compose.prod.yml up -d` → the app
  works and the database is migrated.

## Notes

- T-044 is optional. The catalogue-only path must be good enough to ship without it.
- The CI gate must be **free and offline**. If a test needs a provider key, it does not belong in
  the gate — it belongs in a nightly job.
- `/ops` reads the AI service's `/admin/*` endpoints. It is a local tool, not a public page.
- The prod overlay keeps the same images and swaps the volume path and the env. Nothing else
  changes.
- **T-045 must serve the API under the web app's host.** The session cookie is **host-only**
  (`AD-010`), so the API and the web app already have to share a host — and the upload posts
  straight to the API origin (`AD-013`). A reverse proxy that routes `/api/*` to the api service
  satisfies both at once. A split-host deployment (web on `app.example.com`, api on
  `api.example.com`) breaks the session cookie and would need a `Domain` on the cookie first.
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
