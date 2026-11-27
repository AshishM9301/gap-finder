# TASK BOARD

The manager owns this file. Workers update **only their own row**; they never rewrite the tables,
the notes or the logs.

**Status:** `ready` · `in-progress` · `review` · `done` · `blocked`

Legend: `[ ]` ready · `[~]` in-progress · `[>]` review · `[x]` done · `[!]` blocked

---

## Q0 · Foundation — *goal: the compose stack runs; a session never re-researches*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-001 | Version lock + environment proof | [x] | s-20261106-1430 | none | [T-001](T-001-version-lock-and-environment-proof.md) |
| T-002 | Repo skeleton + Docker Compose (5 services healthy) | [x] | s-20261106-1540 | T-001 | [T-002](T-002-repo-skeleton-and-compose.md) |
| T-003 | API skeleton: FastAPI, health, SQLAlchemy, Alembic | [x] | s-20261106-1710 | T-002 | [T-003](T-003-api-skeleton.md) |
| T-004 | AI skeleton: FastAPI, health, provider registry stub | [x] | s-20261106-1825 | T-002 | [T-004](T-004-ai-skeleton.md) |
| T-005 | Web scaffold (T3-style) + typed API client | [x] | s-20261106-1950 | T-002 | [T-005](T-005-web-scaffold.md) |
| T-006 | Docs set + AGENTS.md contract | [x] | manager | none | written during planning — **verified 2026-11-06** |

## Q1 · Upload & session — *goal: upload a doc, and everything dies when the user leaves*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-010 | Session lifecycle: create, extend, close, cookie | [x] | s-20261107-0830 | T-003 | [T-010](T-010-session-lifecycle.md) |
| T-011 | Document upload → local disk (magic bytes, size cap, sha256) | [x] | s-20261107-0930 | T-003, T-010 | [T-011](T-011-document-upload.md) |
| T-012 | Delete-on-leave: beacon, purge, janitor, audit row | [x] | s-20261107-1040 | T-010, T-011 | [T-012](T-012-delete-on-leave.md) |
| T-013 | Web upload UI + JD paste/upload + privacy banner | [x] | s-20261107-1215 | T-005, T-011 | [T-013](T-013-web-upload-ui.md) |
| T-014 | OpenAPI → TypeScript types + the typed client | [x] | s-20261107-1415 | T-003, T-015, T-016 | [T-014](T-014-openapi-to-typescript.md) |
| T-015 | API: the session lifetime model (idle timeout + hard ceiling) | [x] | s-20261107-1415 | T-010, T-012 | [T-015](T-015-api-session-lifetime.md) |
| T-016 | API: the status endpoint (states only, never addresses) | [x] | s-20261107-1415 | T-004 | [T-016](T-016-api-status-endpoint.md) |
| T-017 | Web: the wizard (upload → Next → JD → Next → Analyse) + the heartbeat | [x] | s-20261108-0900 | T-013, T-014, T-015 | [T-017](T-017-web-wizard-and-heartbeat.md) |
| T-018 | Web: the status page (its own route, public) | [x] | s-20261108-1100 | T-014, T-016 | [T-018](T-018-web-status-page.md) |

## Q2 · AI pipeline — *goal: a document is analysed end to end; every model call is visible*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-020 | Provider layer: MiniMax + DeepSeek, usage logging, budgets | [x] | s-20261108-1300 | T-004, T-001 | [T-020](T-020-provider-layer-and-usage-logging.md) |
| T-021 | Parsers: PDF (PyMuPDF), DOCX, TXT + OCR fallback + quality flags | [x] | s-20261109-0900 | T-004 | [T-021](T-021-parsers-pdf-docx-txt-ocr.md) |
| T-022 | Chunking + embeddings + the pgvector store (off until a provider exists) | [x] | s-20261109-1100 | T-003, T-021 | [T-022](T-022-chunking-and-pgvector-store.md) |
| T-023 | Queue + worker + job_events + Redis pub/sub + SSE | [x] | s-20261110-0900 | T-003, T-004 | [T-023](T-023-queue-worker-and-events.md) |
| T-024 | Chain: extract the candidate profile (structured output) | [x] | s-20261110-1200 | T-020, T-021 | [T-024](T-024-extract-the-candidate-profile.md) |
| T-025 | Chain: extract the JD requirements (structured output) | [x] | s-20261110-1500 | T-020, T-021 | [T-025](T-025-extract-the-jd-requirements.md) |
| T-026 | The runtime manager/worker protocol: briefs, reports, verifications, decisions | [x] | s-20261110-1900 | T-023, T-024, T-025, T-027 | [T-026](T-026-runtime-manager-worker-protocol.md) |
| T-027 | Provider spike: MiniMax tool-calling + the `reasoning_content` round-trip | [x] | s-20261110-1900 | T-020 | [T-027](T-027-minimax-tool-calling-spike.md) |
| T-028 | AI: the session endpoints the API calls (purge, running, the session's jobs) | [x] | s-20261111-0900 | T-023 | [T-028](T-028-ai-session-endpoints.md) |
| T-029 | API: the jobs endpoints (create, status, result, events, cancel, download) | [x] | s-20261111-1200 | T-003, T-023 | [T-029](T-029-api-jobs-endpoints.md) |
| T-029b | AI: wire the chains into the worker (the real handler) | [x] | s-20261112-1135 | T-023, T-024, T-025 | [T-029b](T-029b-wire-the-chains-into-the-worker.md) |
| T-029c | AI: one repair pass for the extraction chains (the retry the protocol promises) | [x] | s-20261112-1135 | T-024, T-025, T-029b | [T-029c](T-029c-one-repair-pass-for-the-extraction-chains.md) |

## Q3 · Matching & score — *goal: the score is computed in code; gaps become courses and certs*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-030 | The skill catalogue: ~300 alias-rich skills, seeded and versioned | [x] | s-20261112-1135 | T-004 | [T-030](T-030-skill-catalogue-seed.md) |
| T-030b | The course and certification coverage (the catalogue's long tail) | [x] | s-20261113-1020 | T-030 | [T-030b](T-030b-course-and-certification-coverage.md) |
| T-030c | The catalogue's missing common skills (Node.js and the rest) | [x] | s-20261113-1350 | T-030, T-030b | [T-030c](T-030c-the-catalogue-s-missing-common-skills.md) |
| T-031 | Canonicalisation + the matcher (exact → alias → normalised, no model) | [x] | s-20261113-0956 | T-022, T-030 | [T-031](T-031-canonicalisation-and-the-matcher.md) |
| T-032 | The score: the formula, the factors, the bands (code, never the model) | [x] | s-20261114-0952 | T-031 | [T-032](T-032-the-score-formula-and-bands.md) |
| T-033 | The gaps + the required-vs-preferred certs + the `analyses` row + the wiring | [x] | s-20261114-1129 | T-031, T-032 | [T-033](T-033-gaps-and-certifications.md) |
| T-034 | The learning plan: courses, order, prerequisites, hours, cost | [x] | s-20261114-1314 | T-030, T-033 | [T-034](T-034-the-learning-plan.md) |
| T-035 | The self-check gate: six checks + one repair pass + `low_confidence` | [x] | s-20261115-1234 | T-026, T-033, T-034 | [T-035](T-035-the-self-check-gate.md) |

## Q4 · Report & polish — *goal: the report, the download, /ops, the CI gate, the server*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-040 | Report API + SSE progress UI + the report page | [x] | s-20261115-1547 | T-023, T-035 | [T-040](T-040-the-report-page.md) |
| T-041 | Download the report (md + json) + end session | [x] | s-20261115-1628 | T-040, T-012 | [T-041](T-041-download-and-end-session.md) |
| T-042 | The `/ops` usage page | [x] | s-20261116-0902 | T-020 | [T-042](T-042-the-ops-page.md) |
| T-043 | The golden dataset + the pytest gate + CI | [x] | s-20261116-0917 | T-035 | [T-043](T-043-the-golden-dataset-and-ci.md) |
| T-043b | The two defects the golden dataset found | [x] | s-20261116-1001 | T-043 | [T-043b](T-043b-the-two-defects-the-golden-dataset-found.md) |
| T-044 | Live course / cert search (needs a search key) | [ ] | - | T-034 | [T-044](T-044-live-course-search.md) |
| T-045 | Prod compose overlay + migration release step + backup runbook | [x] | s-20261116-1001 | T-002 | [T-045](T-045-production-compose-and-runbook.md) |
| T-045b | Three sharp edges the deployment still has | [x] | - | T-045 | [T-045b](T-045b-three-sharp-edges-the-deployment-still-has.md) |
| T-046 | "New JD": analyse the same resume against another job description | [x] | - | T-040 | [T-046](T-046-new-jd.md) |

## Q5 — Truth & clarity - *goal: the product tells the user the truth about what it knows*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-047 | The chain must survive a real resume (the quote locator, the two prompts, the exclusion policy) | [x] | - | T-024, T-025 | [T-047](T-047-the-chain-must-survive-a-real-resume.md) |
| T-050 | The years claim must not kill the analysis (T-047's remainder) | [x] | - | T-047 | [T-050](T-050-the-years-claim-must-not-kill-the-analysis.md) |
| T-048 | Nothing vanishes: the report says what the catalogue could not name | [x] | - | T-047, T-033 | [T-048](T-048-nothing-vanishes.md) |
| T-049 | The loader tells the truth (the pulse, the current step, the shape of what is coming) | [x] | - | T-040 | [T-049](T-049-the-loader-tells-the-truth.md) |
| T-051 | The stale worker image (the unblock + the drift check + the failure line) | [x] | - | T-047, T-050 | [T-051](T-051-the-stale-worker-image.md) |
| T-052 | A job whose queue message is lost can hang forever | [x] | - | T-051 | [T-052](T-052-the-job-that-hangs-forever.md) |

## Q6 — Exact & fast - *goal: the report is provably correct and arrives in under a minute*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-060 | The baseline and the coverage gate (measure; the go/no-go) | [x] | - | none | [T-060](T-060-the-baseline-and-the-coverage-gate.md) |
| T-061 | Boilerplate removal in the parser | [x] | - | none | [T-061](T-061-boilerplate-removal-in-the-parser.md) |
| T-062 | Section detection and labels | [x] | - | T-061 | [T-062](T-062-section-detection-and-labels.md) |
| T-063 | The span budget: no more silent truncation | [x] | - | none | [T-063](T-063-the-span-budget-no-more-silent-truncation.md) |
| T-064 | The deterministic scan: skills, certs, years, levels, with exact spans | [x] | - | T-062, T-063 | [T-064](T-064-the-deterministic-scan.md) |
| T-065 | The JD-driven vocabulary: a false gap cannot happen | [x] | - | T-064 | [T-065](T-065-the-jd-driven-vocabulary.md) |
| T-066 | The ambiguity triage and the judgement call | [x] | - | T-064 | [T-066](T-066-the-ambiguity-triage-and-the-judgement-call.md) |
| T-067 | The flag reconciliation: two signals, one verdict | [x] | - | T-068 | [T-067](T-067-the-flag-reconciliation.md) |
| T-068 | One structured JD call: the complete requirement list | [x] | - | T-064 | [T-068](T-068-one-structured-jd-call.md) |
| T-069 | The re-recorded golden dataset and the baseline | [x] | - | T-075, T-076, T-077, T-078, T-079 | [T-069](T-069-the-re-recorded-golden-dataset.md) |
| T-070 | The honest ops page and the loader | [x] | - | T-064 | [T-070](T-070-the-honest-ops-page-and-the-loader.md) |
| T-071 | The fast path: the narrative, `manager_fast`, the critique | [x] | - | T-068 | [T-071](T-071-the-fast-path.md) |
| T-072 | The page must say what was not read | [x] | - | T-063 | [T-072](T-072-the-page-must-say-what-was-not-read.md) |
| T-073 | The report says how strongly a match is supported | [x] | - | T-066 | [T-073](T-073-the-report-says-how-strongly-a-match-is-supported.md) |
| T-074 | A requirement listed twice must not be counted twice | [x] | - | T-065 | [T-074](T-074-a-requirement-listed-twice-must-not-be-counted-twice.md) |
| T-075 | A certification's evidence must carry its date | [x] | - | T-064 | [T-075](T-075-a-certification-evidence-must-carry-its-date.md) |
| T-076 | A certification's issuer must not become a skill | [x] | - | T-064 | [T-076](T-076-a-certifications-issuer-must-not-become-a-skill.md) |
| T-077 | A certification we cannot name must be named, never counted as held | [x] | - | T-064, T-065 | [T-077](T-077-a-certification-we-cannot-name-must-be-named.md) |
| T-078 | The scan's glue must produce a name the catalogue can resolve | [x] | - | T-064 | [T-078](T-078-the-scans-glue-must-produce-a-resolvable-name.md) |
| T-079 | An input we do not have may not raise the score | [x] | - | T-064 | [T-079](T-079-an-input-we-do-not-have-may-not-raise-the-score.md) |
| T-080 | The report must not claim a seniority it did not read | [x] | - | T-079 | [T-080](T-080-the-report-must-not-claim-a-seniority-it-did-not-read.md) |

**The order that matters:**

```
T-060 (measure + the coverage gate) ──► THE GATE: no pipeline change until it reports
T-061 (boilerplate) ──► T-062 (sections) ──┐
T-063 (the span budget) ───────────────────┴─► T-064 (the scan) ─┬─► T-065 (the JD-driven vocabulary) ─┐
                                                                   ├─► T-066 (the ambiguity call) ──────┤
                                                                   └─► T-068 (one JD call) ─► T-067 ────┼─► T-069 (the gate) ─► the switchover
                                                                                                  │
                                                                                T-070 (ops + loader) ┤
                                                                                T-071 (the fast path)┘
```

---

## Q7 - The local path - *goal: the product answers with no paid provider*

**branch: `feature/q7-local-model`** (cut from the Q6 HEAD; `feature/q6-exact-and-fast` is untouched
and can be switched back to at any time). **Quest file:** [Q7-local-model.md](../quests/Q7-local-model.md).

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-081 | The switchover: the live path uses the deterministic scan | [x] | - | none | [T-081](T-081-the-switchover-the-live-path-uses-the-scan.md) |
| T-082 | The provider layer speaks to a local OpenAI-compatible endpoint | [x] | - | T-081 | [T-082](T-082-the-provider-layer-speaks-to-a-local-endpoint.md) |
| T-083 | The late polish must not hold the worker | [x] | - | T-071, T-082 | [T-083](T-083-the-late-polish-must-not-hold-the-worker.md) |
| T-084 | Years check conservative, report ships | [x] | - | T-083 | [T-084](T-084-the-years-check-is-conservative-and-report-ships.md) |

**The order that matters:** `T-081` first (no extraction call at all), then `T-082` (point it at a
local model), then `T-083` (a slow local model must not stall the queue). Q6's *"under a minute"* /
*"no extraction call"* acceptance line lands here, in Q7.

---

## Notes

- **Q0, Q1, Q2 and Q3 are done**, and so is **Q4** (T-040 … T-046, every task verified by the
  manager). **The quest is closed** — 2026-11-16, with T-046 ("New JD") accepted. **T-044** (the live
  search) stays **optional** and is parked in the backlog until there is a search key.
- **Q6 is open** — *Exact & fast*. It came out of the **planning pass of 2026-11-18**, not out of a
  failure: an analysis takes **~5 minutes** and the time is **decode**, not work. Three findings:
  (1) the document is ~3 000 tokens — about **1 % of a call** — so chunking or embedding it moves
  nothing; **the number of reasoning calls is the clock**; (2) the chain asks the model to quote the
  document "character for character", and the four-pass locator, the exclusion policy, the repair
  pass and the `warnings` channel **all exist to catch the model's copying mistakes** — a model that
  *names* the claim and code that *finds* the span cannot make the mistake; (3) two **silent false
  gaps** live today: the input is truncated at `profile_max_chars = 12000` (the tail of a long CV is
  never extracted) and the catalogue's alias coverage is ~90 % (today the model's semantic
  understanding absorbs the missing 10 % — take the model away and they become false gaps).
  **T-060 is the gate**: it measures the real per-step latency and the catalogue's real coverage, and
  **no pipeline change starts until it reports both.** The rule the quest obeys: **discovery needs
  completeness; retrieval optimises for relevance — never let a retriever decide what a gap is.**
  The score, its six factors and its three bands **do not change** (`AD-006`).
- **Q5 is open** — *Truth & clarity*. It came out of a **real** failure: on 2026-11-16 a user's PDF
  resume died four times in a row, and the cause was ours, not the model's. Three defects:
  (1) the **quote locator** matched exactly, so a correct quote from a **wrapped** PDF line (and an
  em dash) was rejected as "not in the document"; (2) the **profile prompt** told the model to
  *"normalise skill names"*, which contradicts the validator that wants the claim inside its quote
  (the JD prompt says the opposite: *"keep skill names as written"*); (3) **one unsupported item out
  of ~15 killed the whole analysis** after two calls and ~14 500 tokens. Two unrelated models
  produced the **same** rejected claim on the same document ⇒ the prompt is the driver.
  The worker's fix (T-047) closed (2) and (3) and half of (1); the manager's rework found **two
  more**: the folded comparison is **one axis short** (the PDF's text layer drops the separator at a
  line break — *"VishakhapatnamMay"* — so the quote is the document's own words but no longer a
  substring), and the **years claim** is the last path that can still kill a run.
  **T-047** fixes the chain, **T-048** makes the report show what the catalogue could not name
  (today those skills **vanish silently** — the matcher computes them, the payload drops them), and
  **T-049** fixes the loader (the user: *"the loader bad jumps should have pulse some thing like
  that"*).
- **T-047 is done** (every `## Done when` box passes — the locator's tolerance with the offsets on
  the original text, the per-item exclusion with the quote never echoed, both prompts saying what
  the validator enforces, the two golden edges, the baseline byte-identical) and **T-050 is done
  too** — **no single item can end an analysis** now. The **years claim** is resolved **in code**
  when the model's quote does not locate: the chain cites the **document's own line that states the
  number** (the code computes, the model explains) — the user's CV says *"with 5+ years of
  experience"* and that line is what gets cited. The locator gained a **squeezed** pass (whitespace
  and dashes removed for comparison, mapped back to the original offsets), so the PDF's bare line
  breaks (*"KIITJul 2017"*), its letter-spaced headings (*"A B O U T  M E"*) and its hyphenated words
  all resolve — and the pass refuses a hit that starts or ends inside a longer word (*"ABOUT ME"*
  is not inside *"ABOUT MEANING"*). The **JD chain** has the same per-item exclusion (a dropped
  requirement is a question, never a gap; the scorer was not touched). The **repair prompt** names
  the failed claim (a kind, never the document's text) and asks for quotes copied *character for
  character, including any `+`*. The manager's live check: **five consecutive extractions of a
  resume-shaped document, five completed, zero failed**, the years cited from the document's own
  line every time and the **roles surviving** every run. The last piece of the user's failure is
  **T-048** (the excluded claims and the `unmapped` bucket must reach the page — today they stop
  at an artefact; the manager's own brief was wrong about that, and T-048's brief now carries it).
- **The chain was right; the container was wrong** (2026-11-17, **T-051**). The same PDF that T-050
  fixed failed again a day later with the same sentence — because the **queue worker was running an
  image built before the T-047/T-050 fixes** (the `p1` prompt, no `resolve_years`), while the `ai`
  container had them. `docker compose up -d` does **not** replace a container whose image content
  changed: a `build:` service has no `image:` key, so compose keys the container on the image
  **name**. The verification had run `pytest` in the **ai** container; the runtime path is the
  **worker** container, and that image was never rebuilt. Now: the worker carries the fixes (the
  user's PDF analyses end to end), `scripts/dev.ps1` recreates the application services, and
  **`scripts/check-drift.ps1` fails the start-up when a container is not the repository's code** — it
  also catches the `ai` and the `worker` carrying different code. A failed job now logs its error
  **class** and the step it died in, because the session's purge deletes everything else.
- **"New JD" works** (T-046): the report page's **top** action bar carries the button; it opens
  **the wizard's own JD field** (the same component, the same 20 000 cap); submitting it analyses
  **the same resume** — the manager proved it in the browser from the **network log**: both job
  POSTs carry the **same `document_id`** and the session saw **exactly one** upload
  (`document_count` stayed 1). The **analyses list** sits under the report with each run's score
  and band, newest first, the current one marked, a running one showing its progress and a failed
  one showing the **fixed sentence** (the manager got a failed run live). Clicking a row re-opens
  that report. The report view **keeps the session alive** (a keep-alive heartbeat with no user
  activity at all). Ending the session takes the rows **and** the files with it.
- **T-045b is done** — all **four** of its sharp edges are fixed and verified: the **dev** overlay's
  postgres probe is **TCP** (like the prod one); the **web image takes `NEXT_PUBLIC_API_URL` as a
  build arg** (the manager proved the built bundle carries the remote origin *ahead of* the
  fallback); the **pre-flight refuses an env file with a key but no model**; and
  **`scripts/dev.ps1` migrates and seeds** (the manager's own finding — a fresh machine now gets
  **migrate → seed → start**, 15 tables, 350 catalogue rows and a session that answers 201, proved
  from wiped volumes and proved **idempotent** by a byte-identical catalogue fingerprint).
- **A fresh dev machine is one command**: `copy .env.example .env`, fill the two keys,
  `./scripts/dev.ps1`.
- **The deployment works**: the manager ran the whole release **twice** from **fresh volumes** on a
  second compose project — pre-flight → build → TCP wait → **both** migrations (api 0002, ai 0006) →
  **the catalogue seeded twice (350 rows, stable)** → six services healthy → **22 passed, 0 failed**
  live (the cookie comes back on the web origin, the upload lands under the host data dir, the report
  comes back with a score and a band) → **15 passed, 0 failed** on the backup/restore proof (the
  restore refuses to overwrite a scratch database without `-Force`). Two failure paths were observed
  by accident and both worked: **"the api migration failed. Nothing was started."**
- **The two defects the golden dataset found are fixed**: the gate's **coverage** check counts
  **rows**, so a JD that repeats a requirement no longer carries a false `low_confidence` badge; and
  **"OWASP Top 10"** now resolves. The fix's cost is exactly **two** catalogue rows changing key —
  and every canonical *and* every alias still resolves to its own skill. The **baseline did not
  move**; the dataset's label did.
- **The gate is green and free**: the six metrics are **1.000**, the ai suite runs **299 passed,
  9 skipped** with **no key** (**305 passed, 3 skipped** with one — the three skips are the two
  "the docs are not in the image" ones and the intermittent *"the provider returned no reasoning"*),
  and CI references **no secret** (a step fails the build if one ever appears). The dataset is
  **22 pairs** with the hard edges.
- **`/ops` works**: the aggregate matches the ledger **exactly** (the manager recomputed it by
  hand), the page shows the tokens and the failures **first** and the spend as **"unknown (no price
  table)"**, the drill-down opens a job, and the page scores **1.00 with zero Lighthouse
  violations**. It is **unlinked and noindex**, not authenticated — v1 has no auth anywhere.
- **The report page works and is accessible**: the wizard's **Analyse** button is live, the progress
  streams, the four tabs render, the SSE is **resumable**, and both pages score **1.00 with zero
  Lighthouse violations**. The **download** works too (Markdown and JSON, the file matching the
  page) and **"End session"** on the report page really deletes everything.
- **One product note for the report page (Q4/T-040):** the **freshness** check fails when a
  certification the report claims is held carries **no date**, so most reports that mention a
  certification carry the badge. The contract stands (`ARCHITECTURE.md` §7 now records the
  trade-off), the badge is specific (`failed_checks` names `freshness`), and the payload carries the
  CV's span — so **the report page must show the certification's date status**, or the badge is
  noise.
- **A report computed from nothing can no longer ship** (T-033): an empty catalogue fails the job,
  and a JD the catalogue cannot resolve fails the job — both with a fixed sentence and **no**
  report row. The manager verified all three states live.
- **The catalogue must be re-seeded after a migration round trip** — the seed is a separate script
  from the migration, so `downgrade base` leaves it empty. The seed belongs to the deploy routine
  (T-045).
- **The score is settled**: `PLAN.md` §5 in code, the weights in one versioned config
  (`score-v1`), and the manager recomputed ten cases out of the **document's own formula** — the
  scorer agrees on every one.
- New task files are created by the manager from [`_TEMPLATE.md`](_TEMPLATE.md).
- Raw ideas go to [`../BACKLOG.md`](../BACKLOG.md), not here.
- A task is **done** only after the manager re-runs its `## Done when` checks and appends a
  `## Manager review` verdict. Workers never mark their own task done.
- A **blocked** task is a first-class outcome, not a failure: the worker writes a `## Blocker`, the
  manager reproduces it and creates a fix task. See `AGENTS.md` §12.
- **Privacy reminder for every task that touches user data:** never put file contents, extracted
  profiles or JD text into a report, a log line or a commit. Describe the shape, not the content.

## Manager log

The manager's own passes over the repo. **Not** the escalation loop — that one is the error log
below.

### 2026-11-06 · manager s-20261106-1420 — T-006 verification (doc set + contract)

Read every markdown in the repo against the repo itself. The set is coherent and complete: the
contract in `AGENTS.md`, the five quests, the ten briefs, the research cache and the decision log
all agree with each other and with `docker-compose.yml` / `.env.example` /
`infra/postgres/init.sql`. Six defects were found and fixed in place (no task was re-scoped):

| # | Defect | Fix |
|---|---|---|
| 1 | `.env.example` set `AI_MANAGER_FAST_MODEL=MiniMax-M` — not a model name (`docs/research/01-minimax-api.md`: the cheap path is `MiniMax-M3`) | corrected |
| 2 | `AGENTS.md` §8, `docs/SETUP.md` §6 and `docs/research/00-versions.md` used `npm run` while the whole stack is pnpm | all now `pnpm` |
| 3 | `docs/quests/Q1` accepted a "20 MB file" while `docs/API.md` §1 caps uploads at 10 MB | Q1 now says "over the 10 MB cap" |
| 4 | `docs/DATA_MODEL.md` §1 said the session row stores only the token's sha256 **and** that `id` *is* the cookie value — and there was no column for the hash | `sessions.id` + `sessions.token_hash` split — `AD-010`; `T-003`/`T-010`/`T-012` updated |
| 5 | `docs/PLAN.md` §5 scored an undefined `experience_fit` and defined a `seniority_delta` that was never used | both deltas now feed `experience_fit` — `AD-011`; `docs/API.md` §4 reports the deltas |
| 6 | `AGENTS.md` §11 claimed `apps/` exists (it is empty) and said nothing about `scripts/` | corrected |

**Next task: T-001** (version lock + environment proof). It is `ready`, it depends on nothing, and
its brief is complete.

### 2026-11-06 · manager s-20261106-1528 — T-001 verification (version lock + environment proof)

T-001 came back at `review` (worker `s-20261106-1430`). The manager re-ran all seven
`## Done when` checks instead of reading the report, and re-derived the worker's three dependency
conflicts from the registry metadata.

**Verdict: accepted.** The four pins that deviate from `docs/research/00-versions.md` are forced by
the upstream metadata, not chosen for convenience:

| Pin | Researched | Pinned | Why (verified against the registry) |
|---|---|---|---|
| `redis` (client) | `8.1.0` | `5.3.1` | `arq 0.28.0` declares `redis[hiredis]<6,>=4.2.0` — 8.1.0 is unresolvable. The *server* stays `redis:7-alpine` |
| `pymupdf` | `2.1` | `1.28.2` | `2.1` is a bundle (`onnxruntime`, `pymupdf-layout`, `pymupdf4llm`, numpy…). `1.28.2` has an empty `requires_dist` |
| `typescript` | `7.0.2` | `5.9.3` | `openapi-typescript 7.13.0` peers `typescript: ^5.x`; `typescript-eslint 8.72.1` peers `>=4.8.4 <6.1.0` |
| `eslint` | `10.14.0` | `9.39.5` | `eslint-plugin-react` / `-import` / `-jsx-a11y` (pulled by `eslint-config-next 16.4.5`) all cap their eslint peer at `^9` |

**The researched pins were wrong; the worker was right.** `docs/research/00-versions.md` now carries
the corrected set. The manager also checked the Docker side: every pin's `requires_python` admits
3.13, and `asyncpg` / `orjson` ship cp313 manylinux wheels while `pymupdf` ships cp310-abi3 — so
`python:3.13-slim` needs no compiler in T-002.

Manager fixes applied while reviewing: the `pnpm-lock.yaml` added to T-001's file list (T-002 needs
it for `--frozen-lockfile`); one wrong peer-range parenthetical in the research file corrected;
`import pymupdf` (not `fitz`) carried into T-021's brief; the eslint-10 upgrade filed in
`docs/BACKLOG.md`. The worker's files were uncommitted — git is the ledger, so the manager
committed them.

**Next task: T-002** (repo skeleton + Docker Compose).

### 2026-11-06 · manager s-20261106-1552 — T-002 verification (repo skeleton + Docker Compose)

T-002 came back at `review` (worker `s-20261106-1540`). The manager re-ran all eight
`## Done when` checks against the running stack, including the destructive one.

**Verdict: accepted.** Highlights of the re-run:

- `docker compose ps` → 5 services: `postgres`, `redis`, `api`, `ai` **healthy**, `web` running.
  (`web` has no healthcheck in the compose contract, so `running` is the correct state.)
- `{"status":"ok"}` from both `/api/v1/health` and `/health`; `http://localhost:3000` → 200 and the
  body really renders `gap-finder`.
- pgvector → `extversion 0.8.7`.
- **`docker compose down -v && docker compose up -d`** → the stack returns healthy on **fresh
  volumes** and `infra/postgres/init.sql` recreates the extension (`vector | 0.8.7`). This is the
  check that catches a broken volume mount; it passes.
- `git status --porcelain` → no `data/`, `.env`, `__pycache__` or `node_modules`.
- `scripts/dev.ps1` → builds, waits for health, prints the three URLs, exit 0.

**No secret is in any image** — `ls -a /app` in the api and ai containers shows only `app`,
`data`, `requirements.txt`.

**Three manager-applied hardening fixes:** `.env` / `.env.*` added to the api and ai
`.dockerignore` (defence in depth — nothing leaked today, but a `.env` inside `apps/api/` would
have gone into the build context); `next-env.d.ts` gitignored per create-next-app convention, with
`typecheck` changed to `next typegen && tsc --noEmit` so a fresh clone typechecks without a prior
build (verified: `next typegen` exists in Next 16.4.5, `pnpm typecheck` exits 0, the web image
rebuilds and serves 200); `*.tsbuildinfo` gitignored.

**Process gap, second task in a row:** the worker's files were left uncommitted. `AGENTS.md` §2
rule 10 now says explicitly that a worker commits its own task's files before setting `review` —
git is the ledger (`AD-001`).

**Next tasks: T-003** (api skeleton), **T-004** (ai skeleton) and **T-005** (web scaffold) — all
three released, and they can run in parallel.

### 2026-11-06 · manager s-20261106-1610 — T-003 verification (api skeleton)

T-003 came back at `review` (worker `s-20261106-1710`). The manager rebuilt the api image from the
committed code and re-ran all eight `## Done when` checks.

**Verdict: accepted.** `pytest -q` → 7 passed · `ruff check` / `ruff format --check` clean ·
`alembic current` → `0001 (head)` · **downgrade → upgrade round trip** (after the downgrade only
`alembic_version` remains; after the upgrade the three tables are back) · `/api/v1/health` →
`{"status":"ok","db":"ok","redis":"ok"}` · **postgres stopped → `503`** with the error envelope and
**no traceback in the body**, restart → 200 · `/api/v1/nope` → `404` envelope (the manager also
checked `405` → `method_not_allowed`) · `pytest tests/test_schema.py` → 3 passed.

**The schema matches `docs/DATA_MODEL.md` §1 exactly, including `sessions.token_hash`** (the
`AD-010` split). The test asserts the exact column set per table, that `ix_sessions_token_hash`
exists **and is unique**, and that `documents.session_id` cascades on delete.

**The `greenlet` finding is real — the manager re-derived it from PyPI.** `sqlalchemy==2.1.8`
declares `greenlet>=1` only under the `asyncio` **extra**, so the T-001 dry-run resolved happily
without it and the container crash-looped until the pin was added by hand. The manager folded the
pin and the gotcha — *a dry-run cannot prove an extra is present* — into
`docs/research/00-versions.md`. `scripts/check-env.ps1` still exits 0 with the new pin.

**The privacy rule holds.** The manager sent a request with a distinctive user agent and grepped
the container logs: no user agent, no client IP, no `client_host`/`remote_addr` — one JSON line
per request with method, path, status, duration and a request id. The formatter is an allow-list
and logs an exception's **type** only, never its message.

**Next tasks: T-004** (ai skeleton) and **T-005** (web scaffold) — both released.

### 2026-11-06 · manager s-20261106-1635 — T-004 verification (ai skeleton)

T-004 came back at `review` (worker `s-20261106-1825`). The manager rebuilt the ai image from the
committed code and re-ran all eight `## Done when` checks.

**Verdict: accepted.** `pytest -q` → 12 passed · `ruff check` / `ruff format --check` clean ·
`/health` → `{"status":"ok"}` · `/ready` → 200, and **503** with the failing dependency named
(redis stopped → `redis:"error"`, postgres stopped → `db:"error"`), both restored → 200 ·
registry names → **`MiniMax-M3.1-Flash deepseek-v4-pro deepseek-flash`** · manager `base_url` →
**`https://api.minimax.io/v1`**, and `judge` correctly falls back to `deepseek-flash` ·
`llm_calls` has exactly the 14 documented columns and 3 indexes, migration round-trips ·
**no network** in the suite (re-run with dead proxies → 12 passed).

**The two-Alembic-projects problem was real and the worker solved it.** Both trees point at the same
database, so the default `alembic_version` table would have collided — the ai tree would have read
the api's `0001`, skipped its own migration, and `llm_calls` would never have existed. The ai
project sets `version_table = "alembic_version_ai"` in both the online and offline path; the
manager confirmed `alembic_version = 0001` and `alembic_version_ai = 0001` side by side, with the
api tree untouched by the ai tree's round trip.

**Manager fix — the docs were wrong, not the code.** `DATA_MODEL.md` §3 and `AD-005` both claimed
"one Alembic project". The implementation is right; the docs were corrected and **`AD-012`** now
records the decision and its failure mode. `SETUP.md` §4 now says the two projects must be applied
separately. The T-020/T-023 workers must not use the default `alembic_version` table.

**The key never leaks.** `repr(model)` has no key, `describe()` returns only role/provider/model/
base_url, and the container logs contain no key-ish field.

**Next task: T-005** (web scaffold) — released.

### 2026-11-06 · manager s-20261106-2149 — T-005 verification (web scaffold) — **Q0 closed**

T-005 came back at `review` (worker `s-20261106-1950`). The manager re-ran all eight
`## Done when` checks. **Verdict: accepted** — and with it, **Q0 is complete**.

`pnpm install` / `lint` / `typecheck` / `build` → all exit 0 · `pnpm test` → `pass 6 / fail 0` ·
**`pnpm api:types` twice → identical SHA-256, byte-identical to the committed file** (no diff) ·
**the ESLint fetch ban works** — the manager added a temporary `fetch(` call in another file, lint
failed with exactly one error and the right message, exit 1; removed → exit 0 · `GET /` → 200 with
`gap-finder` and the `API status` panel · **the rewrite proxy works** —
`GET http://localhost:3000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`, and a 404
through the proxy keeps the error envelope.

**The proxy design is right:** the browser calls the API same-origin, so the API origin never
reaches the bundle and there is no CORS preflight; the rewrite destination comes only from
`API_INTERNAL_URL` — never from `host` or `x-forwarded-host`.

**One check the manager could not run:** no browser is attached to this session, so the manager
could not watch the status pills paint. Every step the rendering depends on was verified instead
(served shell, the same-origin call, the generated `HealthResponse` literal types, the component
that renders `status`/`db`/`redis`, and the error path showing the API's own `code: message`).

**Environment note, not a defect:** the Docker engine was stopped when the manager began, which
made `pnpm api:types` fail with `ECONNREFUSED` — it looked like a broken script but was not. The
manager started Docker Desktop and the check passed unchanged. Now recorded in `docs/SETUP.md` §9
and the Q0 notes.

**Q0 is done. Q1 is open** — **T-010** → **T-011** → **T-012**, with **T-013** and **T-014**
alongside.

### 2026-11-07 · manager s-20261107-1342 — T-010 verification (session lifecycle)

T-010 came back at `review` (worker `s-20261107-0830`). The manager re-ran all eight
`## Done when` checks against the running container and the database. **Verdict: accepted.**

`pytest tests/test_sessions.py` → 9 passed (full suite 16) · ruff clean · `POST /session` → **201**
with `set-cookie: gapfinder_session=…; HttpOnly; Max-Age=600; Path=/; SameSite=Lax` and **no
`Domain`**, `Secure` only in production · `GET` with the cookie → the six state fields ·
`extend` → `delete_after` = **now + 600 s** (the `last_seen_at + TTL` rule from `DATA_MODEL.md`) ·
`DELETE` twice → both `{"deleted":true,"documents_deleted":0}`, row gone after the first ·
cookie-less `GET` → `404 invalid_session` envelope · `/docs` → 200.

**The token is hashed.** The manager pulled the row out of Postgres: `token_hash` is 64 hex chars
and equals `sha256(cookie)` exactly; a query for the plaintext in the table returns **0 rows**.

**The manager's own extra checks:** a GET never creates a row (table count `1 → 1` across three
cookie-less calls) · **the token never appears in the logs** (grepped) · no `cookie`/`client_host`/
`remote_addr`/`user_agent` in any log line · the token is 256 bits (`token_urlsafe(32)`, 43 chars) ·
`DELETE` on an expired session returns the idempotent shape, never a 404.

**Carry-forward for T-011:** `current_session` **404s** without a cookie and never creates one —
the upload endpoint needs its own "get or create" dependency. **For T-012:** an expired session is
*invisible* but its row still exists; the janitor is what deletes it.

**Next task: T-011** (document upload → local disk).

### 2026-11-07 · manager s-20261107-1359 — T-011 verification (document upload)

T-011 came back at `review` (worker `s-20261107-0930`). The manager re-ran every `## Done when`
line with a scripted client against the running container and the filesystem: **34 checks,
0 failures**. **Verdict: accepted.**

(The manager threw away two earlier attempts at this harness: a PowerShell script mis-built the
URL and silently ran the upload cases *without a cookie*, which made the dedupe case look broken.
It was not — the app was right and the harness was wrong.)

`pytest tests/test_documents.py` → 12 passed (full suite 28) · ruff clean · PDF upload with **no
cookie** → 201 **and a session cookie set** (the implicit creator) · the response carries **no
filesystem path** and no `stored_path` · the file on disk is `uploads/<session_id>/<uuid>.pdf` —
**the uuid, not the client's filename** — and its **sha256 equals the response's** · **dedupe** →
200 with the same id and sha256 and **still one file on disk** · **every rejection left no file
behind**: renamed PNG → 415, **plain ZIP renamed `.docx` → 415**, `.exe` → 415, 11 MB → 413 ·
real DOCX → 201 with the OOXML mime · `GET /documents/{id}` → metadata only, no bytes · another
session's document id → **404, not 403** · `DELETE` → the file and the row both go · **no
filename, file content, cookie or token in the logs**.

**The storage layer is the right shape:** streaming cap, a `.part` file removed on any exception,
`os.replace()` for the final write, and a path-escape guard — so a crash can never leave a
half-written "PDF", and the S3 swap later is still a swap (`AD-006c`).

**Manager fix:** the `kind` form field (`resume` | `jd` | `doc`) was an undocumented addition to
the contract — now documented in `docs/API.md` §1.

### 2026-11-07 · manager s-20261107-1342 — T-012 pre-flight (the task the user asked about)

**T-012 has not been worked** — it was `ready`, owner `-`, no report. It was also blocked: it
depends on T-011, which was still at `review`. With T-011 accepted it is now **claimable**, and
the manager closed two contract gaps in its brief first:

1. **The beacon endpoint did not exist in the contract.** `navigator.sendBeacon` can only **POST**,
   but `docs/API.md` documented only `DELETE /api/v1/session`. T-012 must build "the server side
   of the beacon" and T-013 must call it — two workers would have invented two endpoints. The
   manager added **`POST /api/v1/session/end`** to `docs/API.md` §1 (no body, no CSRF, no content
   type; cross-site safe because the `SameSite=Lax` cookie is not attached to a cross-site POST),
   and pointed T-012 and T-013 at it.
2. **The purge must delete the session's whole folder** — `uploads/{session_id}/` including any
   leftover `.{uuid}.part` staging file from an interrupted upload. Deleting only the rows'
   `stored_path` values would leave the staging files behind.

Also recorded in the brief: `session_audit.session_id_hash` is sha256 of `sessions.id` (`AD-010`),
and the ai service's purge endpoint does not exist yet (T-023) — so call it defensively and the
"zero rows in the ai's tables" assertion is currently vacuous.

**Next task: T-012** (delete-on-leave: beacon, purge, janitor, audit row) — claimable now.

### 2026-11-07 · manager s-20261107-1420 — T-012 verification (delete-on-leave) — **the privacy promise**

T-012 came back at `review` (worker `s-20261107-1040`). The manager re-ran every `## Done when`
line against the running stack, the database and the filesystem. **Verdict: accepted** — with one
manager-applied defect fix.

**The privacy promise, verified end to end:** upload → `DELETE /api/v1/session` →
`{"deleted":true,"documents_deleted":1}` → the session's **folder is gone from disk**, **zero
`documents` rows**, **zero `sessions` rows**, **one audit row**. The audit row read out of Postgres
is `<sha256>|1|193|0|0|0.0000` — the hash is **exactly sha256(`sessions.id`)**, and it holds **no
filename, no text and no session id in the clear**. A second `DELETE` returns the idempotent shape
and still leaves **exactly one** audit row.

**The beacon** `POST /api/v1/session/end` deletes everything; **with no cookie it deletes nothing**
(the cross-site-safe no-op `SameSite=Lax` buys). **Cross-session isolation**: deleting session A
leaves B's file, B's row and B's session intact. **The janitor really sweeps without a request** —
the manager waited for real ticks and saw both the orphan sweep and the **crash-resume** finish a
session left in `status='deleting'`, each with its audit row and no failures.

**Defect found by the manager and fixed:** the api's logs carried **session ids in the clear** —
from **httpx's own INFO line** printing the full URL of the ai-service call
(`…/internal/sessions/12ac95b4-…/usage`), which defeats the reason the audit row stores a hash.
Fixed in both services (`logging.getLogger("httpx").setLevel(logging.WARNING)`) with a regression
test (`apps/api/tests/test_logging.py`). Re-verified: **0 uuids** in the logs.

**The manager's own harness failed the first run — and the app was right.** Four of the five
failures were the harness (audit rows counted across all sessions; httpx's cookie jar putting
both "independent" uploads in one session; a janitor counter comparison that could not tell
"swept 1" from "swept 1 again"). The fifth was the real defect. The re-run: **19 checks, 0
failures**.

**Next tasks: T-013** (web upload UI + the beacon) and **T-014** (typed client wiring).

### 2026-11-07 · manager s-20261107-1450 — T-013 verification (web upload UI)

T-013 came back at `review` (worker `s-20261107-1215`). **Verdict: accepted.**

`pnpm lint` / `typecheck` → exit 0 · `pnpm test` → **14 pass, 0 fail** · the container image rebuilds
and serves. The **privacy banner copy is the contract copy, verbatim**, in the root layout (so it
shows on every route). The **end-session modal** names what will be deleted, offers a disabled
"Download report" with the T-041 copy, and only then deletes. The **upload zone** has its three
states (`Uploading…` / `No file yet.` / the **API's own** error message — the file is never logged).
The **JD field** has both paths and a **20 000-character counter**. The **beacon** is
`pagehide` → `navigator.sendBeacon` with no body — not `fetch`, so the fetch ban is untouched.

**The architectural deviation was checked, not waved through.** The worker moved uploads off the
Next rewrite proxy onto the API origin. The manager reproduced the reason exactly: **11 MB through
the proxy → Next `500` after 30.07 s** (the API logged a `400` — it had received a *truncated*
multipart); the same upload straight to the API → **`413` in 260 ms**; 9 MB through the proxy →
`201` in 1.25 s. Next's log names the cause: *"Request body exceeded 10MB"*. **The deviation is
right** — the user must see the API's `413`, not a 30-second hang.

**Manager hardening:** `next.config.ts` now sets `experimental.proxyClientMaxBodySize: "12mb"` —
**above** the API's 10 MiB cap (Next's default is exactly the cap, so a boundary body was truncated
into a broken multipart). Re-verified: an 11 MB upload through the proxy now returns **the API's
own `413` in 246 ms**, 9 MB still `201`, and the truncation warning is gone.

**The production consequence is not new** — the cookie flow across origins was checked (a cookie
from `:8000` is sent to `:3000`; a proxied `GET /session` returned `document_count: 1`). The real
constraint is that the API and the web app must share a host, and that already existed because the
session cookie is **host-only** (`AD-010`). Recorded as **`AD-013`**, in `ARCHITECTURE.md` §1 and in
the **Q4 quest notes** so T-045's brief carries it.

**One check the manager could not run:** no browser is attached to this session, so the page render
and a real `pagehide` were not watched. Everything the UI depends on was verified server-side.

**Next task: T-014** (typed client wiring) — closes Q1.

### 2026-11-07 · manager s-20261107-1600 — planning pass: the session lifetime, the status page, the wizard, "New JD"

The user designed four things and the manager turned them into contracts, decisions and briefs.
Nothing was coded — this is the plan.

**Where each piece landed, and why:**

| Piece | Home | Why |
|---|---|---|
| The session lifetime model (idle timeout + hard ceiling, the heartbeat, the deferral) | **Q1** → **T-015** | the session's lifetime *is* Q1's subject — Q1 is "upload a doc and everything dies when the user leaves" |
| The status endpoint (`api`/`db`/`redis`/`ai`, states only) | **Q1** → **T-016** | it is a local diagnostic for the stack we are building now, not the `/ops` usage page (T-042) |
| The three-step wizard + the activity heartbeat | **Q1** → **T-017** | it is T-013's UI, reshaped |
| The status page (its own route, public) | **Q1** → **T-018** | it moves entirely off the landing page |
| "New JD" — analyse the same resume against another JD | **Q4** → **T-046** | it needs the report page (T-040); the design is recorded in the Q4 quest notes so the brief, when Q4 opens, has it |

**The decisions, recorded:** `AD-014` (two clocks — idle 30 min refreshed by the heartbeat, ceiling
2 h that nothing refreshes; the heartbeat is client → server, activity-driven, throttled to ~3 min)
· `AD-015` (a background sweep **defers** the purge while an analysis is running; it **fails
closed** if the AI service cannot be reached; the beacon is **never** deferred).

**The contracts, written before the briefs:** `docs/API.md` §1 now has
`POST /api/v1/session/heartbeat` and `GET /api/v1/status` (with the four "states only, never
addresses" rules) and the two deadlines on the session state · `docs/DATA_MODEL.md` §1 has the new
`sessions.hard_expires_at` column.

**Two decisions the user made that changed the shape of things:**
- **No tab-close dialog.** The browser's "Leave site?" prompt cannot be customised, so the words
  live in the **privacy banner** and the close is silent and immediate. The hardest promise in the
  product, with nothing to apologise for.
- **Being on the analysis/report view counts as activity**, and so does a running analysis — so a
  user watching a job or reading a report is never swept out from under themselves.

**One thing moved that is not on the board yet:** the **browser polls job progress** instead of
holding an SSE connection (the user's "100 users = massive load" concern). The long-lived SSE/Redis
pub-sub stays server-to-server. Recorded in the Q2 quest notes so T-023's brief carries it.

**Next tasks: T-015** and **T-016** (the two API tasks, independent of each other), then **T-014**
(the typed client, now depending on both), then **T-017** and **T-018** (the web work).

### 2026-11-07 · manager s-20261107-1605 — T-015, T-016 and T-014 verified

All three came back at `review` from one worker session (`s-20261107-1415`). **Verdict: accepted on
all three.**

**T-015 — the two clocks.** `pytest tests/test_session_lifetime.py` → 13 passed (full api suite 59)
· ruff clean · a new session's idle deadline is `created_at + 1800` and its ceiling is
`created_at + 7200` (measured) · **the heartbeat slid the idle deadline by +4.30 s across a 4-second
gap and moved the ceiling by 0.00 s** · a heartbeat with no cookie → `404 invalid_session` and **no
row created** · a heartbeat on a session past its ceiling → `404` (the ceiling cannot be extended)
· **the janitor sweeps on either deadline** — verified with real ticks in both directions (a
session past its idle deadline is swept even with a future ceiling, and vice versa) · alembic
`0002` round-trips both ways.

**T-016 — the status endpoint.** `pytest tests/test_status.py` → 7 passed · `GET /status` → 200 with
**exactly** the four keys, each a state literal · **the leak scan against the live body found none
of** `postgresql`, `asyncpg`, `redis://`, `gapfinder:gapfinder`, `http://ai`, `:8001`, `:5432`,
`:6379`, `localhost` · public and session-free (answers with no cookie and with a bogus one, and
creates nothing) · **200 while broken**: postgres stopped → `"db":"down"` with the others still
`ok`; the ai service stopped → `"ai":"down"` · bounded.

**T-014 — the typed client.** lint/typecheck/build clean · `pnpm test` → **19 pass** ·
`pnpm api:types` twice → the same SHA-256 **before, after run 1 and after run 2**, byte-identical to
the committed file (no diff) · **the ESLint fetch ban still bites** (1 error, exit 1, clean after
removal) · the mocked **413** and **415** tests keep the API's own code and message.

**Three manager fixes:**
1. `docs/API.md` showed `document_count` in the heartbeat's sample — the heartbeat deliberately
   omits it (it must not count documents). **The manager had the contract wrong; the worker was
   right.** The two shapes are now shown separately.
2. **The manager had over-generalised the user's socket objection.** The Q2 notes said "the browser
   polls job progress instead of holding an SSE connection". The user's objection was to a socket
   held open *just to check whether the tab is alive* — answered by the heartbeat (`AD-014`). The
   progress stream is a different thing: it lives exactly as long as the analysis, and the AI work
   is the load either way. **The note is corrected** — the browser-facing stream stays SSE, as
   `docs/API.md` §1 specifies and as the `EventSource` wrapper implements.
3. **A committed migration is frozen.** T-015 re-sorted the imports in the already-applied
   `0001_api_initial.py` (one blank line, caused by a ruff isort config change). Alembic does not
   checksum migrations so nothing broke — but the rule is now written down in the Q2 quest notes.

**Next tasks: T-017** (the wizard + the activity heartbeat) and **T-018** (the status page) — both
consume the client that T-014 just finished.

### 2026-11-08 · manager s-20261108-0145 — T-017 verification (the wizard + the heartbeat)

T-017 came back at `review` (worker `s-20261108-0900`). **Verdict: accepted.**

`pnpm lint` / `typecheck` / `build` → exit 0 · `pnpm test` → **29 pass, 0 fail** · **no `beforeunload`
anywhere in `src/`** (0 hits — the beacon is still the only "leave" path) · the served page renders
step 1, the **privacy banner** and the stepper · **the heartbeat works over the browser's exact
path** — `POST http://localhost:3000/api/v1/session/heartbeat` through the rewrite proxy → **200**
with the cheap shape (no `document_count`), and `404 invalid_session` with no cookie · **the fetch
ban covers the new code** (a temporary `fetch(` in `src/lib/session/` → 1 error, exit 1; clean after
removal).

**The scheduler is the right shape and its tests are not vacuous** — the timers are injectable, so
the rules are proven without waiting: many events → **one** send and one pending timer; **10 idle
intervals → 0 sends and 0 timers** (an idle tab goes quiet); activity just before the window opens
still produces a send (the trailing edge, so continuous activity is never starved); the keep-alive
view sends every interval; a **hidden tab does not heartbeat even on the keep-alive view**;
`dispose()` clears every timer.

**The gating is pure and testable**, the step state lives in the workbench (so **Back preserves the
upload and the JD** — no re-upload), and **Analyse is disabled** with the label *"Analyse (coming
soon)"* — no fake job.

**One check the manager could not run:** no browser is attached to this session, so the manager could
not watch the wizard render or fire a real interaction. Everything the UI depends on was verified
server-side instead.

**Next task: T-018** (the status page) — the last task in Q1.

### 2026-11-08 · manager s-20261108-0155 — T-018 verification (the status page) — **Q1 closed**

T-018 came back at `review` (worker `s-20261108-1100`). **Verdict: accepted** — and with it,
**Q1 is complete**.

`pnpm lint` / `typecheck` / `build` → exit 0 · `pnpm test` → **32 pass, 0 fail** · `GET /status` → **200**
with the page shell · **the panel moved entirely off the landing page** (no panel there, a footer link
to `/status`, banner intact) · **it works when the API is down**: with the api service stopped,
`GET /status` still returned **200** and the shell rendered, and the proxied `GET /api/v1/status`
returned **500** — exactly what the client's `loadStatus()` catches; after the restart the same call
returned all four `ok` · **no addresses in the served page** (none of `postgresql`, `asyncpg`,
`redis://`, `gapfinder:gapfinder`, `http://ai`, `:8001`, `:5432`, `:6379`, `localhost`) · **two page
loads created no session** and the landing page makes **no** session request at all · **no polling** —
the panel fetches once on mount and offers a manual Refresh.

**The degraded state is a value, not an exception** — that is what makes the page work, and it is
tested: a rejected fetch becomes `{api:"down", db:"unknown", redis:"unknown", ai:"unknown",
reachable:false}` and never throws. One console error while the api is stopped is expected — that is
the failed request itself, not a render crash.

**One check the manager could not run:** no browser is attached, so the manager could not watch the
rows paint or click Refresh; the served HTML, the proxied behaviour with the api down, the fallback
tests and the session counts were verified server-side instead.

**Q1 is done (T-010 … T-018). Q2 · AI pipeline opens** — the manager writes its task files
(T-020 … T-027) before a worker can start.

### 2026-11-08 · manager s-20261108-0210 — Q2's task files written

Q2 opened with **ten** briefs, not eight. The quest's original table had two gaps that would have
left the pipeline broken, so the manager closed them:

- **T-028 · AI: the session endpoints the API calls** — the api already calls
  `POST /internal/sessions/{id}/purge`, `GET /internal/sessions/{id}/usage` and
  `POST /internal/sessions/{id}/running` **defensively** (T-012 and T-015 call them today and get
  404s), plus the session's job list that the "New JD" flow needs.
- **T-029 · API: the jobs endpoints** — the browser-facing `POST /api/v1/jobs`, the status, the
  result, the **SSE relay** and the download. The quest's table had no task on the **api** side of
  the jobs contract, and the Q2 acceptance ("the browser's progress bar moves step by step")
  cannot happen without it.

**The order that matters:**

```
T-020 (provider layer) ─┬─► T-027 (the MiniMax spike) ─┐
                         ├─► T-024 (the profile chain) ─┤
                         └─► T-025 (the JD chain) ──────┼─► T-026 (the runtime protocol)
T-021 (parsers) ─► T-022 (chunking)                     │
T-023 (queue + worker + events) ─┬─► T-028 (the session endpoints)
                                 └─► T-029 (the api's jobs endpoints)
```

**T-027 comes early on purpose.** The quest says the spike should be done *before* anything depends
on multi-turn tool use, so it is second, not last — and **T-026 depends on its verdict**.

**What every brief carries:**
- **No API key, no fake result.** The live checks are marked as conditional; the rest of the
  suite must pass with no key and no network. A worker that cannot run a live check says so.
- **The privacy rule**, task by task: no user content in a log line, an event payload, an error
  message or a decision; the `httpx` logger stays silenced; the PII middleware is on by default.
- **Embeddings stay off** (`AD-007b`) and **no HNSW index** is built over an all-NULL column.
- **A committed migration is frozen**; the ai service's tree is `alembic_version_ai` (`AD-012`).
- **OCR must be local** (T-021) — an external OCR service would ship the user's document to a third
  party and break the promise.

**Two new canonical commands** were added to `AGENTS.md` §8: the ai service's own Alembic commands,
and the spike run.

**Three tasks are claimable right now** — **T-020** (the provider layer), **T-021** (the parsers) and
**T-023** (the queue and the worker). They are independent of each other. Everything else waits on
one of them.

### 2026-11-08 · manager s-20261108-0220 — T-020 verification (the provider layer)

T-020 came back at `review` (worker `s-20261108-1300`). **Verdict: accepted.**

`pytest -q` → `19 passed, 2 skipped` — the two skips are the **live provider tests** and the
environment has **no API keys**, so they skip loudly and nothing is faked; the same suite with dead
proxies → `19 passed, 2 skipped` (**no test touches the network**) · ruff clean.

**The manager wrote an independent probe** (21 checks) and ran it inside the ai container against the
real database: one call → **exactly one** `llm_calls` row with the model, role, provider, tokens,
latency, `ok=true` and the cost from the price table · the payload the provider received was
`Contact [REDACTED_NAME] at [REDACTED_EMAIL]` — the email **and** the name gone before the call · a
failed call → one row, `ok=false`, and the error is the **class name only** (the probe's fake
failure message carried a fake key and a provider URL; **neither reached the row**) · the fallback →
one row recording the **fallback** model with `ok=true` · the budget refuses the call and **the
provider is never called** (and the refusal is recorded) · the cost arithmetic checked against a
real price table (1M in → `$3.000000`, 1M out → `$15.000000`, unknown price → `0`) · the provider
parameters: the manager gets `MiniMax-M3.1-Flash` @ `api.minimax.io/v1` with `reasoning_effort='high'`
and **no `thinking` body**, the workers get `deepseek-v4-pro`/`deepseek-flash` with
`thinking: enabled`, the judge falls back to `deepseek-flash`, and the key is masked in every repr.

**The worker found a real bug and fixed it:** Alembic's `fileConfig` was silencing the application's
loggers (`disable_existing_loggers=True`) — it broke a test, and in production a migration would have
turned the ai service's logs off. Accepted (the file is outside T-020's list).

**Three gaps filed in `docs/BACKLOG.md`:** phone numbers are not redacted (LangChain's detectors do
not cover them) · person names need an explicit list (T-024 must supply them) · a failed provider
call that still cost money is not in the ledger (a deliberate trade-off of the one-row rule).

**Now unblocked:** T-027 (the MiniMax spike) and T-024/T-025 (the two chains).

### 2026-11-09 · manager — T-021 amended: the parsers speak LangChain's contract

The user asked why the parsers were plain Python rather than LangChain. The answer, measured rather
than guessed:

- **LangChain is already in the LLM layer** — `with_structured_output` (T-024/T-025), the agents
  and the middleware stack (T-026), and the **PII detectors T-020 already uses**.
- **`langchain-community` would add 13 genuinely new packages** (numpy, aiohttp, pyyaml, attrs —
  most of the 42 it resolves are already in the image). The dependency weight is not the deciding
  factor.
- **The deciding factor:** its loaders are thin wrappers around the libraries we already pin, and
  they do not do the two things T-021 actually needs — the **OCR fallback** and the **quality
  flags**. The chunker's deterministic offsets are ours too.
- **The part we want is already free:** `langchain-core` (pinned, 1.7.6) ships both `Document` and
  `BaseLoader` — **zero new dependencies**.

So **T-021 now returns `langchain_core.documents.Document` objects behind a `BaseLoader`-shaped
`load()`**, with the source, the page and the character offsets in `metadata` — the parser drops
straight into the chains and the chunker with no adapter. Two new `## Done when` checks assert the
type and the loader shape (17 checks now). The brief also says plainly **why**
`langchain-community` is not a dependency, so the next session does not re-open the question.

**T-022** gained one matching line: the chunker consumes and produces the same `Document` type.

**Also found and fixed while re-running the stack:** LangSmith (a cloud tracer, shipped with
`langchain`) is now **pinned off** in compose and `.env.example`, and Postgres's healthcheck got a
120 s `start_period` so a slow WAL recovery after a machine restart no longer stops the stack from
starting.

### 2026-11-09 · manager s-20261109-2245 — T-021 verification (the parsers)

T-021 came back at `review` (worker `s-20261109-0900`). **Verdict: accepted.**

`pytest tests/parsers` → 14 passed (full ai suite 33 passed, 2 skipped) · ruff clean · the image has
**`pymupdf 1.28.2`** and **`tesseract 5.5.0`** (a system package, not a pip one).

**The manager wrote an independent probe** (22 checks) and ran it inside the ai container: every
document is a **LangChain `Document`** with `source`/`mime`/`page`/`char_start`/`char_end` in the
metadata, the page numbers are 1-based and sequential, and the parser **is** a `BaseLoader` whose
`load()` returns the list · **`text[char_start:char_end] == page_content` for every page** (the
offsets are honest) · the pages are joined by a blank line · the **OCR path really runs** (the
scanned fixture → `has_text_layer=False`, `ocr_used=True`, 42 characters of OCR'd text,
`is_empty=False`) and a text PDF comes back with `ocr_used=False` · **the dispatch is on the MIME,
not the filename** (a PDF named `.txt` parses as a PDF) · an unknown mime is refused · **the error
messages carry no document content** (a marker planted in a damaged file never appears) · the
fixtures total **57 882 bytes**.

**One real behaviour the manager found and fixed:** the parser trusted the MIME column. That column
is sniffed at upload, so it cannot be wrong in the normal flow — but a **DOCX claimed as a PDF
parsed "successfully"**: PyMuPDF opens a ZIP as a comic-book archive and returned the DOCX's own XML
text (88 characters, no error). *The wrong document in an analysis is worse than a refusal.* The
manager added a magic-bytes check to the PDF and DOCX parsers (the same rule the upload sniffer uses)
and a regression test. The probe now raises *"The document is not a PDF."*

**Also noted:** DOCX **tables** are not included (paragraphs only) — the worker's own note; it only
matters for table-formatted resumes.

**Now unblocked:** T-022 (the chunker), and T-024/T-025 (the two chains).

### 2026-11-10 · manager s-20261110-0020 — T-022 verification (the chunker + the store)

T-022 came back at `review` (worker `s-20261109-1100`). **Verdict: accepted.**

`pytest tests/retrieval` → 15 passed (full ai suite 49 passed, 2 skipped) · ruff clean · `alembic
current` → `0002 (head)` in the **`alembic_version_ai`** table · `\d chunks` → **exactly the seven
documented columns**, `embedding halfvec(1536)` **nullable**, and **no HNSW index** — exactly as
the brief required (an index over an all-NULL column would be dead weight and a false promise).

**The manager wrote an independent probe** (22 checks, 0 failures): joining the chunk contents
reproduces each page's text **character for character** (73/73, 41/41 — no text lost, none
duplicated) · **`parsed_text[char_start:char_end] == page_content` for every chunk** (the offsets
index the *parser's* assembled text, checked against `ParseResult.text` and not against the chunk
list) · deterministic · **every stored embedding is NULL** · the ordinals are `0..n-1` · the keyword
search finds a phrase that really is in the document, carries its metadata, finds **nothing** for a
phrase that is not, and **another job's chunks are invisible** · `vector_search` refuses with
`EmbeddingsNotConfigured` — while already carrying the pgvector rules for the day it is not
(`hnsw.iterative_scan = strict_order`, `embedding IS NOT NULL`, the planner-friendly bare
`ORDER BY embedding <=> CAST(...)`).

**One trap recorded:** the embedding dimension is **frozen at 1536** by the migration, and
`AI_EMBEDDING_DIM` says 1536 too — they agree today, but changing the env var alone would make the
code and the column disagree; a new dimension needs a new revision. Filed in the backlog.

**Now unblocked:** T-023 (the queue and the worker), T-024/T-025 (the chains) and T-027 (the
MiniMax spike).
**T-023** must build the AI-side purge and usage endpoints that this task calls defensively.

### 2026-11-10 · manager s-20261110-0035 — T-023 verification (queue + worker + events + SSE)

T-023 came back at `review` (worker `s-20261110-0900`). **Verdict: accepted.**

`pytest tests/queue` → 16 passed (full ai suite 65 passed, 2 skipped — the same with dead proxies, so
no test touches the network) · ruff clean · `alembic current` → `0003 (head)` in
`alembic_version_ai` · `\d jobs` → the DATA_MODEL columns plus the three documented extensions
(`jd_text`, `attempt`, `lease_until`) · `\d job_events` → the columns, the `(job_id, seq)` index
**and a UNIQUE constraint** on it — the backstop behind the gap-free `seq`.

**The manager wrote an independent end-to-end probe** (33 checks, 0 failures) against a **real arq
worker**: `POST /internal/jobs` → **202 `queued`** → the worker → **`done` at 100 %** with a
`finished_at` · three events with `seq` **1, 2, 3 and no gaps** · the messages are static labels and
**the JD text is in no payload** · every SSE frame carries `id: <seq>`, there is a `progress` and a
`done` frame, and **the stream closes** after the terminal frame · `after=<seq>` skips exactly what
the client already has (the manager read the frames: the first is `id: 2`) and the resumed stream
still ends with `done` · the JD text is in the **job row** (it must be — the worker needs it) and in
**no event** · the **lease sweeper** requeues an expired-lease job once (with `attempt: 2` in the
event), leaves a **NULL** lease alone, and **fails the second attempt for good** with the
user-safe *"The analysis was interrupted twice."*.

**Manager fix: the compose file had no `worker` service** — a job could not run without starting
arq by hand. The worker flagged it and asked the manager to add it. It is now a service (same
image, same env, `arq app.worker.WorkerSettings`), and the manager **verified it**: the stack logs
*"Starting worker for 2 functions: run_job, cron:sweep_leases"*, and a job posted to the API is
picked up and finished **in 0.22 s**. The stack is self-contained.

**The manager also added the three schema extensions to `docs/DATA_MODEL.md` §2** so the model and
the schema agree.

**Next: T-024/T-025** (the two chains) and **T-027** (the spike); **T-026** replaces the
placeholder handler, **T-029** proxies the stream to the browser.

### 2026-11-10 · manager s-20261110-1535 — T-024 verification (the profile chain)

T-024 came back at `review` (worker `s-20261110-1200`). **Verdict: accepted.**

`pytest tests/chains` → 9 passed, 1 skipped (the live extraction — no key, skipped, **not faked**);
the full ai suite → 74 passed, 3 skipped, the same with dead proxies · ruff clean.

**The manager wrote an independent probe** (24 checks, 0 failures): the skill is extracted and its
evidence points at **exactly the quote** in the document (the manager read `text[char_start:char_end]`
and it *is* the quoted text) · the span label matches the offsets (`chars 69-90`) · the page is
resolved to 1 · the years are extracted (8.0) · `prompt_versions == {"profile": "p1"}` · **exactly one
`llm_calls` row** with the tokens and `ok=true` · a quote that is not in the document is refused and
**the quote is never echoed** (the manager planted a marker in it) · a claim that is not in its quote
is refused · an empty quote is rejected by the schema · a provider failure is refused with a static
message and the row carries the error **class only** (`'RuntimeError'`), no key.

**The central design decision is the right one:** the **model produces a verbatim quote and the chain
computes the offsets** — model-generated offsets would be guesswork. The chain searches the
document (exact, then case-insensitive), maps the match to a page, and the offsets index the
*parser's* assembled text (the same `"\n\n"` join), so a claim can be pointed back at the document
the user uploaded.

**One documented corner, accepted:** a quote containing a redacted email or URL will not resolve
(the model sees the redacted text, the chain searches the original) — and the chain **refuses**
rather than citing a span that does not exist.

**Next: T-025** (the JD chain, the sibling task) and **T-027** (the spike); **T-026** wires this
chain into the worker.

### 2026-11-10 · manager s-20261110-1550 — T-025 verification (the JD requirements chain)

T-025 came back at `review` (worker `s-20261110-1500`). **Verdict: accepted.**

`pytest tests/chains` → 19 passed, 2 skipped (the full ai suite 84 passed, 4 skipped, the same with
dead proxies) · ruff clean.

**The manager wrote an independent probe** (31 checks, 0 failures): the **required / nice-to-have
flags** are right — *"Required: 3+ years of Python"* → `required=True`, *"Experience with
PostgreSQL is a plus"* and *"Nice to have: Kafka"* → `required=False` · the per-skill `min_years`
is kept (3.0) and a skill with no minimum has `None` · the overall minimum is extracted with its
own evidence · the certification is `required=True` · **the span points at the quote** ·
`prompt_versions == {"requirements": "p1"}` · **one** `llm_calls` row with the tokens · **the prompt
names all seven wording cues** (required / must have / essential / minimum **and** nice to have /
preferred / a plus / bonus) · a quote not in the JD is refused and never echoed · a claim not in its
quote is refused · years with no numeric source are refused · a provider failure is refused with a
static message and the row carries the error **class only**.

**The regression re-run that mattered:** the worker refactored the profile chain onto a new shared
`app/chains/support.py`. The manager **re-ran the whole T-024 probe** against the refactored code —
**24/24, identical results** (the same spans, the same prompt version, the same error messages).
The refactor changed no behaviour, and the two sibling chains can no longer drift.

**Manager fix — a real defect the worker's tests missed.** `require_number()` only checked that the
quote contained **a** digit, not that it contained **the number the model claimed** — so a model
could claim `min_years: 10` citing *"3+ years of Python"* and the chain would accept it as
verified evidence, and that number is what the score uses. The rule now requires the quote to carry
**that** number (per-skill and overall), with two regression tests. The **profile** chain keeps the
digit-only rule on purpose: a *total* years of experience is an inference from dates with no single
source line — the two cases are genuinely different and are now treated differently.

**Next: T-027** (the MiniMax spike), then **T-026** (the runtime protocol), which wires both
chains into the worker.

### 2026-11-11 · manager s-20261110-1740 — T-027 and T-026 verified

Two tasks from one worker session, both **accepted**.

**T-027 — the MiniMax tool-calling spike.** `pytest tests/spike` → 2 passed, 2 skipped (the full ai
suite 101 passed, 6 skipped) · ruff clean. The manager's own probe (14 checks, 0 failures): **the
stock converter really does drop the reasoning** — the manager reproduced it and read the actual
output (`{'content': None, 'role': 'assistant', 'tool_calls': [...]}` with no `reasoning_content`) ·
the **adapter re-attaches it** (and the tool call survives) · **every registry role** —
`manager`, `worker`, `worker_fast`, `judge` — returns the preserving client and sends the reasoning
back · the verdict is **`unknown`**, not a guess · the live test **skips loudly** with the exact
no-key reason · the research note has **0** matches for `sk-…` and is indexed.

**The spike earned its keep:** the risk was real and was found **without a key** — even if MiniMax
returns reasoning, the stock client threw it away between turns. The mitigation
(`ReasoningPreservingChatOpenAI`) is in the code now and T-026 was built on it.

**T-026 — the runtime manager/worker protocol.** `pytest tests/agents` → 13 passed (full suite 101
passed, 6 skipped) · ruff clean · `alembic current` → `0004 (head)`. The manager's probe (27
checks, 0 failures): the plan becomes the **`tasks` rows** with a non-empty acceptance · **the
worker receives only the brief** (*"You receive no project context"*, and no job id in the messages) ·
**the tool layer enforces `allowed_tools` in code** — an outside tool raised `ToolNotAllowed` and
**never ran** · **the evidence gate** refuses a claim without evidence (`revise`, with the failed
check named) · **a blocked task escalates citing the diagnosis** (*"The task was blocked: the
model-call budget ran out"*) · **a revise creates a new task row** (attempt 2, parent, `ready`) ·
**the seven-word vocabulary is a database CHECK**, not just a Python enum · the **admin view returns
pointers and counts only** (the manager planted a marker in the JD — absent from the response).

**One deliberate substitution, accepted:** the brief asked for the `TodoList` middleware; the worker
persists the plan as `tasks` rows instead — durable, renderable, and it survives a crash. The plan
the user sees is still the manager's real plan.

**Next: T-028** (the AI's session endpoints) and **T-029** (the api's jobs endpoints + the SSE proxy).

### 2026-11-11 · manager s-20261111-0845 — T-028 verification (the AI's session endpoints)

T-028 came back at `review` (worker `s-20261111-0900`). **Verdict: accepted.**

`pytest tests/session_endpoints` → 11 passed (full ai suite 112 passed, 6 skipped) · ruff clean.

**The manager wrote two end-to-end probes** against the running stack (45 checks, 0 failures):

**The endpoints answer** — `/usage` → the three totals · `/running` → `{"running": false}` for a
finished job · `/jobs` → the session's job with **exactly** the five fields and **no**
objective/brief/summary · an unknown session → **zeros** ✓.

**The api now purges BOTH sides** — the manager created two sessions (a document and a job each),
deleted one through `DELETE /api/v1/session`, and found the api's session row, the api's document
row, the **ai's** job row, the ai's events and the **file** all gone — while the second session's
job, document, folder and session all survived ✓. A second purge returns zeros ✓.

**The audit row carries the real totals now** — `document_count 1`, **`job_count 1`**. Before this
task the api's usage call 404'd and the job count was always zero.

**The deferral works, live (`AD-015`)** — a session past its deadline with a job still `queued`: the
ai answered `{"running": true}` and the api's janitor **deferred** — the session, its document and its
file all survived the sweep. Once the job landed, the next sweep took everything, with the audit row
recording `1|1`.

**Next: T-029** (the api's jobs endpoints + the SSE proxy) — the last task in Q2.

### 2026-11-12 · manager — the provider switch to OpenRouter, and the first live model calls

The user pointed the stack at **OpenRouter** (one token, many models). The manager changed `.env`
(base URLs + explicit `provider/model` slugs), recreated the containers and **ran the live tests for
the first time in the project's life**. Four things came out of it:

1. **The base URL was wrong.** OpenRouter's API is `https://openrouter.ai/api/v1` — the bare `/v1`
   returns OpenRouter's **website** with a `404` and an HTML body, which reads like a bad key. The
   token itself was fine.
2. **The reasoning was being dropped before our adapter could see it.** The `openai-python` client
   keeps a message's unknown fields in `model_extra`, but LangChain only copies the fields in
   `model_fields_set` — and OpenRouter's `reasoning` is an *extra* field. `ReasoningPreservingChatOpenAI`
   now overrides **two** methods: `_create_chat_result` (move the reasoning out of the provider's
   extras) and `_get_request_payload` (put it back, **under the same key the provider used** —
   `reasoning` for OpenRouter, `reasoning_content` for MiniMax's own API).
3. **A number in a document may be spelled out.** The live profile extraction **failed** on a CV
   that says *"Python engineer with **five** years of experience"* — the rule demanded a *digit*.
   Only a live run finds that; every stubbed test used "8 years". `require_number` now accepts a
   number as a word as well as a digit, and the live extraction passes.
4. **The provider does not always hand the reasoning back.** In a tool-call turn the `reasoning` key
   comes back **empty** — intermittently. So the live test now **skips** when there is nothing to
   measure and asserts our own contract ("given the reasoning, we send it back") when there is.
   `docs/research/05-minimax-reasoning-round-trip.md` carries the evidence and the verdict
   (`preserved`).

**Also noted:** the live tests are inherently **non-deterministic** (the model's output varies) — one
live JD run failed once in eight and the rest passed. The chain's strictness is the design (no
unverified evidence); the runtime's answers are the protocol's `revise` decision and the gate's one
repair pass. The live tests must stay out of the offline CI gate.

**Not changed (flagged for T-045):** `llm_calls.provider` is still hardcoded to `minimax`/`deepseek`
by role, so an OpenRouter call is recorded under the model's maker rather than the endpoint it was
served by.

### 2026-11-11 · manager s-20261111-1025 — T-029 verification (the api's jobs relay) — **Q2 closed**

T-029 came back at `review` (worker `s-20261111-1200`). **Verdict: accepted.**

`pytest tests/test_jobs.py` → 12 passed (full api suite 71 passed, 73 with the manager's two tests; the
ai suite 112 passed, 6 skipped — untouched) · ruff clean.

**The manager wrote an end-to-end probe** against the running stack (30 checks, 0 failures):
`POST /api/v1/jobs` → **202 `queued`** · the validation rules (**422** for neither/both JD, **413**
over 20 000 characters, **404** for an unknown document) · **the SSE stream works end to end** —
`text/event-stream`, frames `id: 1..3` with `progress` and `done`, a `keepalive` frame when the
stream is quiet, and **the stream closes** after the terminal frame · **`Last-Event-ID: 2` returned
only `id: 3`** (a reconnecting browser does not replay what it has) · a job from **another session →
404** · **no JD text in the api's logs**.

**The worker found a real bug in the shared middleware and fixed it:** the request-id middleware was a
`BaseHTTPMiddleware`, which **buffers the response body** — it hung every SSE stream. It is now
**pure ASGI** (same log line, same `x-request-id`, nothing buffered). Accepted, and necessary.

**Manager fix — the api was telling the user a lie.** The dispatch discarded the ai service's
message and substituted its own: a job that exists but has **no report yet** came back as *"The job
does not exist."* The ai's real message (*"No result is available yet."*) is now forwarded — but
**only** when it is a short, plain, single-line string, so an upstream error page can never leak
through. Two tests cover both halves.

**Two forward-contract gaps remain, declared not hidden:** the ai service has **no cancel endpoint**
and **no result payload** (the `analyses` table arrives with Q4), so a live cancel returns **409**
and a live result/download **404**.

**Q2 is complete.** Q3 opens with **T-030** (the skills catalogue) and the matcher (T-031) — the
manager writes those briefs before a worker can start.

**One more manager fix, found while restarting the stack:** `scripts/dev.ps1` — the documented way
to start everything — **died on a normal build**. `docker compose` writes its progress to *stderr*,
and the script ran with `$ErrorActionPreference = 'Stop'`, so PowerShell turned ordinary build
output into a terminating error. The script now relaxes the preference around the native commands
and checks the exit code instead, and it waits for the new **worker** service as well. Verified:
`./scripts/dev.ps1` → all six services up, `stack is up:`, exit 0 — and a job posted to the API was
picked up and finished in 0.30 s with the gap-free events `1 starting`, `2 placeholder`, `3 done`.

### 2026-11-12 · manager — Q3's briefs written (seven files), and Q2's last piece named

The user asked for Q3's briefs. **Seven files** were written, each with runnable `## Done when`
checks and a `files:` list a worker can respect.

| Task | What it delivers | Depends |
|---|---|---|
| **T-029b** | The worker's **real** handler — parse → profile → requirements, the artefacts, the prompt versions. **Q2's last piece.** | T-023, T-024, T-025 |
| **T-030** | The skill catalogue: ~300 skills, **alias-rich**, seeded, idempotent, with real courses and certs. | T-004 |
| **T-031** | Canonicalisation + the matcher. Exact → alias → normalised, **no model call**; matched/missing/excess **disjoint and complete**. | T-022, T-030 |
| **T-032** | The score: `PLAN.md` §5 in code, the weights in **one versioned config**, the factors stored, the bands tested at the boundaries. | T-031 |
| **T-033** | The gaps (each with the JD's span), the required-vs-preferred certs, and the `analyses` row in the **exact** `API.md` §4 shape. | T-031, T-032 |
| **T-034** | The learning plan from the **catalogue** — courses, prerequisite order, hours, cost, free. | T-030, T-033 |
| **T-035** | The self-check gate: six checks, **one** repair pass, then ship `low_confidence` with the failed check names. | T-026, T-033, T-034 |

**The decisions the briefs freeze** (so a worker cannot quietly choose otherwise):

- **The score is code** (`AD-006`), the weights are versioned, and the **test asserts the weights
  match `PLAN.md` §5** — so a drift between the document and the code fails the build rather than
  the product.
- **The matcher is code too** — no model call. With embeddings off (`AD-007b`), the **alias table
  is** the fuzzy matcher, which is why T-030 is a hard dependency of T-031 and why 80 % of the
  catalogue's rows must carry two or more aliases.
- **A gap without evidence is a failed report.** Every gap cites the JD's span — that is what the
  gate checks.
- **A missing required certification is a hard gate**, not a gradient.
- **The learning plan comes from the catalogue**, never from a model: a model would invent courses,
  URLs and prices, which is exactly what the catalogue exists to prevent.
- **The critic stays advisory** and must run on a **different model** from the generator. It may
  override an accept; it may not silently break a good report.
- **One repair pass, then ship with the doubt visible.** A low-confidence report is a good outcome.

**Also amended:** Q2's quest file now lists **T-029b** and says plainly that the worker still runs
the `placeholder` — the pipeline is real but **not yet wired**, so the quest's acceptance is honest
about what is missing. The board's Q3 rows link to their briefs, and the quest file carries the
task table with the corrected dependencies.

**Next:** **T-029b** (Q2's last piece), then **T-030** opens Q3.

### 2026-11-12 · manager s-20261112-1400 — T-029b verification (the worker's real handler) — **accepted**

T-029b came back at `review` (worker `s-20261112-1135`). **Verdict: accepted.** The worker's code
was **staged but not committed** — the manager committed it.

**Every `## Done when` line re-run by the manager against the running stack:**

`pytest -q tests/queue` → **23 passed** · `ruff check .` → `All checks passed!` · `ruff format
--check .` → `86 files already formatted` · the key-free suite → **119 passed, 7 skipped** · the
whole ai suite with the key → **125 passed, 1 skipped** · the api suite → **73 passed** ·
`grep -rnF "not wired yet" app` → **exit 1, no hits**.

**The live end-to-end (the manager's own probe):** a session → a TXT upload → `POST /api/v1/jobs`
→ **done in 64 s**, with the events `starting`, `parsed-text` (started → ok), `extract_profile`
(started → ok), `extract_requirements` (started → ok), `report`, `done` — `seq` 1…9, gap-free,
relayed by the api's SSE with the terminal frame. The three artefacts were on disk and **the
report's three sha256 matched the files byte for byte**. The job row carried
`prompt_versions={"profile":"p1","requirements":"p1"}`, `model_manager=minimax/minimax-m3.1-flash`,
`model_worker=deepseek/deepseek-v4-pro`, `progress_pct=100` and a `finished_at`. The ledger held
**exactly 2 `llm_calls`** — one per chain, no double-recording. The protocol rows were there: 1
task (`done`), 1 report (3 artefacts, 5 claims), 1 verification (`accept`), 1 decision (`accept`),
and `GET /admin/jobs/{id}` listed all of it **plus the two model calls with their tokens, cost and
latency**.

**A live failure, forced deterministically:** the upload was removed before the worker read it →
the job ended `failed` with `error = "The uploaded document could not be found."` and a
`job_events` row carrying `error_class = PipelineError` — a fixed sentence, never the document.

**The leak sweep: 0 hits** in `job_events.payload`, `job_events.message`, `tasks.objective`/`brief`,
`decisions.rationale` and `task_verifications` — for the CV's text *and* the JD's.

**Three checks the brief did not ask for — and they are the ones that matter:**

1. **The purge takes the artefacts with it.** Deleting the session through the api removed the
   artefact folder **and** every row (`jobs`, `tasks`, `job_events`, `llm_calls` → 0). The privacy
   promise holds now that the content lives in files and not just in rows.
2. **The lease heartbeat works, and it is necessary.** The live job took **64 s** against a **60 s**
   lease; `attempt = 1` and **2** calls (not 4) prove the sweeper did not requeue a job that was
   still working. Without the heartbeat — which is not in the brief — that job would have run
   twice and cost twice.
3. **The claims' evidence reference does not resolve to a file** (`extracted-profile.json` vs the
   real `extracted-profile.attempt1.json`). Nothing is broken, but **T-033 must settle the
   convention** — the gate checks that a gap's evidence resolves.

**Two observations, not failures:** the write-once artefact rule is implemented but untested; and
the **web app still says "analysis is not wired yet"** with the Analyse button disabled — that is
Q4/T-040's work, and **T-040's brief must replace that string**, because after this task it is false.

**One real product problem, measured — and now a task.** The worker flagged the live flakiness (2
failures in 4 runs); **the manager measured 1 failure in 5 live runs** (the requirements chain; the
ledger kept `extract_profile … ok=f, error=ValidationError`). The chain's strictness is the design
and the job survived it as a safe failure — but a user sees *"The analysis failed."* one time in
five, and `docs/AGENT_PROTOCOL.md` §9 already promises *"the job retries once"*.
**T-029c** is that retry: one repair pass, the same strictness on the second attempt, both
attempts in the ledger.

### 2026-11-12 · manager s-20261112-1500 — T-029c verification (the repair pass) — **Q2 closed**

T-029c came back at `review` (worker `s-20261112-1135`). **Verdict: accepted.**

`pytest -q tests/chains` → **33 passed** (the two live *five-in-a-row* tests included) · key-free →
**31 passed, 2 skipped** · the whole ai suite with the key → **135 passed, 1 skipped** · the api
suite → **73 passed** · ruff clean · the strictness tests, by name → **4 passed**.

**The retry fires live.** Two end-to-end runs through the worker, the manager's own: a CV the chain
can cite → `done`, two ledger rows, three artefacts, nine gap-free events; a CV the chain *cannot*
cite (the role title and the employer in different sentences) → the job `failed` with *"The cited
evidence does not support the claim."* and **two** `extract_profile` rows, both `ok=f,
error=EvidenceError` — before T-029c that job would have made **one** call and failed. No document
text in the events.

**The measurement, honestly stated:** the manager ran the live chains **five times each** — **10
turns, 10 successes, 0 bad turns**, so on that occasion the repair pass never had to fire. The
*rescue* is proven by the deterministic test (a scripted bad turn then a good one: 2 calls, the
first `ok=f`, the second `ok=t`); the *firing* is proven live by the failed CV. The baseline this
task was written from — **1 failure in 5 live runs** — is now **0 in 5** of the same two tests,
which run five times each inside the suite.

**The design, checked line by line:** the retry is bounded (`ai_chain_max_attempts`, default 2 —
never a third call); the strictness does not move (the second attempt obeys the same rules); the
repair prompt carries a **fixed sentence only**, never the model's output and never the document's
text (a marker test proves it); the **budget is enforced on this path for the first time** — the
retry is *refused*, not spent, at `AI_MAX_MODEL_CALLS_PER_JOB`; and the ledger now describes the
**attempt** rather than the HTTP call, so a rejected quote reads `ok=f, error=EvidenceError` with
the tokens still on the row.

**One existing test had to change** (`test_a_provider_failure_records_the_class_and_raises_a_safe_error`
now expects two ledger rows) — a direct consequence of the behaviour the brief demanded. **No
strictness test changed.**

**Manager fix:** the worker flagged that `ai_chain_max_attempts` was missing from `.env.example`
(outside its file list) — **the manager added it**, with a comment that says what it does.

**Two observations, not failures:** the retry cannot rescue a *systematically* unciteable claim
(that is T-024's rule working, and it is why a live run can still end `failed`); and the live tests
now cost 3–5 minutes and stay non-deterministic — they must stay out of the offline CI gate.

**Q2 is closed.** T-020 … T-029c, every task verified. **Next: T-030**, the skill catalogue - it
opens Q3.

### 2026-11-13 · manager s-20261113-0900 — T-030 verification (the skill catalogue) — **accepted**

T-030 came back at `review` (worker `s-20261112-1135`). **Verdict: accepted.** The machine had
restarted, so the manager started Docker Desktop and **rebuilt** the ai image first — the running
containers were on the old code.

`pytest -q tests/catalog` → **11 passed** (it prints *median=2 min=1 max=5 share≥2=99.7 %* and
*289 rows, fingerprint 3e69affa1f61*) · ruff clean, 93 files · the whole ai suite **145 passed,
2 skipped** · the api suite **73 passed** · the web suite **32 passed**.

**The schema is exactly the contract.** `\d skill_catalog` → `skill` text pk, `display_name`,
`aliases` text[], `category`, `importance` double precision, `certs` jsonb, `courses` jsonb,
`prereqs` text[], `source`, `updated_at` timestamptz — plus two CHECK constraints and an index on
`category`. The revision lands in **`alembic_version_ai`** (`0005 (head)`) and the api's tree stayed
at `0002`: `AD-012` respected. `downgrade base` → `upgrade head` works both ways.

**The data, measured from the database:** **289 rows** (the brief wanted 250–350) across 14
categories — languages 28, frontend 20, backend 22, databases 27, data-engineering 26, analytics 20,
machine-learning 25, cloud 18, devops 27, testing 16, security 16, mobile 10, systems 15, practices
19 — **99.7 %** with two or more aliases (the brief wanted 80 %), `importance` 0.2…0.95 across **16
distinct values**, **0** rows that are not `source = 'catalog'`, **0** dangling prerequisites
(checked in SQL, not only in Python), **0** cycles (a recursive CTE over the whole graph) and **0**
ambiguous aliases. The four alias promises are there: `postgresql` → postgres/psql/pgsql/postgre
sql/postgres 16, `kubernetes` → k8s/kube, `javascript` → js/ecmascript/es6/es2015/vanilla js,
`amazon-web-services` → aws/amazon aws/amazon web services/amazon cloud.

**Idempotency, at the database level:** the seed ran twice through the documented command and the
row count (289) **and the fingerprint — which includes `updated_at` — is byte-identical**
(`887276dfd905…` before and after). The second run does not even touch the rows.

**Three checks the brief did not ask for:**

1. **The URL liveness sweep** — all **79** distinct course and certification URLs: **61 return 200**,
   **9 return 403** (the site blocks headless requests — Udemy, Oracle, Coursera, Cisco, PMI,
   Scrum.org, Snowflake, Astronomer, Postman; a browser click is likely fine) and **9 return a
   genuine 404**: `natural-language-processing`, `kafka`, `scrum`, `numpy`, `agile`, `mysql`,
   `flask`, `snowflake` and the `dbt` **certification**. **A real data defect** — the learning plan
   would hand the user a dead link, which is worse than no course.
2. **The idempotency in the database**, not just in the test's fingerprint.
3. **The prerequisite graph in SQL** — the Python validator is good; the manager checked the stored
   rows too.

**One deviation, and the manager fixed the doc:** `DATA_MODEL.md` §2 says `source` is `text`; the
implementation uses **`varchar(16)`** with the same CHECK. The code is right, so **the doc was
corrected** — a silent drift between the contract and the schema is how the next worker "fixes" the
wrong side.

**The one thing the worker flagged, and the manager agrees with:** **course coverage is 52/289
(18 %) and certification coverage 22/289 (8 %).** Only real courses are attached — the right call,
and the brief demands it. But Q3's acceptance line says *"every missing skill with a catalogue entry
maps to at least one course"*, and with 18 % coverage most gaps would have nothing attached.
**T-030b** is written: grow the coverage and repair the nine dead links, prioritised by
`importance`, with the "no invented courses" rule intact.

**Accepted.** The catalogue is real, alias-rich, internally consistent and idempotent.

### 2026-11-13 · manager s-20261113-1300 — T-030b verification (the course and certification coverage) — **accepted**

T-030b came back at `review` (worker `s-20261113-1020`). **Verdict: accepted.**

`pytest -q tests/catalog` → **16 passed** (it prints *courses: 142/142 skills at importance ≥ 0.6
covered*, *certifications: 19/39 top skills covered*, *free courses: 138/142 = 97.2 %*) · ruff
clean, 93 files · the whole ai suite **151 passed, 1 skipped** · the api suite **73 passed**.

**The coverage line, measured from the database:** **142 of the 142** skills at importance ≥ 0.6
have a course — **100 %** (was 52 of 289 overall) · **30** skills carry a certification (was 22) ·
the **free share is 97.2 %** (only four paid courses left, $139 in total) · the 20 top skills with
no certification are **pinned** in the test with a documented reason each, so a silent regression
shows up.

**The links — the manager swept all 150 independently, twice:** **0 × 404, 0 unreachable** (142
return 200, 7 are bot walls — dev.mysql.com, Oracle, Cisco, PMI, Snowflake, two Udemy — and one is
TryHackMe rate-limiting this machine, which a browser would not hit). The worker's own sweep said
the same. The **ten** dead links are gone, replaced with real alternatives (DeepLearning.AI's NLP
specialization, Confluent's Kafka index, Scrum.org's PSM page, numpy.org/learn, Atlassian's agile
course, the MySQL 8.4 tutorial, the Flask tutorial, learn.snowflake.com, learn.getdbt.com and the
Airflow tutorial — the tenth was found by the worker, not by the manager).

**Three checks the brief did not ask for:**

1. **The skill rows are untouched — field by field against the previous commit.** All 289 rows
   (display name, aliases, prerequisites, importance, category) are **identical**. The task added
   courses and certifications and nothing else.
2. **The `COURSES.update()` semantics, read for hidden data loss.** The merge *replaces* rather
   than appends, so a skill with a live course would silently lose it. The manager diffed the two
   states: **the only nine courses replaced are exactly the nine dead ones** — every live original
   was kept. The data is right, but the **mechanism is a footgun** for whoever edits that file
   next.
3. **The URL sweep twice**, because a 150-request burst can produce a 429 that is the checker's own
   doing. The sequential pass confirms nothing is dead.

**Manager addition:** the worker checked the links with a throwaway script that was then lost, so
the check could not be repeated. **The manager wrote `scripts/check_catalog_urls.py`** — it reads
the links from the data file, checks them in parallel with a browser User-Agent, reports the bot
walls separately, and **exits 1 on a dead link**. The suite stays offline; the script does not.

**Two observations, not failures:** 25 of the new courses are official documentation or tutorial
sites rather than video courses — real, with real hours, but the manager noted in **T-034's brief**
that a plan should prefer the **video course** when a skill has both; and the long tail below
importance 0.6 (147 skills) still has no course, which is the brief's stated priority.

**Accepted.** The catalogue can now close a gap.

### 2026-11-13 · manager s-20261113-1400 — T-031 verification (the canonicaliser + the matcher) — **rework**

T-031 came back at `review` (worker `s-20261113-1205`). **Verdict: rework** — one real defect in the
canonicaliser. Everything else passed.

`pytest -q tests/matching` → **21 passed** · ruff clean, 99 files · the whole ai suite **172 passed,
1 skipped** · the api suite **73 passed**. The canonicalisation order is exact → alias → normalised
with the alias recorded; unknown text is never invented; `kubernetes` is not matched by `docker`;
the requirement partition is complete and disjoint; a one-sided match is refused **by the model**;
five runs are byte-identical; the artefact is write-once with its sha256; and the `llm_calls` count
does not move — with a **guard test** proving that check is not vacuous.

**The defect: a dotted version never folds, and the task's own research note says it does.** The
note claims *"`postgresql 16` and `python 3.11` fold"*. The first does; the second does not:

```
'python 3'    -> normalise: 'python 3'    | fold: 'python'  | key: 'python'    ✓
'python 3.11' -> normalise: 'python 3 11' | fold: 'python 3' | key: 'python 3'  ✗
```

`normalise()` replaces the "." in "3.11" with a space **before** `fold_version()` runs, so the
version regex strips only the trailing " 11" and the key keeps the "3". The catalogue's own alias
"python 3" folds to the key "python", so the two never meet and the text is reported **unmapped** —
a skill the candidate plainly has, silently lost.

**The manager measured the impact:** 34 realistic "name + version" strings, **15 unmapped** —
`Python 3.11`, `Python 3.9`, `Django 4.2`, `Spring Boot 2.7`, `Kubernetes 1.29`, `Go 1.21`,
`Rust 1.75`, `Terraform 1.5` (the dotted version) and `Node 18`, `.NET 8` (no catalogue row —
that is **T-030c**). `Java 17`, `React 18` and `Vue 3` resolve today only because the catalogue
happens to list those *exact* versions as aliases.

**The fix list is in the task file**: fold the version before the punctuation is flattened (or make
the regex tolerate the flattened form, or fold until the key is stable), prove that the free text
and the catalogue's alias produce the **same key**, keep the narrow fold (`c++`, `s3`, `ec2`, `k8s`,
`oauth2` must not move), and fix the research note that claims a behaviour the code does not have.
Everything else stands.

**The design decision the manager accepts:** the worker modelled the requirement partition as
**four** buckets — `matched + missing + unmapped` (requirements) and `excess` (profile-side) —
instead of the brief's three. **That is right.** The brief itself says a requirement the catalogue
cannot resolve is *"a question, not a gap"*; putting it in `missing` would be a **false gap** the
user cannot close, and putting it in `excess` is a category error. Nothing is dropped, nothing is
counted twice. **The manager amended the downstream briefs** so the model is carried consistently:
T-032 (the coverage denominator counts the **resolvable** required requirements only — otherwise
the user is penalised for *our* catalogue's gap), T-033 (the unmapped requirements are reported
beside the gaps, never inside them), T-035 (the gate's coverage check is `matched + missing +
unmapped == every requirement`), and the quest's acceptance line.

**The manager's own measurement, which is not this task's problem:** a sweep of **~280 realistic CV
words** through the canonicaliser. The **core** stack resolves well (**83 of 89** typical terms, and
**17 of them only through the alias or normalised path** — the fuzzy matcher doing its job). A wider
sweep lands at **112 of 192**, with **80 unmapped** — and the most conspicuous gap is that
**Node.js has no row at all**, even though `express` and `nestjs` are there. The matcher behaved
correctly in every case: it reported them as unmapped rather than inventing a match. **The manager
wrote T-030c** so the catalogue's missing skills are a first-class piece of work rather than a
surprise inside T-032.

### 2026-11-13 · manager s-20261113-1600 — T-030c verification (the catalogue's missing common skills) — **accepted**

T-030c came back at `review` (worker `s-20261113-1350`). **Verdict: accepted.**

`pytest -q tests/catalog` → **19 passed** · `pytest -q tests/matching` → **21 passed** · ruff clean,
100 files · the whole ai suite **174 passed, 2 skipped** · the api suite **73 passed** · the web suite
**32 passed**.

**The manager re-ran the same sweep that found the gap:** **177 of 196 resolve (90 %)** — it was
**112 of 192 (58 %)** before this task. The 19 that still miss are the 16 **pinned** deliberate
misses, two *phrases* that are not separate skills ("Next.js SSR", "Django REST"), and
**`python 3.11`** — the **T-031 rework**, still open and expected.

**The catalogue:** **350 rows** (was 289), 203 with a course, 31 with a certification, 196 with
prerequisites, **349 of 350** with two or more aliases, `importance` 0.2–0.95 across 16 distinct
values. The consistency holds, checked **in SQL**: **0** dangling prerequisites, **0** ambiguous
aliases, **0** cycles. The priority rows are all there with real aliases and real courses —
`nodejs` (node, node.js, node js, node 18, node 20, nodejs 20 · prereq javascript), `dotnet`,
`oracle-database`, `rabbitmq`, `airbyte`, `jira`, `pydantic`, `alembic`, `sqlalchemy`.

**The links:** `scripts/check_catalog_urls.py` → **212 distinct URLs, 0 dead, 0 unreachable, exit 0**
(204 × 200, 7 bot walls, 1 TryHackMe rate limit). **The seed** is still idempotent — the
fingerprint, `updated_at` included, does not move.

**The two changed test assertions, and the manager's judgement:** `nodejs` is unmapped → now it is
a skill, so the assertion changed and the never-invent promise was kept with `COBOL`; and `dotnet`
joined the pinned no-certification list beside `csharp` (Microsoft retired the developer exams).
Both are a true statement going stale — the matcher's code was not touched. **Accepted.**

**Two manager decisions, now settled:**

- **The ceiling.** The catalogue sat at exactly **350** — the upper bound T-030's acceptance test
  asserted — so the next batch of skills would have failed a test for no good reason. **The manager
  raised the bound to 450** and corrected `docs/DATA_MODEL.md`, which still said "~300 skills" (now
  ~350). A ceiling that exists to catch a runaway seed should not also stop the product from
  learning a new word.
- **No padding.** The 16 deliberate misses are pinned **with a reason each**, and the test asserts
  the unresolved set **equals** the pinned set — an undocumented miss fails, and a pinned miss that
  starts resolving fails too (the reason would be stale). "We chose not to" is visible instead of
  accidental.

**Accepted.** The catalogue now covers the words a CV actually uses.

### 2026-11-14 · manager s-20261113-1700 — T-031 verification, the rework (the dotted version) — **accepted**

T-031 came back at `review` after the manager's rework (worker `s-20261113-0956`). **Verdict:
accepted.**

`pytest -q tests/matching` → **25 passed** · ruff clean, 100 files · the whole ai suite **179
passed, 1 skipped** · the api suite **73 passed**.

**The fix is one line and it is the right one:** `_key()` is now `normalise(fold_version(text))` —
the trailing version is folded from the **raw** text, before the punctuation is flattened, so "3.11"
stays one token and is removed whole. The diff touches **only** `canonicalise.py` and the one test
file — the matcher, the models, the four-bucket partition, the artefact and the no-model-call
guarantee are untouched.

**The manager's two lines, before and after:** `_key("python 3")` was `python` and stays `python`;
`_key("python 3.11")` was `python 3` ✗ and is now **`python`** ✓. The free text and the
catalogue's own alias **meet on the same key** — which is the whole proof.

**Every item of the fix list, re-run by the manager:** the dotted versions all fold (`python 3.11`,
`python 3.9`, `django 4.2`, `spring boot 2.7`, `kubernetes 1.29`, `go 1.21`, `rust 1.75`,
`terraform 1.5`) · the same-key proof holds · the four required tests exist · **the narrow fold did
not move** (`s3 → s3`, `ec2 → ec2`, `oauth2 → oauth2`, `k8s → kubernetes`, `c++ → cpp`) · the
research note is corrected and now records the defect that caused it.

**The manager re-measured both sweeps:** the **name+version** sweep is now **25 of 25** (before the
rework, 15 of 34 realistic strings failed) and the **CV-word** sweep is **178 of 196 (91 %)** — 177
after T-030c and 112 of 192 (58 %) before that. The 18 that still miss are the **16 pinned
deliberate misses** and two *phrases* that are not separate skills ("Next.js SSR", "Django REST").

**One thing the manager had to fix in the briefs, and it matters.** The worker reported that *the
pipeline does not call the matcher yet* — `services/pipeline.py` still stops after the requirements
artefact, and that file was outside this task's list. Nothing would have produced a match table, a
score or a report end to end. **The manager gave the wiring to T-033** (the task that makes the
report): `services/pipeline.py` is now in its file list, and it must call the matcher, then the
scorer, then the report builder — with an end-to-end check against the running stack.

**Accepted.** The canonicaliser folds what it claims to fold, and the match table is ready for the
score.

### 2026-11-14 · manager s-20261114-1200 — T-032 verification (the score) — **accepted**

T-032 came back at `review` (worker `s-20261114-0952`). **Verdict: accepted.**

`pytest -q tests/scoring` → **16 passed, 1 skipped** · ruff clean, 105 files · the whole ai suite
**194 passed, 3 skipped** · the api suite **73 passed**.

**The manager's own arithmetic check** — the one the brief did not ask for: the manager **parsed
the formula out of `docs/PLAN.md` at run time** (not out of the code), recomputed ten cases by hand
and compared them with the scorer. **They agree on every one**: everything perfect (100.0 strong) ·
one required missing (72.5 moderate) · no required skills (85.0 strong) · no nice-to-haves (100.0
strong) · a missing required cert (90.0 **moderate**) · one year short (90.0 strong) · one level
under (90.0 strong) · over-qualified (100.0 strong, unchanged) · both short (80.0 strong). The six
factors, the five-run determinism, the four edge cases, the single rounding and the no-model-call
guarantee were all re-run too.

**The doc check, run both ways:** the image ships `app/` and `tests/`, not `docs/` (the build
context is `apps/ai`), so the test skips there — **the manager copied the real `docs/PLAN.md` into
the container and ran it: it passes.** The check is real; it just cannot see the doc from inside
the image. **T-043's CI gate will have to run from a checkout** for it to be live there.

**The three things the worker raised, and the manager's decisions:**

1. **The band — the manager's brief was wrong and the worker was right.** The brief said a missing
   required certification takes the band to `weak`; `PLAN.md` §5 says a missing required cert
   **caps** the band at `moderate` (it removes `strong` and costs 10 points, but cannot turn a 90
   into a `weak`). The worker followed the **document**, corrected the brief's line in place, and
   recorded the discrepancy instead of quietly changing the code. **Accepted** — the tests assert
   both halves.
2. **`importance` is not in the score — the document wins, and the manager fixed the stale claims.**
   §5 has no importance term, so the scorer does not read it; inventing a weight would make the
   score disagree with the documented formula. But that left **three files claiming the opposite**
   (the catalogue's docstring, T-030's brief, `docs/DATA_MODEL.md`) and a column with no consumer.
   **The manager corrected all three** — and found the consumer in the contract: **`docs/API.md` §4
   already shows `importance` on every `missing` entry.** So `importance` **orders the report**, it
   does not enter the arithmetic, and **T-033's brief now requires** the gaps to carry it and to be
   ordered by it.
3. **`seniority_delta` had no producer** — the scorer takes it as an input, so the score would have
   shipped with a permanently-zero term. **The manager gave it to T-033**: a small **committed
   title ladder in code** (intern → junior → mid → senior → staff → lead → principal → head →
   director), the delta being the JD's level minus the candidate's, clamped, and **0** when either
   side states no title. A table, not a model call — the report has to be able to say *why*.

**Accepted.** The score is code, it is the documented formula, and the factors explain it.

### 2026-11-14 · manager s-20261114-1700 — T-033 verification, the rework (a report from nothing) — **accepted**

T-033 came back at `review` after the manager's rework (worker `s-20261114-1129`). **Verdict:
accepted** — with **two manager fixes** that went in alongside it.

`pytest -q tests/scoring tests/analysis` → **39 passed, 1 skipped** · `pytest -q tests/queue` →
**24 passed, three runs in a row with the live worker running** · the whole ai suite **219 passed,
2 skipped** · the api suite **73 passed** · ruff clean, 114 files.

**The three live states (the manager's own end-to-end through the api):**

| the state | the result |
|---|---|
| the catalogue seeded (350 rows) | the job **done**, **1** `analyses` row, `/result` → **200** |
| the catalogue **empty** | the job **failed** — *"The skill catalogue is empty; the analysis cannot run."* — **0** rows, `/result` → **409** |
| a JD the catalogue cannot resolve | the job **failed** — *"This job's requirements could not be matched against the skill catalogue."* — **0** rows |

**The false "strong match" cannot happen any more.** The empty catalogue fails the job; a JD whose
every requirement is unmappable fails the job; both with a fixed sentence and **no** report row.
A JD that names *no* requirements still scores (coverage 1.0 — the documented rule), and one with
*some* resolvable requirements still scores.

### Two manager fixes — the worker's own guard did not work

The worker added a third change (the processor writes `done`/`failed` only while the row is still
`running`) and reported it as fixing a flake. **The manager measured that it does not work**, and
fixed it properly:

1. **The guard read a stale row.** `db.get()` returns the session's identity-mapped instance and
   the session is built with **`expire_on_commit=False`** — so the row in hand is the one loaded at
   claim time, never the one in the table. The manager proved it with a probe: session A reads the
   job, another session writes `failed`, and session A still reads `running`. The guard cannot see
   the race it was written for.
   **Manager fix:** the terminal write is now one conditional statement — `UPDATE jobs SET … WHERE
   id = :id AND status = 'running'` — so the **database** decides. A test proves it: with the
   stale-read guard the new test **fails** (`assert 'done' == 'queued'`); with the conditional
   write it passes.
2. **The unit test was racing the live stack.** The sweeper test called the sweeper, which
   **enqueues** the job into the **live** arq queue — the running worker picked it up, ran the real
   pipeline and overwrote the sweeper's error. **Measured: 3 of 5 runs failed with the worker up,
   0 of 10 with it stopped.** The flake is pre-existing, but a test that fails half the time makes
   the whole suite untrustworthy.
   **Manager fix:** the sweeper's enqueue is injectable (`sweep_expired_leases(*, enqueue=…)`) and
   the test injects a recorder that touches no live queue. The suite is now **green with the stack
   up**.

**Accepted.** T-033 is done: the gaps, the certifications, the report row and the wiring.

### 2026-11-15 · manager s-20261115-1000 — T-034 verification (the learning plan) — **accepted**

T-034 came back at `review` (worker `s-20261114-1314`). **Verdict: accepted.**

`pytest -q tests/analysis` → **32 passed** · the whole ai suite **231 passed, 2 skipped** · the api
suite **73 passed** · the web suite **32 passed** · ruff clean, 116 files.

**The manager's live end-to-end** (Kubernetes + Terraform + Rust gaps): the job **done**, and the
plan came out **kubernetes (prereqs `["docker"]`, 40 h, free) → rust (20 h) → terraform (15 h,
free)** — the order by importance, the canonical name breaking the tie, each gap carrying its
catalogue course with the provider, the hours and the price. The **row's `learning_plan` and the
payload's are byte-identical** after normalisation.

**The plan is code:** `app/analysis/plan.py` imports nothing but the match table and the stdlib, and
the test asserts the `llm_calls` count does not move while planning. The courses come from the
catalogue (the test compares the name, the provider and the URL with the catalogue row); the order
is Kahn's algorithm over the catalogue's `prereqs` restricted to the planned skills, and a
prerequisite **outside** the plan is still listed on the step; `est_hours` is the **exact sum** of
the gap's course hours; a step is `free` only when **every** course on it is free; five runs give
one identical JSON.

**And the long tail, verified live against the real catalogue:** a JD asking for **Dart** (a
catalogue row with no course) produced `step 1: dart, est_hours=0, free=False` and **0 courses** —
the gap is the fact, the courses are the help, and where there are none, there are none.

**The brief's own line that needs rewording (the manager's error, corrected).** The brief said
*"every missing skill with a catalogue entry maps to at least one course"*, and the worker marked it
done because the test asserts a course per step. The test proves the **planner** does that — with a
synthetic catalogue where every entry has a course. **The real catalogue has 147 rows with no
course** (the long tail below importance 0.6 — T-030b's stated priority; the importance ≥ 0.6 set
is at 100 %). So the acceptance line was a statement about the **data**, and the data does not meet
it for the tail — the planner is not at fault. **The manager corrected the line and the quest's
acceptance.**

**Two things the worker flagged, and the manager's position:** `total_hours` / `total_cost_usd` are
computed but not in the payload (`API.md` §4 has no totals field and the contract is fixed — so
they stay a property of the plan object, and the gap courses carry the prices); and the plan lists
nice-to-have gaps after required ones with no `required` flag in the contract's entry, so **the
order is the only signal** — **T-035's gate** should check the order is the required-first one.

**Accepted.** The plan is code, the courses are the catalogue's, and the plan and the gaps agree.

### 2026-11-15 · manager s-20261115-1600 — T-035 verification (the self-check gate) — **accepted** — **Q3 closed**

T-035 came back at `review` (worker `s-20261115-1234`). **Verdict: accepted**, with one product
decision recorded and one requirement handed to Q4.

`pytest -q tests/evaluation` → **31 passed** (the manager read every test's name against the
brief's list) · the whole ai suite **262 passed, 2 skipped** · the api suite **73 passed** · ruff
clean, 124 files.

**The six checks** are `schema`, `evidence`, `coverage`, `arithmetic`, `catalogue`, `freshness` —
the contract's names, in the contract's order, and **stable** (the test asserts the tuple). Each is
tested by a report violating only that one, and a deliberately corrupted report (a gap with no
evidence **and** a score that does not match its factors) is caught by **two** checks. The repair
happens **exactly once** and only drops courses/certs the catalogue does not carry — it never
rewrites a number and never invents evidence. The gate **never loops**, and two tests plant a
marker and assert the report's content never reaches the gate's output or a log line. The critic
runs only when the checks pass and only when a judge model is configured, sees the numbers and
names and **never** the evidence text, and can only turn an `accept` into a `reject`; the test
asserts the judge is a **different model** from the generator.

**The manager's live gate, two states:**

| the CV's certification | the result |
|---|---|
| "…obtained in 2023." | the job **done**, `low_confidence=false`, `failed_checks=[]` |
| "…" (no date) | the job **done**, `low_confidence=true`, `failed_checks=["freshness"]` |

**And the rule that matters most: the report still ships.** A failed check is not a blocked user —
the job ends `done`, the row and the payload carry the same doubt, and `failed_checks` says which.
The payload's top level is still the contract's **16 keys** (the manager counted them live); the
two additive keys (`requirement`, `held_evidence`) live inside the entries.

### The product decision: the freshness rule fires often, and that is now written down

The worker flagged it exactly as it should: *"the **freshness** rule will fire on most CVs
(certifications rarely carry a date) … the rule needs a manager decision."*

**The manager's decision: the contract stands.** Three documents say it — `ARCHITECTURE.md` §7,
`PLAN.md` and the brief — and the worker implemented it faithfully and raised the concern rather
than quietly softening it. The badge is **specific** (`failed_checks` names `freshness`), the
payload carries the CV's own span for the certification, and a rule that fires on 80 % of reports
is a product decision to change **in the docs**, not a quiet code change. **The manager recorded
the trade-off in `docs/ARCHITECTURE.md` §7**, where the rule lives.

**And the half that makes the badge useful:** the manager handed **Q4's report page (T-040)** the
requirement to **show the certification's date status** — the entry carries the CV's span, so the
page can show *"held ✓ (no date in your CV)"*. A badge the user cannot act on is noise; a badge
that says what is uncertain is information.

**Q3 is complete.** T-030 … T-035, every task verified by the manager.

### 2026-11-16 · manager s-20261116-2358 — T-046 verification ("New JD") — **accepted** — **Q4 closed**

T-046 came back at `review` (worker `s-20261116-1240`). **Verdict: accepted** — and the manager
drove the whole journey **through the real UI** in a browser, then read the request bodies out of
the network log.

**The brief's own promise, proved:** *"the user has a resume and one JD … then they think of another
job — and they do **not** want to upload the resume again."*

| what | how it was proved |
|---|---|
| **one upload, two analyses** | the network log shows **both** `POST /api/v1/jobs` bodies carrying the **same** `document_id` (`a4d921ba-…`) with different `jd_text`, and **exactly one** `POST /api/v1/documents` in the whole session; `document_count` stayed **1** |
| **the button is at the top** | the screenshot of the report page: **New JD** in the top action bar, left of the download links |
| **the wizard's own field** | the panel renders the same `JdField` component — the same **20 000** cap, the same "Paste text / Upload file" modes, the same `id="jd-text"` |
| **the report view replaces itself** | job 2's report: **43.8 / 100 · Weak fit** (1 matched, 4 gaps, 5 extra) after job 1's **85.0 / 100 · Strong fit** |
| **the list** | both rows, newest first, each with its score, band and time; the current row carries `aria-current="true"`; clicking the older row re-opens **that** report (the route and the score both change) |
| **a running job** | the row showed *Analysis 9c8a2691 · in progress* with **35%** while the page streamed it |
| **a failed job** | the worker's session produced none, so the manager made one: the list carried the **fixed sentence** — *"The model cited evidence that is not in the document."* — never a stack trace |
| **the heartbeat** | the api's log: `POST /api/v1/session/heartbeat → 200` with **no user activity at all** — a pure keep-alive tick, so a reader is not swept out (AD-014) |
| **ending the session** | `DELETE /api/v1/session` → `{"deleted":true,"documents_deleted":1}`; `GET /api/v1/jobs` → **404**; the database: **sessions 0, documents 0, jobs 0**; the session's uploads **folder gone** |

The worker's own E2E script was re-run **unchanged** and reproduced its numbers exactly
(job 1 **85.0 / strong**, job 2 **43.8 / weak**, the list newest first, job 1 re-openable → 200).

**Suites:** web **lint 0 / typecheck 0 / test 0 (74) / build 0** · api **82 passed** · ai **288
passed, 2 skipped** · ruff clean in both.

**The manager fixed the contract doc** (the worker flagged it): `docs/API.md` did not show
`GET /api/v1/jobs` **at all** (a gap from T-029/T-040), nor the new `document_id` on
`GET /api/v1/jobs/{id}`, nor the new `error` on either list — §1 and §2 now do. Two loose ends went
to the backlog: the **generated api types are stale**, and the list shows its **empty state when
the request fails**, not only when the session is really empty. The **quest's acceptance line** was
also wrong (it still said the prod `up -d` migrates the database, which T-045 decided against) —
corrected to the release step.

**T-046 is done and Q4 is closed.** **T-044** (the live search) stays optional and parked.

### 2026-11-16 · manager s-20261116-2330 — T-045b verification (the four sharp edges) — **accepted**

T-045b came back at `review` twice: the worker fixed three edges, and the manager's first pass
found a **fourth** (its own). The rework fixed that one. **Verdict: accepted** — all four are
verified, the last one from **wiped volumes** and **provoked failure paths**.

| edge | how it was verified |
|---|---|
| **the dev overlay's postgres probe is TCP** | `docker compose config` -> `pg_isready -h 127.0.0.1 -U gapfinder -d gapfinder`; the dev stack came up on fresh volumes with it |
| **the web image takes `NEXT_PUBLIC_API_URL` as a build arg** | the **built bundle** was inspected, not the Dockerfile: with the arg the JS reads `…(t.internalUrl??"https://gap.example.com"??"http://localhost:8000")` — the remote origin **first**; without it the same-machine fallback is unchanged |
| **the pre-flight refuses a key without a model** | refused the manager's own accidental env file, naming all four missing variables, with the consequence ("the job then fails at its first model call"), **exit 1**, nothing started; a complete env file passes |
| **`dev.ps1` migrates and seeds** (the manager's finding) | `docker compose down -v` -> `./scripts/dev.ps1` -> `0002 (head)` / `0006 (head)` / `skill_catalog: 350 rows` / six healthy / **exit 0**; 15 tables, a session **201**, and a **byte-identical catalogue fingerprint** on a second run (idempotent) |

**The guards were provoked, not assumed.** The seed patched to report `0 rows` ->
*"the catalogue is empty after seeding - every analysis would report a false 'strong match'"*,
exit 1, and the log never reached *"start the stack"*. The seed patched to raise -> *"the catalogue
seed failed"* with the traceback, exit 1, same. The manager's temporary patches were reverted with
`git checkout --`; the tree is clean.

**Suites:** ai **287 passed, 2 skipped** · api **80 passed** · ruff clean in both · web
**lint / typecheck / test (56) / build all 0**. **T-045b is done.**

### 2026-11-16 · manager s-20261116-2200 — T-045 verification (the prod overlay, the release, the runbook) — **accepted**

T-045 came back at `review` (worker `s-20261116-1001`). **Verdict: accepted** — and the manager ran
the whole deployment **twice**, from **fresh volumes**, on a second compose project.

`docker compose -f docker-compose.prod.yml config` → six services · the **same images and contexts**
as dev (the worker runs **the ai image** — one build, two services) · the data lands **outside the
repository** · only the **web and api** ports are published (postgres, redis and **ai stay
unpublished**) · **no container migrates on boot**.

- **The release, from fresh volumes**: pre-flight → build → postgres+redis (**"postgres accepts
  connections (TCP)"**) → api **0002 (head)** → ai **0006 (head)** → **the catalogue seeded twice:
  "skill_catalog: 350 rows (stable across two runs)"** → the six services healthy → **exit 0**.
- **The live deployment** (`verify_deploy.ps1 -Live -Job`) → **21 passed, 0 failed**: the web origin
  serves the app **and** `/api/v1/health`, **the session cookie comes back on the web origin**
  (host-only, `AD-010`), a document uploads through the API origin and **lands under the host data
  dir**, a job is accepted, the analysis reaches a terminal state, and **the report comes back with
  a score and a band** (`200 score=100.0 band=strong`).
- **The backup and restore proof** (`-BackupProof`) → **15 passed, 0 failed**: the backup writes
  **the database, the files and a manifest**, the dump is verified with `pg_restore --list`, the
  restore goes into a **scratch database** (`skill_catalog=350 rows`), **the documents and artefacts
  restore too** (`uploads=2 artifacts=5`), and **the second restore is refused** (`exit=1`).
- **The dev stack still works**: `./scripts/dev.ps1` → exit 0, six services up. **CI is
  unaffected**: `docker compose --env-file .env.example config` still resolves
  `POSTGRES_PASSWORD: gapfinder` (the empty example falls through compose's `:-`).
- `docs/RUNBOOK.md` has the nine sections and names the failure modes we know: the empty
  catalogue's false "strong match", the stuck job, the session's hard ceiling, "interrupted twice",
  the stale-certification badge. `.env.example` now has the production block and an **empty**
  `POSTGRES_PASSWORD` — no working secret in the repo.

**Two failure paths the manager observed by accident, and they worked.** The first release attempt
died at the api migration with `password authentication failed` (the manager had rotated the password
while the volume kept the old one) and printed **"release failed: the api migration failed. Nothing
was started; fix it and re-run."** — exit 1, nothing started.

**T-045b** is written for the three sharp edges that remain: the **dev** overlay's socket-based
postgres probe (the prod one was fixed to TCP — the entrypoint's temporary init server listens on
the socket only, so the probe lies on a new machine's first `up`); the **web image's
`NEXT_PUBLIC_API_URL`** being inlined at build time (correct on the app's own host, wrong for a
remote server); and the **pre-flight** not noticing an env file that leaves the model names unset
(the manager hit that by accident: the bare default was rejected by the gateway and the first
analysis failed with an auth error).

### 2026-11-16 · manager s-20261116-1800 — T-043b verification (the two defects) — **accepted**

T-043b came back at `review` (worker `s-20261116-1001`). **Verdict: accepted** — both defects are
fixed, the fix's cost is **exactly** what the worker said it was, and the baseline did not move.

`pytest -q tests/golden` (no key) → **15 passed**, the six metrics still **1.000**, **verdict: PASS** ·
the **ai suite with the keys blanked** → **281 passed, 8 skipped** (277 before, +4 tests) · the api
suite **80 passed** · ruff clean, 128 files.

- **Defect 1, reproduced**: a repeated requirement → `requirement_count = 2` and the check now reports
  **no `coverage`** — the false badge is gone. **And it still catches a real loss**: a row dropped
  from the report → the check **still fails**.
- **Defect 2, reproduced**: `"OWASP Top 10"` → **`owasp-top-10`**, and every spelling lands on the
  same key (`owasp top`).
- **The narrow promises hold**: `c++ → cpp`, `s3 → s3`, `ec2 → ec2`, `k8s → kubernetes`,
  `oauth2 → oauth2`, `python 3.11 → python`, `postgresql 16 → postgresql`, `node 18 → nodejs`.
- **The fix's cost, measured by the manager**: **exactly two** canonicals change key —
  `owasp-top-10` ('owasp top 10' → 'owasp top') and `route-53` ('route 53' → 'route') — and
  **every canonical still resolves to itself** and **every alias still resolves to its own skill**.
  The canonicaliser still builds over all **350 rows** with no collision, and a future collision is
  refused loudly by `CatalogueError` rather than silently mismatched.
- **The baseline did not move** (`golden-v1`, 22 pairs, every metric 1.000 — **not in the diff**);
  the dataset's **label** moved with the fix (`pair-04`: `["coverage"] → []`).
- The worker reused **pair-04** (which already *is* the repeated-requirement pair) instead of adding
  a twenty-third pair — which keeps `baseline.json` untouched, and the doubled denominator's effect
  on the **score** is pinned by a new test: three required rows, two matched,
  `required_coverage == 2/3`, `evaluate == []`.
- `docs/EVAL.md` §6 is now **"Defects the dataset found (fixed in T-043b)"** — the record is kept,
  because it is the best argument for the gate: **neither defect was reachable from the unit tests
  that already existed.**
- Nothing out of scope was touched: `apps/ai/app/scoring/**` and `apps/ai/app/catalog/data.py` are
  **not in the diff**.

### 2026-11-16 · manager s-20261116-1600 — T-043 verification (the golden dataset + CI) — **accepted**

T-043 came back at `review` (worker `s-20261116-0917`). **Verdict: accepted** — and the dataset did
its job: it **found two real product defects** in the deterministic surface, which the manager
verified independently.

`pytest -q tests/golden` (no key) → **15 passed** with the six metrics printed ·
`match_recall 1.000 · match_precision 1.000 · citation_correctness 1.000 · label_agreement 1.000 ·
checks_agreement 1.000 · score_stability 1.000` · **verdict: PASS** · the **ai suite with the keys
blanked** (the CI's condition) → **277 passed, 8 skipped** (the live provider tests skip loudly) ·
the api suite **80 passed** · the web **56 passed** with lint/typecheck/build exit 0 ·
`scripts/eval_runner.py --in-image` → the same report, **exit 0**.

- **The dataset is 22 pairs** with the hard edges: the happy path, a half-match, a held cert, a
  **duplicate requirement**, an **unknown JD skill**, a **JD with no requirements**, a **CV with no
  skills**, alias-only, version-normalised, junior-vs-senior, over-qualified, a missing required
  cert, a preferred cert, a **stale cert**, a **cert not in the catalogue**, QA, a **profile-side
  unmapped**. Every pair states its edge, and the gate **refuses** a pair without labels.
- **The offline proof**: the gate patches `socket.connect`, `connect_ex`, `create_connection`,
  `getaddrinfo` **and** `call_model` to raise, then runs green.
- **The baseline is a floor**: a stricter baseline, a broken extraction and a shrunken dataset all
  fail the gate by name — and the inverse is pinned too (a **lowered** baseline still passes, which
  is exactly why the docs say a baseline is a decision, not a number to bump).
- **CI is free**: `.env` comes from `.env.example`, a step **fails the build if any `secrets.`
  reference appears**, another **asserts no key reached the ai container**, and the toolchain matches
  the repo's pins (`pnpm@11.3.0`, node 24).
- **GitHub Actions itself was not executed** (no runner here); the `python` job's steps were run
  verbatim against a fresh clone. The worker says which half was which; the manager says the same.

### The two defects the dataset found — the manager reproduced both

The worker did **not** fix them (the gate measures the product; it does not change it) — it
**recorded the current verdict** in the dataset and reported them. **T-043b** is written for them.

1. **The coverage check vs a repeated requirement.** The scorer counts a repeated requirement twice
   **on purpose**; the **gate's** check compares the **de-duplicated** sets against the row count —
   so a JD that repeats a requirement fails the check. The manager reproduced it (`requirement_count
   = 2`, the check says `coverage`). The consequence is a **false `low_confidence` badge** on a good
   report.
2. **`OWASP Top 10` does not resolve.** `"OWASP Top 10"` → **unmapped**, while `"OWASP"` and
   `"OWASP Top Ten"` resolve to `owasp-top-10`. The fold runs on the **raw** text (T-031's rework),
   so the *spaced* spelling folds ("owasp top 10" → "owasp top") while the *hyphenated* canonical
   does not — **the two forms land on different keys**.

### 2026-11-16 · manager s-20261116-1300 — T-042 verification (the `/ops` page) — **accepted**

T-042 came back at `review` (worker `s-20261116-0902`). **Verdict: accepted** — the numbers are
right, the page is right, and the manager checked both against the ledger **by hand**.

`pnpm test` → **56 passed** · lint / typecheck / build → all exit 0 (the route table lists
**`○ /ops`**) · the api suite **80 passed** · the ai suite **267 passed, 3 skipped** · ruff clean on
both.

- **The aggregate against the ledger**: the manager ran the **same SQL by hand** — 119 calls,
  11 362 in, 20 125 out, 28 failures, mean 3195 ms, p50 0, p95 21 712, cost 0 — and the endpoint
  said **exactly the same numbers**.
- **The cost is honest**: `cost_known: false` and the page says **"unknown (no price table)"** — it
  never claims "$0.00 spent" (the price table is still `0`; that is the user's call).
- **The latencies** come from `percentile_cont` in Postgres, not a client-side guess:
  `extract_profile` shows mean **20 717 ms**, p50 **18 936 ms**, p95 **36 411 ms**.
- **The two tables render** — the manager has a **screenshot** of the whole page: the per-model rows
  (with the failure rate, the p50/p95 and the job chips) and the per-step rows.
- **The drill-down** works through the relay (the job's status, its score 81.7 and band, its 3
  calls, its task, its 4 artefacts); a **purged** job's drill-down → **404**.
- **The Lighthouse audit**: accessibility **1.00**, best-practices **1.00**, SEO **1.00**, **zero
  violations**.
- **"Local" means local**: the served HTML carries **`<meta name="robots" content="noindex,
  nofollow"/>`** and **no page links to `/ops`**. It is a convention, not a security boundary —
  v1 has **no auth anywhere in the api**.

**Two things the worker flagged, and the manager's position.** (1) The **dev ledger is noisy** — the
test suites leave `fake-*` rows behind, so the local page lists them; the manager checked the failed
`deepseek` rows and they are the live chain tests' `EvidenceError`s, not a product problem. A
fixture cleanup is a sensible follow-up, not this task's work. (2) **`/ops` is unlinked and
unindexed, not authenticated** — consistent with the rest of the product (it runs on the user's
machine), and the worker said so plainly instead of implying a protection it does not have.

**One thing the manager could not drive:** the accessibility tree this browser tool builds **does
not expose table cells or the buttons inside them**, so the manager could not click a job chip to
open the drill-down in the browser. Every other link of that path was verified (the relay's
response, the tested `drilldownView`, the component, and a screenshot showing the chips). The click
is three lines of `onClick`/`setOpenJob` — but the manager says plainly that it was not clicked.

### 2026-11-16 · manager s-20261116-1000 — T-041 verification (the download + "End session") — **accepted**

T-041 came back at `review` (worker `s-20261115-1628`). **Verdict: accepted** — and the manager's
own brief contained a **false claim**, which the worker caught and handled better than the manager
wrote it.

`pnpm test` → **48 passed** · lint / typecheck / build → all exit 0 · the api suite **76 passed** ·
ruff clean.

- The **Markdown** download: `text/markdown; charset=utf-8`, `filename="report.md"`, and the body
  renders the **whole** report — the score and the band, the created time, the models, the **six
  factors**, the matched with **both** quotes, every gap with its JD quote + its courses + its
  certifications, the excess, the certifications, the **learning plan**, the tips and the fit
  summary.
- The **JSON** download: `application/json`, `filename="report.json"`, parses to the **16 keys**,
  and the parsed body is **identical to the `/result` payload**.
- **In a real browser**: the manager clicked **"Download Markdown"** on the report page and the
  browser downloaded `report.md` (text/markdown, 2466 bytes) — and the file **is** the report.
- Another session's download → **404**; the file's em dash and curly quotes are **intact UTF-8**.
- **"End session"** asks first and says what goes — *"…every analysis and the report — permanently …
  **Download the report first if you want to keep it.**"* — and the purge is **total**: 1 job,
  1 analysis, 13 events, 1 task, 3 llm_calls and 4 artefact files before; **every one 0**, the
  folder gone, `/result` → 404 after.

### The manager's brief was wrong, and the worker did the right thing with it

The brief said **"`?format=json` returns Markdown today — a file that lies about its own type. Fix
it first."** That claim was **false**: the api has had the json branch since T-029, and the
manager's "live verification" fetched the **default** (`?format=md`, which correctly answers
Markdown) and read only half the function. The worker **checked, found the branch, and did not
"fix" working code** — it wrote the test that **pins the content type** and the body's equality with
the `/result` payload, so the worry is now covered and the report says plainly that the claimed
defect did not reproduce. **The manager has corrected the brief, the quest's notes and this board.**
The **real** gap was the Markdown renderer (raw JSON lists, no factors, certs, tips, fit or badge)
and that is fixed.

### 2026-11-13 · manager s-20261113-1800 — T-040 verification (the report page) — **rework**

T-040 came back at `review` (worker `s-20261115-1410`). **Verdict: rework** — the work is good and
every check in the brief passes, but the manager's own **accessibility audit** found three
regressions on the product's main page, and the first load logs an error in the browser console.

`pnpm test` → **46 passed** · `pnpm lint` / `pnpm typecheck` / `pnpm build` → all exit 0, and the
build's route table includes **`ƒ /analysis/[jobId]`** · the api suite **74 passed** · the ai suite
**262 passed, 3 skipped** · ruff clean on both.

**The manager drove the whole flow in a real browser:** upload → the JD → Next → the review step
says **"Ready to analyse."** and the **Analyse** button is enabled → the live progress (**35 %** and
the step list) → `/analysis/{job_id}` → the **four tabs**. The dead strings ("analysis is not wired
yet", "Analyse (coming soon)") are **gone**. The report payload came back **200** with the 16 keys,
the SSE goes straight to the API origin (the Next rewrite buffers streams), and the **resumability
is confirmed**: the full stream is `id: 1…13`, `Last-Event-ID: 3` → **`id: 4…13`**, and
`Last-Event-ID: 9` → **`id: 10…13`**.

### The two findings

1. **The report page fails the accessibility audit; the rest of the app passes it.** Lighthouse:
   the report page **0.91** with three violations (`definition-list`, `dlitem`, `heading-order`) —
   **the wizard scores 1.00 with zero violations**, so these are **new**. The causes are in the
   code: the factor rows put a `<p>` **inside** a `<dl>`'s `<div>` wrapper (the element's content
   model breaks), and the page goes **h1 → h3**, skipping a level. The fix list: no skipped heading
   level, valid `<dl>` markup, and **the Lighthouse audit on `/analysis/[jobId]` must show no
   violations** (the wizard's 1.00 is the baseline).
2. **The first load asks a session-scoped question before there is a session.** The console shows a
   **404** on `GET /api/v1/jobs` on every fresh load. The api is right — it answers 404 for every
   session-scoped route without a session — but the **web** asks anyway: the analyses list fires on
   mount, before the user has created a session. The list correctly shows *"No analyses yet."*, but
   **a first load must produce no console error**: the query has to be gated on the session
   existing. (The manager checked the api side: with a live session, `GET /api/v1/jobs` is **200
   `[]`** — only the *no session* case is noisy.)

**One observation, not a failure:** the report page has **no way back** to the session's analyses.
The browser's back button works and T-046 will put *"New JD"* at the top of the view, but a *"back
to the analyses"* link would close the loop — **say what you do about it in the report.**

**Everything else stands** — the view model, the typed client, the four tabs, the evidence popovers,
the date status, the badge, the resumable progress, the direct-to-origin SSE and the api's
score/band on the list are accepted as they are.

### 2026-11-13 · manager s-20261113-2100 — T-040 verification, the rework — **accepted**

T-040 came back at `review` after the manager's rework (worker `s-20261115-1547`). **Verdict:
accepted** — both findings are closed, verified in a real browser and by the audit that found them.

`pnpm test` → **47 passed** · lint / typecheck / build → all exit 0 · the api suite **74 passed** ·
the ai suite **262 passed, 3 skipped** · ruff clean on both.

- **The Lighthouse audit on the report page: accessibility 1.00, best-practices 1.00, SEO 1.00,
  ZERO violations** (it was 0.91 with three). The factor rows are a `<ul>`/`<li>` list now and each
  panel starts with an `<h2>`, so the page is h1 → h2 → h3.
- **The wizard still scores 1.00 / 1.00 / 1.00 with zero violations** — the baseline is intact.
- **A fresh tab's first load: no console errors and no `GET /api/v1/jobs` request at all.** The
  per-tab flag (`sessionStorage` + a change event) is set by the upload, by a successful report
  load and cleared by "End session"; the list query is enabled only when a session exists.
- The flow, again, from a fresh tab: upload → JD → Next → **"Ready to analyse."** → **Analyse** →
  the live progress → the report.
- **The analyses list shows "62.5 / 100 · moderate"** with the created time once the analysis
  finished, and it links to the report.
- **"Back to the analyses"** — the manager's observation — is there, navigates **client-side** (no
  reload, so the session survives) and lands on the populated list.
- The console is **clean** through the whole flow.

### 2026-11-15 · manager s-20261115-1700 — Q4's briefs written (seven files)

The user asked for Q4's briefs. **Seven files**, each with runnable `## Done when` checks, a
`files:` list a worker can respect, and the decisions frozen so they cannot be quietly chosen
otherwise.

| Task | What it delivers | Depends |
|---|---|---|
| **T-040** | The report page: the score, the band, the matched/missing/excess split, the **four tabs** (Gaps, Learning plan, Certifications, Resume tips & Fit) and the **evidence popovers** — plus the wizard's dead **Analyse** button and the live SSE progress. | T-023, T-035 |
| **T-041** | The download (**Markdown + JSON**) and **"End session"** on the report page. | T-040, T-012 |
| **T-042** | The `/ops` page: spend, latency and failures **per model and per step**, with a per-job drilldown. | T-020 |
| **T-043** | The **golden dataset** (≥ 20 labelled pairs), the **offline** pytest gate and **CI**. | T-035 |
| **T-044** | The live course/certification search — *optional*: the catalogue-only path must ship without it. | T-034 |
| **T-045** | The **prod compose overlay**, migrations as a **release step**, and the backup/restore **runbook**. | T-002 |
| **T-046** | **"New JD"**: the same resume against another job description, with the session's analyses list. | T-040 |

**What the manager found while writing them** (each one is now a line in a brief):

- **The download's `?format=json` returns Markdown** — a file that lies about its own type. Verified
  live: 200, `text/markdown`, a `report.json` filename. **T-041 fixes it first.**
- **The wizard's Analyse button is still disabled** and the review step still says *"analysis is not
  wired yet"*. Both strings are false now.
- **The session's analyses list has no score or band** (`JobSummary` carries only the id, the
  status, the step, the progress and the created time) — T-040 adds them, T-046 shows them.
- **There is no aggregate endpoint for `/ops`** — the ai service has the per-job view and a
  per-session usage, but nothing across the sessions. T-042 adds it.
- **The cost table is still `0`**, so `/ops` must show **tokens and calls** first and label the
  spend as unknown — a "$0.00 spent" page reads as "we spend nothing", which is a different and
  wrong claim.
- **The catalogue is data, not a migration**: `alembic downgrade base` destroys it, and an empty
  catalogue once produced a **false "strong match"**. So **T-045's release step must seed it.**
- **The freshness badge needs the date status on the page** (T-040) — the manager's requirement from
  T-035, now written into both briefs.
- **One host**: the session cookie is host-only (`AD-010`), so the prod overlay must route `/api/*`
  through a reverse proxy under the web app's host; a split-host deployment breaks the session
  silently.

### 2026-11-14 · manager s-20261114-1400 — T-033 verification (the gaps, the certs and the wiring) — **rework**

T-033 came back at `review` (worker `s-20261114-1057`). **Verdict: rework** — the implementation is
good and nearly everything passes, but the manager's own live run found a **false "strong match"**
the brief never asked about.

`pytest -q tests/analysis` → **18 passed** · ruff clean, 114 files · the whole ai suite **212
passed, 3 skipped** · the api suite **73 passed** · the migration at **0006 (head)**, `downgrade
base` → `upgrade head` both ways, and `\d analyses` is exactly `DATA_MODEL.md` §2's columns plus
the band CHECK and a UNIQUE on `job_id`.

**The manager's own live end-to-end:** session → upload → JD → job **done** in 13 gap-free events
(`parsed-text` → `extract_profile` → `extract_requirements` → **`match`** → **`score`** → `report` →
`done`) → **four artefacts** including the **match table** → one `analyses` row → the api's
`/result` returns the **16-key payload** and the row's payload is **identical** to it → the
api's `/download` returns **200 text/markdown** → the admin view shows the analysis **summary**
only (id, score, band, created_at — not the payload) → **3** model calls (profile, requirements,
**narrative**) → the **leak sweep: 0 hits** for the CV's and the JD's text in any row (the evidence
lives in `payload` only). The score: **62.5, moderate**, with the gaps ordered by importance
(kubernetes 0.9, rust 0.75), each carrying the JD's span, and the narrative consistent with the
numbers.

### The defect: a report computed from nothing says "strong"

**What the manager did:** the brief's own `## Done when` says *"downgrade base → upgrade head"*. The
manager ran it. **`downgrade base` drops the `skill_catalog` table and the seed is a separate
script**, so the catalogue came back **empty** (350 rows → 0).

The end-to-end against that empty catalogue produced a job that finished `done` with:

```
score 90.0   band "strong"   matched: []   missing: []   excess: []
fit_summary: "This is a strong match … Python, PostgreSQL, Kubernetes, and Rust are listed as
              unmapped requirements, so their relevance remains a question rather than a confirmed gap."
```

Every requirement was unmapped, the denominator was empty, the coverage was 1.0 by the documented
rule, the gate was 1.0 (no required certs to miss) and the experience fit was 1.0 — so **90 points
and "strong"** for a job the system evaluated **not at all**. **A user would believe that.** It is
the worst failure this product can have.

**Nothing is wrong with the worker's code** — with the catalogue seeded, the manager's very next
run produced 62.5 / moderate with the right gaps, evidence and order. The defect is that **the
pipeline has no defence against a catalogue it cannot use**.

### The fix list (in the task file)

1. **The pipeline refuses an empty catalogue** — the job fails with a fixed operational message and
   **no report is written**. A deployment fault must never become a report.
2. **The scorer refuses a vacuous coverage** — if the JD named at least one requirement and
   **none** could be resolved, the score is not computable: the scorer **raises** and the job fails
   with a fixed, user-safe sentence. A JD that names **no** requirements still scores (coverage 1.0
   — the documented rule); a JD with **some** resolvable requirements still scores.
3. **The band is never `strong` when nothing was evaluated** — a direct test.
4. Everything else stands — the report builder, the certifications, the narrative and its fallback,
   the title ladder, the store, the migration, the wiring and the endpoints are accepted as they are.

### The brief's own line that was wrong (the manager's error, corrected)

The brief said *"`certs_required` and `certs_missing` are **disjoint**"*. The contract's own example
(`docs/API.md` §4) puts a `held: false` entry **inside** `certs_required`, so the lists cannot be
disjoint by name. The worker followed the contract and enforced the meaningful invariant instead —
every named cert is in `certs_required`, `certs_missing` is exactly the not-held subset, and no
entry is both held and missing. **Accepted — the brief was wrong, the contract wins.**

### A trap in the brief itself, now recorded

*"downgrade base → upgrade head"* **destroys the seeded catalogue**, and nothing re-seeds it. A
worker following the brief lands on an empty catalogue — and, before the guards above, on a false
"strong match". The manager corrected the line to say so; the **seed belongs to the deploy routine**
(T-045).

### 2026-11-17 · manager s-20261117-0830 — T-051: the stale worker image (the diagnosis and the unblock)

**The user's analysis was failing, and the cause was ours — but not where anyone was looking.** The
job died with *"The model cited evidence that is not in the document."* and the manager's diagnosis
took a full reproduction, because the evidence was **deleted with the session** (the purge takes the
row, the events, the artefacts and the ledger rows).

**The proof, in four facts:**

| | worker container | ai container | the repository |
|---|---|---|---|
| `PROFILE_PROMPT_VERSION` | **p1** | p2 | p2 |
| `resolve_years` | **absent** | present | present |
| `exclusion_warning` | **absent** | present | present |
| `chains/support.py` sha256 | `245acb50…` | `b8dbbbf5…` | — |

The **worker** — the process that actually runs the analysis — carried the code from **before**
T-047/T-050; the `ai` container carried the fixes. Same compose project, same `apps/ai` context, two
versions of the code. `docker compose images` showed the worker on an untagged `<none>` image, and
**`docker compose up -d --dry-run` said *"Container gap-finder-worker-1 Running"*** — compose keys a
`build:` service on the image **name**, not on its content, so a rebuild never replaces the
container.

**The old code's failure mode, reproduced inside the worker container** with the user's own PDF:
**seven** items rejected — every one of them a correct quote that the PDF's text layer had split
across lines (*"Web Spiders — Kolkata Application Developer"*), because the old locator matched
**exactly** and the old `profile.py` built the profile with list comprehensions, so the **first**
rejected item killed the whole analysis. The same document, in the `ai` container, with the current
code: **17 skills, 5 roles, 2 education entries, years 5.0, no exclusions**.

**The unblock:** `docker compose build worker` + `docker compose up -d --force-recreate worker` →
the worker's fingerprint becomes `p2 True True` and **the user's PDF analyses end to end**
(`extract_profile` → `extract_requirements` → `done`, **3 m 05 s**, **score 63.0, band moderate**, a
3 565-byte payload). Before the fix the same document failed twice.

**The guards (T-051, at review):**
- **`scripts/check-drift.ps1`** — hashes the repository's source, the **running container's** source
  and the **image's** source, and fails when they differ; it also fails when the `ai` and the
  `worker` (one build context) carry different code. The negative test: a probe file in
  `apps/ai/app` → **exit 1**; the file removed → **exit 0**.
- **`scripts/dev.ps1`** — the application services are now recreated explicitly (`--force-recreate`),
  postgres and redis are not, and the drift check runs at the end of the start-up: **a stack on
  stale code is a failed start-up**, not a silent one.
- **a failed job logs its error class and its step** (`job_id`, `step`, `error_class` joined the
  logging allow-list; the message never does) — because the purge deletes everything else.
- **the api answers 503** when the database is not ready (the first upload of the day died with a
  raw 500 while postgres was still replaying its WAL). **Proved live**: postgres stopped →
  `POST /api/v1/session` and `POST /api/v1/documents` both answer **503** *"The database is not
  ready. Try again in a moment."* → postgres back → **200**. The first version of the fix caught
  only SQLAlchemy's `DBAPIError` and the live proof showed a bare **`socket.gaierror`** instead —
  **the unit test passed while the live behaviour was wrong**, so the handler now catches
  `DBAPIError`, `ConnectionError` and `socket.gaierror`, with a test for each shape.

**The lesson worth keeping** (and it is a process defect, not a code defect): **T-047's and T-050's
verification ran `pytest` in the `ai` container, while the runtime path is the `worker` container.**
A chain-level test cannot see a stale image at all. Any task that changes `apps/ai/app/**` must now
prove the change **inside the worker container**, and the acceptance of a pipeline change has to
include a job through the real API.

**Also measured, and filed:** the user's JD resolves only **3 of its 8** requirements against the
catalogue (*"React Native APIs"*, *"iOS design principles"*, *"code versioning tools"* and two soft
requirements are **unmapped**) — and the `unmapped` bucket is dropped from the payload. That is
**T-048**, and it is why the report can read as a perfect fit while most of the JD is invisible.

### 2026-11-18 · manager s-20261118-plan — Q6 opened: *Exact & fast*

The planning pass of 2026-11-18 asked one simple question — *why does an analysis take five
minutes?* — and the answer changed the shape of the next quest.

**What is measured vs. what is estimated.** The per-step latencies are **not** known: `llm_calls`
holds them and nobody has read them. Everything below is an estimate from the configured models
(`reasoning_effort=high` on both roles) and the configured limits (`profile_max_chars = 12000`).
**T-060 exists to replace every estimate with a measurement, and its numbers are the gate.** If the
extraction calls turn out to be cheap, Q6's plan changes.

**The three findings.**

1. **The clock is decode.** The document is ~12 000 characters ≈ 3 000 tokens — roughly **1 % of a
   reasoning call**. Splitting it, chunking it or embedding it does not move the clock; **the number
   of reasoning calls** does: 3–4 of them, back to back.
2. **The model is copying text, and the repo is built to catch the copies.** The four-pass quote
   locator, the per-item exclusion policy, the repair pass, the `warnings` channel — all of it exists
   because the model must quote "character for character". A model that **names** the claim and code
   that **finds** the span cannot make the mistake, and the apparatus becomes unnecessary rather than
   merely better.
3. **Two silent false gaps.** `profile_max_chars = 12000` truncates the input, so the tail of a long
   CV is never extracted and its skills read as gaps. And the catalogue's alias coverage (~90 % on
   common CV terms) is currently absorbed by the model's semantic understanding — remove the model
   and the same 10 % become false gaps. The second is why **T-065** exists: the **JD's own wording**
   becomes the search vocabulary, not the catalogue's.

**What the quest will not do.** It will not move the score into the model (`AD-006`): the matcher,
the scorer, the six checks and the bands are untouched, and `tests/scoring/test_scoring.py` still
parses the formula out of `docs/PLAN.md` §5 to refuse drift. It will not let a vector store decide
what a gap is — see `docs/research/06-the-splitter-and-rag-recall.md` for why retrieval optimises
for relevance while discovery needs completeness. It will not retain anything: the privacy promise is
load-bearing and unchanged.

**What the manager verified before writing the briefs** (so no worker re-derives it): `langchain==1.4.9`
ships **one module** — `from langchain.text_splitter import ...` is an `ImportError`; the splitters
are a separate distribution (`langchain-text-splitters==1.1.3`, compatible with the pinned
`langchain-core==1.7.6`) that is **not installed**; `langchain_core.document_loaders` holds only the
`BaseLoader` ABC; and `similarity_search` / `VectorStore` / `PGVector` / `langchain_postgres` appear
**nowhere** in `apps/ai`. The repo's own chunker is better here anyway — global offsets, page
metadata, exact reconstruction.

**Twelve briefs, and the order that matters.** `T-060` first, and it is a **gate**, not a task:
nothing in the pipeline changes until it reports the measured baseline and the catalogue's real
coverage. `T-061` → `T-062` → `T-063` are the accuracy work that needs no architecture change.
`T-064` is the scan — **additive**, the chain still runs until the manager schedules the switchover.
`T-068` → `T-067` is the JD side and its flag. `T-069` re-records the golden dataset: the gate
replays recorded output, so it is **blind** to everything this quest changes — that is the one piece
of CI protection Q6 loses until it lands.

**Two limits stated up front.** The `unmapped` promise cannot be fully kept for a term neither the
catalogue nor the JD knows — no scan finds what it has no vocabulary for; the honest line stays. And
the CV-side `unmapped` needs NER, which is parked.

**The branch.** The work is on `feature/q6-exact-and-fast`, off `main` at `14cc0d3`. **Nothing is
committed** — the briefs and this entry are for review first.

### 2026-11-24 · manager s-20261124-2300 — T-069's blocker, reproduced, and five fix briefs

The worker took **T-069** (the re-recorded golden dataset) and reported a **blocker**: the gate,
replayed over the scan's output, does not pass — and the reason is not the dataset but the scan.

**The manager reproduced it exactly.** The worker's own script, unchanged, in the `ai` container:
the metrics are identical (the terms variant: recall 1.000, precision 0.983, citations 1.000,
**labels 0.682**, checks **0.864**, stability 1.000, `verdict: FAIL`; the glue variant: recall
**0.983**, labels **0.636**) and the disagreement is on the **same nine pairs** the worker named —
03, 04, 05, 13, 14, 15, 20, 21, 22 (+ 01 on the glue). The only discrepancy was a **typo in the
pasted script's predicate** (`_labels_agree(...)` instead of `not _labels_agree(...)`), which
inverted the list; the blocker itself is real.

**One root cause, five faces.** The scan emits the matched **term** as the evidence, and
everything downstream needs the evidence to carry its **context**:

| # | what the scan loses | what it costs | brief |
|---|---|---|---|
| 1 | the **year** next to a certification | `freshness` fails for **every** held certification → `low_confidence` on every report that holds one (pairs 03, 14) | **T-075** |
| 2 | the **issuer's** own words | an issuer becomes a **phantom skill** → a false gap (pair 13: 100.0 → 92.5) | **T-076** |
| 3 | a **certification the catalogue cannot name** | it vanishes → the gate reads "met" → the score goes **up** to 100.0 → the report says the user is ready about something nobody looked at (pair 20) | **T-077** |
| 4 | a **name the canonicaliser can resolve** | "REST APIs" → a false gap *and* an unmapped question (pair 01) | **T-078** |
| 5 | the **seniority input** (`roles` is empty by T-064's rule) | the penalty vanishes → the score **rises** 61.7 → 71.7 (pair 10) | **T-079** |

**Three of the nine pairs are not defects at all**, and the manager ruled on each one by reading
the fixture's own text: **04** (*"wrote unit tests with pytest"*) and **21** (*"ran end-to-end
testing in Playwright"*) have **wrong hand labels** — the documents say otherwise; **15** (*"Built
forecasting models"*) is **right** in the scan and wrong in the label — the catalogue's own alias
says *"forecasting"* is that skill. **05** and **22** are the **known `unmapped` limit** the quest
already names; the labels expect the question, and the re-record must record it as a limit rather
than as a defect.

**A rule was amended, and it is a real amendment.** "The labels are the truth" cannot be kept
literally: a label that the **document's own text contradicts** must be correctable — with every
correction **named in the baseline's decision block**. The test becomes "the labels did not move
**except where the decision block names the correction**". T-069's Done-when is amended to say so.

**Two rulings that protect the user.** The gate stays **binary** and the formula does not change
(`AD-006`), but the **conservative** direction wins: an **unverified certification is never
counted as held** (T-077), and **an input the analysis does not have may never raise the score**
(T-079). A gap report may understate readiness; it may not overstate it.

**T-069 is reissued** (`status: ready`, `depends: T-075…T-079`) — the layout work is mechanical
once the scan is right. The five fix briefs are on the board, all `ready`.

### 2026-11-26 · manager s-20261126-1010 — T-069, T-070 and T-071 verified; and a stale stack caught

**T-069** is **done** (the re-record: the gate measures the scan's own output now, five metrics at
`1.000` and `label_agreement` **0.909** on the known `unmapped` limit, the three label corrections
named in the decision block and proven to be the only ones). **T-070** is **done** after one rework
(the writer has its production caller and the purge takes the counters with the session). **T-071** is
**done**: the report ships the deterministic band-aware prose with no narrative call, `manager_fast` is
the fast MiniMax (`minimax/minimax-m3`) and never exposes the key, and the critic's verdict lands
after the response and moves **no** number.

**The stack was stale, and the drift check caught it.** The worker committed T-071 and ran its
suite **without rebuilding**: the `ai` and `worker` containers were still the **old** image (repo
`4a9da7f…` / running `636b3b78…`), so its reported "484 passed" was the **old** suite — the new
cases had never run. The manager rebuilt and recreated (`docker compose build` + `up -d
--force-recreate api ai worker web`) and the real number is **500 passed, 9 skipped** ✓. This is the
**T-051 trap** again (compose keys a `build:` service on the image *name*, so a commit never replaces
a container) — the drift check is what catches it, and it is the **first** thing to run before
believing any number a worker reports.

**Two brief defects were the manager's own** (the file lists, twice more): T-070's `services/
pipeline.py` and `services/session_endpoints.py`, and T-077's `services/pipeline.py` — a brief that
names the surfaces but not the line that makes them alive is a brief that cannot be finished.

## Error log

One row per failure that went through the escalation loop (`AGENTS.md` §12). The manager owns this
table.

| # | found in | symptom | manager's own diagnosis | fix | status |
|---|---|---|---|---|---|
| 1 | a user's PDF resume (2026-11-16) — the first task it ever reached | the analysis died with *"The cited evidence does not support the claim."*; four attempts, ~14 500 tokens each, no report | **ours, not the model's**: the quote locator matched exactly (a wrapped PDF line and an em dash), the profile prompt contradicted the validator (*"normalise skill names"*), and one unsupported item out of ~15 killed the whole run. Two unrelated models produced the **same** rejected claim ⇒ the prompt | **T-047** — **done**; **T-050** — **done** (the years claim is resolved in code, the locator tolerates a bare line break, the JD chain excludes too); **T-048** — **done** (the `unmapped` bucket and the chain's warnings reach the page and the Markdown); **T-051** — **done** (the **worker** was running a pre-fix image — compose keys a `build:` service on the image *name*, so `up -d` never replaced it; now the drift check proves every container carries the repository's code, the dev **and** prod scripts recreate what they build, and a failed job says which job died where with which error class) | **closed** (T-052 tracks the last one: a lost queue message) |
| 2 | the **worker container** (2026-11-17) — the same PDF, a day after T-050 was accepted | the analysis died again with *"The model cited evidence that is not in the document."*; two attempts (853 in / 896 in), no report | **ours, not the model's**: the **chain was right and the container was wrong**. The worker ran an image built **before** the T-047/T-050 fixes (`p1` prompt, no `resolve_years`, exact-only locator, one bad item killed the run) while the `ai` container had them. `docker compose up -d` does not replace a container whose image content changed — a `build:` service has no `image:` key, so compose keys it on the image **name**. The verification had run `pytest` in the `ai` container; the runtime path is the **worker** | **T-051** — **at review**: the worker rebuilt and recreated (the user's PDF now analyses end to end: `done`, score 63.0, band moderate), `scripts/dev.ps1` recreates the application services, **`scripts/check-drift.ps1` fails the start-up when a container is not the repository's code** (and when the `ai` and the `worker` differ), a failed job logs its error **class** and its step, and the api answers **503** when the database is not ready | **closed** (T-048 and T-052 are **done**; the stale image and the lost queue message are both fixed) |
| 3 | the **golden gate** (2026-11-24) — **T-069**, the re-recorded dataset | the gate, replayed over the scan's output, **fails**: `label_agreement` 0.682, `checks_agreement` 0.864, `verdict: FAIL`; **9 of the 22 pairs** disagree | **ours, not the dataset's**: the scan emits the matched **term** as the evidence, so the evidence carries no **context** — the year of a certification (the `freshness` check can never see it), the issuer (a phantom skill → a false gap), a name the canonicaliser can resolve ("REST APIs"), a certification the catalogue cannot name (it vanishes → the gate reads "met" → the score goes **up**), and the seniority input (`roles` is empty by design → the penalty vanishes → the score goes **up**) | **T-075** … **T-079** (five briefs, all `ready`); **T-069** reissued with the label rule amended (a label the document's own text contradicts may be corrected, and every correction must be named in the baseline's decision block) | **open** |
