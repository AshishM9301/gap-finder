# DECISIONS

ADR-style. Newest first. Each entry: what was decided, why, and what it costs us.

---

## AD-014 — A session has an idle timeout and a hard ceiling, and the heartbeat only moves the first
**Decision.** A session carries **two** deadlines: `delete_after` (the **idle** deadline, slid by the
client's heartbeat) and `hard_expires_at` (the **hard ceiling**, set at creation and moved by
nothing). The session ends when either passes. Defaults: **idle 30 min, ceiling 2 h**, both in
`.env`. The client sends `POST /api/v1/session/heartbeat` **only when there is real activity** —
pointer/key/scroll/touch, **or** the user is on the analysis/report view, **or** an analysis is
running for that session — throttled to at most one every ~3 minutes.
**Why.** One clock cannot express both things the product needs. A *sliding* deadline alone keeps a
tab nobody is looking at alive forever (data kept, heartbeats sent, load for no reason) — the
"people leave tabs open" case. A *fixed* deadline alone kills a session while the user is working
in it. Two clocks do both: the idle one collects forgotten tabs, the ceiling is the absolute
backstop that nothing can push past. The heartbeat is **client → server** on purpose: it proves a
person is there, where a server-side write would only prove a tab exists — and it holds no
connection open, which matters at 100 concurrent users (`AD-013`).
**Cost.** Two deadlines to reason about, and the ceiling can expire a session that is in use — which
is why the purge **defers while an analysis is running** (`AD-015`). The heartbeat costs one small
request per active tab per ~3 minutes.

---

## AD-015 — A purge defers while an analysis is running, but only for a background sweep
**Decision.** When the **janitor** (the background sweep) finds a session whose deadline has
passed, it asks the AI service whether that session has a job in flight. If one is running, the
purge is **deferred** to the next tick, so the work can land. If the AI service cannot be reached,
the purge **proceeds** — the ceiling is a privacy backstop, not a convenience. The **beacon**
(`POST /api/v1/session/end` and `DELETE /api/v1/session`) is **never** deferred: the user asked for
everything to be destroyed, so it is destroyed immediately, even mid-analysis.
**Why.** Without the deferral, a long analysis can be deleted by the ceiling before it finishes —
the user waits and gets nothing. Without the fail-closed rule, a dead AI service would make
sessions immortal, which is the opposite of the promise. The two paths are different on purpose: a
background sweep has no user waiting, so it can afford to wait; an explicit "destroy everything" is
an instruction, not a suggestion.
**Cost.** The API needs one more question to ask the AI service (`is a job running for this
session?`) — the same defensive pattern as the purge and usage calls (`AD-004`). Until the AI
service has that endpoint, the answer is "no job running" and the deferral is inert.

---

## AD-013 — Uploads go straight to the API origin; everything else stays same-origin
**Decision.** The browser's **file upload** posts directly to `NEXT_PUBLIC_API_URL` with
`credentials: "include"`. Every other call stays **same-origin** and is proxied by Next's rewrite
(`next.config.ts`). The proxy's body limit is raised to 12 MB — above the API's 10 MiB cap — so a
proxied over-cap body reaches the API whole and gets the API's real `413` instead of a truncated
multipart.
**Why.** Next buffers a proxied request body and **truncates it at 10 MB by default**. The manager
reproduced it exactly: an 11 MB upload through the proxy returned a Next `500` after **30.07 s**
(the API logged a `400` — it had received a broken multipart), while the same upload straight to the
API returned `413` in **260 ms**. The API's `413` with its own message ("Files must be at most
10 MB.") is the behaviour the user must see; a 30-second hang and a `500` is not.
**Cost.** Two origins in play: the upload is cross-origin (so the API needs CORS with credentials —
it already allows `http://localhost:3000`), and the API origin is in the browser bundle for that
one call. It also means the **API and the web app must share a host** — but that is not new: the
session cookie is **host-only** (no `Domain` attribute, `AD-010`), so a cookie set by the API on
`api.example.com` would never reach `app.example.com` in the first place. The production overlay
(T-045) therefore serves the API under the web app's host, which makes the upload same-origin
anyway.

---

## AD-012 — Two Alembic projects over one database, with namespaced version tables
**Decision.** `apps/api/alembic` and `apps/ai/alembic` are two separate projects against the same
`gapfinder` database. The api project uses the default `alembic_version` table; the ai project sets
`version_table = "alembic_version_ai"` (online **and** offline mode).
**Why.** Each service owns its own tables (`AD-005`), so each owns its own migration tree — and one
shared version table would be a silent, nasty failure: the ai project would read the api's
revision number, decide its own migration had already been applied, and skip it. The ai tables
would simply never exist, and both services would then write to the same row on every upgrade.
A second table costs nothing and makes the two trees independent.
**Cost.** Two `alembic.ini` files and two revision chains to keep in step with the code. Migrations
must be applied per service (`docker compose exec api alembic upgrade head`, `… exec ai alembic
upgrade head`), and in production they are a release step, not a boot step (T-045).

---

## AD-011 — The score's experience factor is defined, and both deltas are reported
**Decision.** `experience_fit = clamp(1 - (max(0, experience_delta) + max(0, seniority_delta)) / 2, 0, 1)`
is the single place the experience and seniority deltas enter the score. The report's `factors`
carries the four scored components **plus** the two raw deltas.
**Why.** `docs/PLAN.md` §5 defined `experience_delta` and `seniority_delta` but the formula scored an
undefined `experience_fit`, and `seniority_delta` was never used at all. Left alone, the worker
building the scorer (T-032) would have invented the arithmetic, and the score would stop being
reproducible from its own components. Shortfalls are penalised; meeting or exceeding the
requirement never subtracts, because being over-qualified is not a gap.
**Cost.** One step of granularity per shortfall — "one year short" and "one level under" each cost
half the factor. That is a product call, not a technical one, and it is versioned in the config
file with the weights.

---

## AD-010 — The session cookie token is stored as a separate hash column
**Decision.** `sessions.id` is a random uuid (the identifier everything joins on).
`sessions.token_hash` holds the **sha256 of the cookie token** and is unique. The plaintext token
exists only in the cookie.
**Why.** The data model said both "the row stores only the SHA-256 hash" and "`id` is the cookie
value", and there was no column that could hold a hash — so the api migration (T-003) and the
session logic (T-010) had to invent the schema between them. Splitting the identifier from the
secret makes the foreign keys (`documents.session_id`, the AI service's `jobs.session_id`) ordinary
uuids and keeps the cookie lookup on a dedicated unique index.
**Cost.** One extra column and one extra lookup per request (hash the cookie, find the row). The
`sessions.id` uuid is an identifier, not a secret — it never authenticates anything on its own.

---

## AD-009 — The runtime's control state lives in Postgres, not in markdown files
**Decision.** In the running app, tasks, reports, verifications and decisions are **rows** in
PostgreSQL. Markdown files are used for the **dev workflow** (`docs/tasks/`) and for two per-job
readability artefacts (`run.md`, `report.md`).
**Why.** Two different problems. The dev workflow spans days and sessions, needs a readable trail,
and gets git history for free — markdown is right there. The runtime has no handoff problem (the
manager and worker live in one job), and its state must vanish the moment the user leaves: a
`DELETE … WHERE session_id = ?` is transactional and testable, while deleting a directory tree is
neither. Markdown at runtime would also give us two sources of truth for job status (the rows and the
files), and progress files would be lost in any crash mid-sweep.
**Cost.** Reading a run's reasoning means querying rows rather than opening a file — mitigated by
`run.md`, written per job, and by `/admin/jobs/{id}`.

---

## AD-008 — Two models: MiniMax manages, DeepSeek executes
**Decision.** The **manager** is `MiniMax-M3.1-Flash`; the **worker** is `deepseek-v4-pro` (hard
steps) and `deepseek-flash` (bulk steps).
**Why.** The two jobs are different. The manager needs planning, judging and long context; the worker
needs cheap, fast, high-volume execution over many briefs. Both providers expose an
OpenAI-compatible API, so one client implementation and one model registry cover both — the only
difference is `base_url`, `model` and the key.
**Cost.** Two providers, two price tables, two failure modes. MiniMax always thinks (so its latency
and token use are higher) and its `reasoning_content` must survive tool-call turns — a known
integration risk with a spike scheduled as T-027.

---

## AD-007 — No third-party observability platform
**Decision.** No LangSmith, no LangFuse, no hosted tracing. Usage is tracked in our own
`llm_calls` table, events in our own `job_events` table, and the dashboard is our own `/ops` page.
**Why.** The team does not know those tools and does not want to learn them. Data leaving our box is
also data we cannot delete on request. The tables we need are simple, and the query we want ("what
did we spend today, per model, per step") is one `GROUP BY`.
**Cost.** We build the dashboard ourselves, and we lose some conveniences (prompt version diffing,
trace waterfalls out of the box). `run.md` and `/admin/jobs/{id}` cover the debugging case.

---

## AD-006 — Score is computed in code, never by the model
**Decision.** Code computes the score, its components and the band. The model only explains the
numbers it is given.
**Why.** A score that changes because the temperature changed is a bug, not a feature. Deterministic
scoring is reproducible (same input → same number, five times out of five), auditable (every factor
is stored next to the score) and cheap.
**Cost.** The weights live in a config file and must be tuned by hand, and the model needs to be
told the factors explicitly in the narrative prompt.

---

## AD-007b — Embeddings are off in v1
**Decision.** The app runs keyword + alias matching only. `AI_EMBEDDING_*` exists in `.env.example`
and the schema has the column, but nothing is embedded until a provider is chosen.
**Why.** Neither MiniMax nor DeepSeek serves embeddings on the APIs we use. Shipping a vector path
we cannot test is worse than shipping an honest keyword matcher; the vector search lands in Q3.
**Cost.** Fuzzy skill matching is weaker in v1 ("React" vs "ReactJS" needs the alias table to cover
it). The catalogue seed must therefore be alias-rich.

---

## AD-006b — Files on local disk, no object storage
**Decision.** Uploads and artefacts live on a local Docker volume (`data/uploads/`,
`data/artifacts/`). No S3, no MinIO.
**Why.** The requirement is local everything, and the storage interface in `apps/api/app/storage/`
means a later `s3` implementation is a swap, not a rewrite. Moving to a server is the same compose
file with a different volume path.
**Cost.** Horizontal scaling of the API would need shared storage. Not a concern at this stage.

---

## AD-006c — SQLAlchemy + Alembic, not Prisma
**Decision.** The Python side uses SQLAlchemy 2 (async) with Alembic migrations.
**Why.** pgvector's `vector`/`halfvec` columns and HNSW indexes are first-class in SQLAlchemy. In
Prisma they need `Unsupported("vector")` plus hand-written migration SQL, which fights the ORM
exactly where we need it most (retrieval).
**Cost.** We lose Prisma's generated TypeScript client. The web app codes against the OpenAPI spec
instead, generated into `packages/shared` — which is the contract the mobile app will use anyway.

---

## AD-006d — The web app talks REST to FastAPI, and only to FastAPI
**Decision.** No tRPC, no Next.js route handlers, no server actions doing backend work. The browser
calls `apps/api`; the API proxies anything the AI service owns.
**Why.** One API surface for the web app today and a mobile client later. The AI service must stay
internal — exposing it would let anyone burn our model budget.
**Cost.** The browser cannot read job state without the API proxying it (one extra hop, local and
cheap).

---

## AD-005 — One PostgreSQL database, one owner per table
**Decision.** A single database `gapfinder`. `apps/api` owns `sessions`, `documents`,
`session_audit`; `apps/ai` owns `jobs`, `job_events`, `tasks`, `task_reports`,
`task_verifications`, `decisions`, `chunks`, `analyses`, `llm_calls`, `skill_catalog`.
**Why.** One backup story, one connection string, one database. Ownership is enforced by
convention and by the rule that neither service reads the other's tables — the API asks the AI
service over HTTP and receives progress over Redis pub/sub. The migration trees are **two**, not one:
each service owns its own tables, so each owns its own Alembic project (`AD-012`).
**Cost.** A future split into two databases is a migration, not a redesign.

---

## AD-004 — Hard delete on session end, plus a TTL orphan sweep
**Decision.** Closing the tab deletes everything: rows (transactional `DELETE` per table) and files.
A janitor sweeps every 60 s for sessions whose beacon never arrived (TTL) and for `deleting`
sessions that failed midway.
**Why.** The privacy promise *is* the product. A TTL-only policy would keep resumes for minutes
after the user thinks they left; a beacon-only policy would leak forever if the browser died.
**Cost.** The janitor is a background task that has to be correct and idempotent, and there is a
test obligation: assert zero rows and zero files remain.

---

## AD-003 — Separate session per browser, created only on upload
**Decision.** A 256-bit random token in an httpOnly cookie. The row is created only when the first
file is uploaded. The cookie value is stored hashed; the plaintext lives only in the cookie.
**Why.** Browsing leaves no footprint, and a database leak must not yield live sessions.
**Cost.** No cross-device continuity. Fine for v1 — accounts come later.

---

## AD-002 — The API never imports LangChain; the AI service never imports the API
**Decision.** Enforced with an import linter in CI.
**Why.** LangChain bugs, version churn and slow imports stay inside `apps/ai`. The API stays a thin,
fast, boring HTTP layer that is easy to reason about and easy to deploy.
**Cost.** Two processes to run instead of one.

---

## AD-001 — Progress and plans live in files; the database holds the data
**Decision.** The dev workflow's plans, task briefs, reports and reviews are **markdown files** in
`docs/tasks/`, with **git history as the ledger**. The database holds application data only.
**Why.** A plan is a document, not a row. Files are diffable, greppable and reviewable in a pull
request, and git gives an append-only history for free — so "the AI deleted my earlier work" becomes
detectable (`git log -p docs/tasks/T-001.md`) instead of invisible. Rewriting one big markdown file
in place would be the failure mode; the fix is one file per task, with sections **appended**
(`## Report`, `## Blocker`, `## Manager review`) and never rewritten wholesale.
**Cost.** No cross-task queries in SQL — the board (`docs/tasks/README.md`) is the index, and grep
does the rest. Fine at this scale.
