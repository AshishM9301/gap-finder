# ARCHITECTURE

## 1. Shape

```
┌──────────────────────────┐        REST / JSON         ┌────────────────────────────┐
│  apps/web                │  ────────────────────────► │  apps/api  (FastAPI)       │
│  Next.js App Router      │   /api/v1/*                │  sessions · uploads · SSE  │
│  Tailwind + TanStack     │   Bearer <session token>   │  janitor · delete-on-leave │
└──────────────────────────┘   SSE /events/*             └───────┬──────────────┬─────┘
                                                                    │              │ enqueue
                                       ┌────────────────────────────┘              ▼
                                       │                              ┌────────────────────────┐
                                       │  local volume              │  apps/ai (FastAPI)      │
                                       │  data/uploads/{session}/    │  manager agent (MiniMax)│
                                       │  data/artifacts/{job}/      │  worker agent (DeepSeek)│
                                       │  data/logs/                │  chains · tools · gate  │
                                       │                            │  queue worker (arq)     │
                                       │                            └───────┬────────────────┘
                                       │                                    │
                                       │                            ┌───────▼────────────────┐
                                       │                            │  PostgreSQL 17         │
                                       │                            │  + pgvector            │
                                       │                            │  sessions documents     │
                                       │                            │  jobs job_events tasks  │
                                       │                            │  reports decisions      │
                                       │                            │  chunks analyses        │
                                       │                            │  llm_calls catalog      │
                                       │                            └───────┬────────────────┘
                                       │                                    │
                                       ▼                                    ▼
                              Redis 7  ── queue (job ids) + pub/sub (progress events)
```

There is **no tRPC, no NextAuth, no Prisma in the browser**. The web app is a plain REST client of
FastAPI. One API surface for the web app today and any mobile client later.

**How the browser reaches the API:** almost everything goes **same-origin** through Next's rewrite
proxy (`/api/v1/*` → the API), so the API origin stays out of the bundle and there is no CORS.
**File uploads are the exception** — they post straight to the API origin, because Next truncates a
proxied body at 10 MB and an over-cap upload must reach the API to get its real `413` (`AD-013`).
The API and the web app must therefore share a host — which the **host-only session cookie**
already requires.

**Three deployables, one repository.** They share no build tooling and no runtime:

| Service | Owns | Deploys to |
|---|---|---|
| `apps/web` | All UI, routing, client state. Talks only to `apps/api`. | any Node host |
| `apps/api` | The public API: sessions, uploads, job creation, SSE progress, delete-on-leave, the janitor. | any container host |
| `apps/ai` | All AI work: parsing, the deterministic scan, matching, scoring, recommendations, the manager/worker protocol, the self-check gate, usage logging. | any container host, independently |

**Why the AI service is separate:** PDF parsing and multi-step LLM calls take minutes, cost money and
can crash. They must never run inside a request handler, and a failure in them must never take the
API down. It is stateless (everything durable is in Postgres or on disk), so it can be restarted,
re-deployed or moved to its own host without touching the API.

## 2. The two worlds

| | **Dev workflow** (how we build this) | **Runtime** (how the app analyses a document) |
|---|---|---|
| State | Markdown task files in `docs/tasks/` | Postgres rows: `tasks`, `task_reports`, `task_verifications`, `decisions` |
| Ledger | **git history** | `job_events` table |
| Board | `docs/tasks/README.md` | `jobs` + `job_events` → SSE to the browser |
| Readability | the files themselves | `run.md` + `report.md` written per job |
| Deletion | never | rows + files purged when the session ends |

Same vocabulary (`ready · in-progress · review · done · blocked`), same roles (manager / worker),
same artefacts (goal, files, checks, report, review). **One protocol, two implementations.**
See `docs/AGENT_PROTOCOL.md`.

## 3. Request lifecycle (the happy path)

1. Browser → `POST /api/v1/documents` (multipart). The API sniffs the real content type, caps the
   size, hashes the bytes, writes the file to `data/uploads/{session_id}/` and inserts a `documents`
   row. If no session exists yet, one is created (first upload only).
2. Browser → `POST /api/v1/jobs` with the document id and the JD (text or another document id). The
   API inserts nothing heavy; it pushes a `job_id` onto the Redis queue and returns `202` + the id.
3. The AI worker pops the job, inserts a `jobs` row, and starts the manager.
4. The manager writes a brief; the worker executes it and reports; the manager verifies and accepts or
   sends it back. Every step emits a `job_events` row **and** a Redis pub/sub message.
5. The API's SSE endpoint relays those messages to the browser → the progress bar moves.
6. The manager finishes: `analyses` row written, `report.md` + `report.json` written to
   `data/artifacts/{job_id}/`.
7. Browser → `GET /api/v1/jobs/{id}/result` → the API proxies to the AI service and returns the report.
8. The user leaves → `pagehide` beacon → `DELETE /api/v1/session` → the API deletes its rows and
   files and calls the AI service to purge its rows and files → a PII-free audit row stays.

## 4. Service layouts

```
apps/api/
  pyproject.toml            pinned deps + tool config
  alembic/                  migrations
  app/
    main.py                 FastAPI app, CORS, router mounting, lifespan
    core/
      config.py             pydantic-settings, env parsing
      logging.py            structured JSON logs (never contains user content)
      errors.py             error envelope + handlers
      deps.py               session resolution, rate limits, pagination
    db/
      session.py            async engine + sessionmaker
      models.py             SQLAlchemy models (api-owned tables)
    schemas/                pydantic v2 request/response models
    api/v1/                 routers: session, documents, jobs, events, health
    services/               upload, job_dispatch, session_purge, report_proxy
    storage/                local disk storage provider (s3 later)
    janitor/                orphan sweep + delete-on-leave cleanup
  tests/
  data/uploads/             uploaded files (gitignored, local volume)

apps/ai/
  pyproject.toml            pinned deps + tool config
  app/
    main.py                 FastAPI app: intake, status, admin endpoints
    worker.py               arq worker entrypoint
    core/                   config, logging, cost accounting
    llm/                    provider factory (MiniMax + DeepSeek), model registry
    chains/                 the model extraction chains (opt-in only) + narrative support
    agents/                 manager agent, worker agent, briefs, tools, middleware stack
    parsers/                pdf (PyMuPDF), docx, text, OCR fallback
    retrieval/              chunking, embeddings, VectorStore (pgvector)
    catalog/                skills, courses, certifications (seeded catalogue)
    scoring/                the score formula (code only)
    evaluation/             deterministic gate + critic + repair pass
    observability/          llm_calls writer, usage queries, trace ids
    evals/                  golden-dataset runner (no API key)
  tests/
  data/artifacts/           produced artefacts + report.md (gitignored, local volume)
```

**Rule of thumb:** routers validate and delegate; services own business rules; the provider layer
wraps the outside world behind an interface so it can be swapped by env var.

## 5. The AI pipeline

```
parse_document (code)              PyMuPDF / python-docx / text, OCR fallback
      ↓
scan_document + profile_from_scan   document → Profile{skills, years, certs} — deterministic (T-081)
      ↓
scan_document (JD side)             JD → Requirements{skills, min_years, required?, certs}
      ↓
canonicalize_skills (code)         alias table + catalogue → canonical skills
      ↓
match_skills (code)                exact + alias (+ embedding later) + years/seniority rules
      ↓
score (code)                       weighted formula → score, band, factors
      ↓
gap_list (code)                    required vs nice-to-have, missing certs
      ↓
recommendations (manager → worker) catalogue lookup; live search is optional (T-044)
      ↓
narrative (chain, manager)         explains the computed numbers; writes resume tips
      ↓
gate (code + critic)               deterministic checks → one repair pass → low-confidence flag
      ↓
persist + report.md / report.json
```

**The LLM never computes the score** (`AGENTS.md` rule 8). Code computes it, stores the components,
and the model explains them.

## 6. Manager / worker inside the AI service

- **Manager (MiniMax `MiniMax-M3.1-Flash`)** — owns the plan. Reads the job, the documents and the
  worker's reports; writes **briefs**; verifies; accepts / revises / reassigns / splits / escalates.
  It never executes domain tools itself.
- **Worker (DeepSeek `deepseek-v4-pro` hard steps, `deepseek-flash` bulk)** — receives one brief and
  nothing else. It reads the files the brief names, calls the tools it is allowed, writes artefacts,
  and reports. It never creates a task and never marks anything verified.

The **brief is the contract**: objective, inputs, output path + schema, acceptance criteria, allowed
tools, budget. The worker does not need project context, and it does not get any.

Full detail: `docs/AGENT_PROTOCOL.md`.

## 7. The self-check gate (before anything is shown)

Deterministic checks, in order, all in code:

1. **schema** — the report validates against the Pydantic schema
2. **evidence** — every claimed gap cites a JD span that really contains that requirement
3. **coverage** — every required skill appears exactly once in matched ∪ missing ∪ excess
4. **arithmetic** — the displayed score equals the score recomputed from its own components
5. **catalogue** — every course / certification is in the catalogue or carries a source URL
6. **freshness** — certification status carries a date and is not stale

Then an **LLM critic** (a rubric + a structured verdict) on a cheap model, then **one** repair pass.
Still failing → the report ships with a **low-confidence** badge and the list of failed checks. Never
an infinite judge loop; never a silently wrong report.

> **The freshness rule fires often, and that is a product decision to revisit, not a bug.** A CV that
> names a certification without a date fails check 6, so most reports that mention a certification
> carry the badge. The rule is here on purpose (three documents say it, and the worker on T-035
> implemented it faithfully and flagged the noise) — the badge is **specific** (`failed_checks` names
> `freshness`) and the report carries the CV's own span for the certification, so the page can say
> *why*. If the product wants a quieter badge, **the rule changes here and in `PLAN.md` — not in the
> code**; a report page that shows the certification's date status is the other half of the answer.


## 8. Middleware stack (LangChain v1 built-ins)

| Middleware | Why here |
|---|---|
| `ModelCallLimit` | Hard ceiling on model calls per job — the runaway guard |
| `ToolCallLimit` | Caps live-search calls |
| `ModelFallback` | Strong model fails → fall back to the cheap model instead of failing the job |
| `ModelRetry` / `ToolRetry` | Transient provider/network errors |
| `ToolError` | A failed tool becomes a message the model can recover from, not a crash |
| `PII` | Redact identifiers **before** the provider sees the text |
| `Summarization` | Keep long retrieved contexts inside the window |
| `TodoList` | The manager's plan becomes the user-visible progress list |
| `Rubric` (beta, optional) | Native self-evaluate-and-iterate; our own critic is the stable default |

## 9. Storage

| Thing | Where | Deleted when |
|---|---|---|
| Uploaded file | `data/uploads/{session_id}/` (local volume) | session ends |
| Artefacts (`extracted-profile.json`, `match-table.json`, …) | `data/artifacts/{job_id}/` (local volume) | session ends |
| `report.md`, `report.json`, `run.md` | `data/artifacts/{job_id}/` | session ends |
| Rows | PostgreSQL (one database `gapfinder`) | session ends (hard delete) |
| Audit line | `session_audit` table (no PII) | never |

There is **no S3 and no MinIO**. `apps/api/app/storage/` is an interface with a `local` implementation
so a later `s3` implementation is a swap, not a rewrite.

## 10. Ports and endpoints

| Service | Port | Base path |
|---|---|---|
| web | 3000 | — |
| api | 8000 | `/api/v1` |
| ai | 8001 | `/internal`, `/admin` |
| postgres | 5432 | — |
| redis | 6379 | — |

The browser **never** talks to the AI service: it would burn our model budget and it has no auth.
The API proxies.

## 11. Observability (ours only — no third-party platform)

- `llm_calls` — one row per model call: job, step, role (manager/worker/judge), model, tokens in/out,
  cost, latency, ok, error. Answers: spend today, spend per model, spend per step, p95 latency,
  failure rate.
- `job_events` — one row per step/event. Streamed to the browser over SSE.
- `run.md` — the human-readable run log per job (open it when a report comes out wrong).
- `/ops` in the web app — reads the AI service's `/admin/*` endpoints. No extra tool, no vendor.
