# TASK BOARD

The manager owns this file. Workers only touch their own task file.

**Status:** `ready` · `in-progress` · `review` · `done` · `blocked`

Legend: `[ ]` ready · `[~]` in-progress · `[>]` review · `[x]` done · `[!]` blocked

---

## Q0 · Foundation — *goal: the compose stack runs; a session never re-researches*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-001 | Version lock + environment proof | [ ] | - | none | [T-001](T-001-version-lock-and-environment-proof.md) |
| T-002 | Repo skeleton + Docker Compose (5 services healthy) | [ ] | - | T-001 | [T-002](T-002-repo-skeleton-and-compose.md) |
| T-003 | API skeleton: FastAPI, health, SQLAlchemy, Alembic | [ ] | - | T-002 | [T-003](T-003-api-skeleton.md) |
| T-004 | AI skeleton: FastAPI, health, provider registry stub | [ ] | - | T-002 | [T-004](T-004-ai-skeleton.md) |
| T-005 | Web scaffold (T3-style) + typed API client | [ ] | - | T-002 | [T-005](T-005-web-scaffold.md) |
| T-006 | Docs set + AGENTS.md contract | [x] | manager | none | written during planning — **verified 2026-11-06** |

## Q1 · Upload & session — *goal: upload a doc, and everything dies when the user leaves*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-010 | Session lifecycle: create, extend, close, cookie | [ ] | - | T-003 | [T-010](T-010-session-lifecycle.md) |
| T-011 | Document upload → local disk (magic bytes, size cap, sha256) | [ ] | - | T-003, T-010 | [T-011](T-011-document-upload.md) |
| T-012 | Delete-on-leave: beacon, purge, janitor, audit row | [ ] | - | T-010, T-011 | [T-012](T-012-delete-on-leave.md) |
| T-013 | Web upload UI + JD paste/upload + privacy banner | [ ] | - | T-005, T-011 | [T-013](T-013-web-upload-ui.md) |
| T-014 | OpenAPI → TypeScript types + the typed client | [ ] | - | T-003 | [T-014](T-014-openapi-to-typescript.md) |

## Q2 · AI pipeline — *goal: a document is analysed end to end; every model call is visible*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-020 | Provider layer: MiniMax + DeepSeek, model registry, usage logging | [ ] | - | T-004, T-001 | not written — the manager writes it when Q2 opens |
| T-021 | Parsers: PDF, DOCX, TXT + OCR fallback | [ ] | - | T-004 | not written |
| T-022 | Chunking + embeddings + the pgvector store (off for now) | [ ] | - | T-003, T-021 | not written |
| T-023 | Queue + worker + job_events + pub/sub + SSE | [ ] | - | T-003, T-004 | not written |
| T-024 | Chain: extract the candidate profile | [ ] | - | T-020, T-021 | not written |
| T-025 | Chain: extract the JD requirements | [ ] | - | T-020, T-021 | not written |
| T-026 | The runtime manager/worker protocol | [ ] | - | T-023, T-024, T-025 | not written |
| T-027 | Provider spike: MiniMax tool-calling + reasoning round-trip | [ ] | - | T-020 | not written |

## Q3 · Matching & score — *goal: the score is computed in code; gaps become courses and certs*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-030 | Skill catalogue seed (~300 skills) | [ ] | - | T-003 | not written |
| T-031 | Canonicalisation + the matcher | [ ] | - | T-022, T-030 | not written |
| T-032 | The score formula + factors + bands | [ ] | - | T-031 | not written |
| T-033 | The gap list + required vs preferred certs | [ ] | - | T-031, T-032 | not written |
| T-034 | The learning plan: courses, order, hours, cost | [ ] | - | T-030, T-033 | not written |
| T-035 | The self-check gate: checks + critic + repair + low confidence | [ ] | - | T-026, T-033 | not written |

## Q4 · Report & polish — *goal: the report, the download, /ops, the CI gate, the server*

| ID | Task | Status | Owner | Depends | Brief |
|---|---|---|---|---|---|
| T-040 | Report API + SSE progress UI + the report page | [ ] | - | T-023, T-035 | not written |
| T-041 | Download the report (md + json) + end session | [ ] | - | T-040, T-012 | not written |
| T-042 | The `/ops` usage page | [ ] | - | T-020 | not written |
| T-043 | The golden dataset + the pytest gate + CI | [ ] | - | T-035 | not written |
| T-044 | Live course / cert search (needs a search key) | [ ] | - | T-034 | not written |
| T-045 | Prod compose overlay + migration release step + backup runbook | [ ] | - | T-002 | not written |

---

## Notes

- **Only Q0 and Q1 have briefs.** Q2–Q4 are planned; the manager writes the task files when the quest
  opens. **Do not start a planned task without a file.**
- **The order that matters:** T-001 → T-002 → (T-003, T-004, T-005 in parallel) → T-006 is done →
  Q1. T-003 and T-004 share the compose stack, so they can be picked up in either order. T-005 can
  run alongside them.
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

## Error log

One row per failure that went through the escalation loop (`AGENTS.md` §12). The manager owns this
table.

| # | found in | symptom | manager's own diagnosis | fix | status |
|---|---|---|---|---|---|
| — | — | — | — | — | — |
