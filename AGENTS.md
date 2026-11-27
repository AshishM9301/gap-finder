# AGENTS.md — Operating contract for gap-finder

**Read this file completely before doing anything.** You may be a fresh session with zero conversation
context. Everything you need is in this repo. Never rely on memory of a previous session — if it isn't
written down here or in `docs/`, it doesn't exist.

---

## 1. What this project is

**gap-finder** — a local, privacy-first gap analyser.

- A user uploads a **PDF / DOCX / TXT** (their resume or any document) and gives a **job description**
  (pasted text or an uploaded file).
- The app returns a **gap report**: which skills/experience the JD requires that the document does not
  cover · which **courses** to take to close each gap (ordered, hours, free vs paid) · which
  **certifications** apply and which are **formally required** vs merely preferred · a **match score**
  with the factors behind it · **resume tips** aimed at the specific gaps · a plain read on **how
  strong the fit is** (a band and its reasoning, never a made-up probability).
- **The privacy promise is the product:** nothing is kept. The session and the uploaded file are
  deleted the moment the user leaves.
- **Backend is FastAPI + PostgreSQL (pgvector) + SQLAlchemy 2 (async) + Alembic.** The web app is
  **Next.js** (T3-style folders, TypeScript, Tailwind) and talks **plain REST** to FastAPI. There is no
  tRPC, no NextAuth, no Prisma in the browser.
- **Three deployables, one repo:** `apps/web` (the browser app) · `apps/api` (sessions, uploads, SSE,
  delete-on-leave) · `apps/ai` (the LangChain brain: a **manager** and a **worker** agent, plus the
  queue worker). The AI service is stateless and separately deployable — its failures never take the
  API down.
- **Two models, two roles:** the **manager** is **MiniMax** (`MiniMax-M3.1-Flash`) — it plans, delegates
  and verifies. The **worker** is **DeepSeek** (`deepseek-v4-pro` for hard steps, `deepseek-flash` for
  bulk) — it executes a brief and reports back. Both providers speak the OpenAI API, so one provider
  implementation covers both.

---

## 2. Non-negotiable rules

1. **One task per session.** Pick one task from `docs/tasks/README.md`, do it, report, stop.
2. **Never widen your own scope.** If a task needs more work, write it in the report and stop. The
   manager re-splits.
3. **Read only what your task lists.** The `files:` list in the task file + the research file it links.
   Do not read the whole repo, do not read `docs/PLAN.md` top-to-bottom.
4. **Never re-research.** If `docs/research/` has the topic, read that file instead of searching the
   web. If you learn something new, **write it into the task file's `## Research notes`** so the next
   session doesn't repeat you.
5. **Pin exact versions.** No `^`/`~`/`>=` ranges in `package.json` or `pyproject.toml`. Before pinning
   any npm package, run `npm view <pkg> dist-tags` and confirm `latest` is not a prerelease
   (`-rc`, `-beta`, `-dev`, `-alpha`). See `docs/research/00-versions.md`.
6. **Never commit secrets.** `.env` is gitignored. Only `.env.example` with empty values goes in the repo.
7. **Privacy invariants** (breaking these breaks the product's core promise):
   - **No user data is ever committed, logged, or pasted into a doc.** Resume text, JD text, extracted
     profiles, analysis payloads and uploaded files stay in the running app and in `data/` (gitignored).
   - **No user data goes into `docs/`, `docs/tasks/`, `AGENTS.md`, a task report, or a git commit.**
     Describe the *shape* of a failure, never its content. Paste code and command output, not user text.
   - Nothing is written to the repo's stdout/logs that contains file contents or extracted profile data.
   - Deletion is a **hard delete** (rows + files on disk), never soft delete.
   - The `PII` middleware is on by default: identifiers are redacted **before** a provider sees them.
8. **The LLM never computes the score.** Code computes the score, its components and the band; the model
   only explains the numbers it was given. A number that changes because the temperature changed is a
   bug.
9. **Report honestly.** If a verification failed, say so in the report with the actual output. A false
   "verified" costs more than a failed task.
10. **Finish the session properly:** board updated, `## Report` appended, `status` set, **your task's
    files committed** — git is the ledger (`AD-001`), so an uncommitted task is a task the next
    session cannot see. A session that ends without a report is wasted work.

---

## 3. Which role am I?

| The user says | You are |
|---|---|
| "plan", "break this down", "verify the work", "change task T-0xx", "create a task", "what's next" | **Manager** |
| "do the next task", "implement T-0xx", "work on the next task" | **Worker** |
| anything else | Read `docs/tasks/README.md`; if a task is `ready` → **Worker**; if a task is at `review` → **Manager** (verify it). |

**The manager and the worker run in separate sessions and never share one.** The manager is the
**MiniMax** session, the worker is the **DeepSeek** session. All handoff happens through files.

The **runtime** has the same two roles inside the app (`apps/ai`): a manager agent and a worker agent,
handing off through a task brief and a report. The same vocabulary, the same lifecycle — see
`docs/AGENT_PROTOCOL.md`.

---

## 4. Worker procedure

```
1. Read AGENTS.md (this file) → docs/tasks/README.md
2. Pick the FIRST task with status "ready" whose depends are all "done".
   If nothing is ready → say so and stop.
3. Open that task file. Read it fully. Read only the files in its `files:` list
   and the research doc it references.
4. Claim it: set `status: in-progress`, `owner: <your session label>`, `updated: <timestamp>`.
5. Implement. Keep the change inside the task's stated scope and file list.
6. Run EVERY checkbox under `## Done when`. Record the real output.
7. Append a `## Report` section (template in §6).
8. Set `status: review`. Stop. Do not mark it done — the manager does that.
```

**If you hit an error or a blocker** (the stack breaks, a dependency fights back, the task turns out to
be impossible): do **not** fix it outside the task's scope and do **not** fake a pass. Append a
`## Blocker` section instead (template in §6 and in §12), set `status: blocked`, update the board row,
and stop. The blocker report *is* your deliverable. The manager will diagnose it and create a follow-up
task.

**Session label:** `s-<yyyymmdd-hhmm>` (e.g. `s-20261106-1412`). Put it in `owner:`.

---

## 5. Manager procedure

```
1. Read AGENTS.md → docs/tasks/README.md → docs/quests/<quest>.md
2. If a task is at "review": VERIFY IT. Don't trust the report.
   - Read the diff / changed files.
   - Re-run every `## Done when` check yourself.
   - Append `## Manager review` with `verdict: accepted | rework` and notes.
   - accepted → set `status: done` in the task file AND the board → release the next task.
   - rework   → set `status: ready` and append the fix list to the task file.
3. If the user asks for a change to an existing task → edit that task file in place.
   If it splits the work → create a NEW task file (e.g. T-014b-…) and mark the original superseded.
4. If the user gives a new idea → add it to `docs/BACKLOG.md` as a one-liner, then promote it
   into a quest/task when it is worth doing.
5. Keep quests honest: update `docs/quests/Q*.md` status + task table.
6. When a task comes back `blocked`, run the **error escalation loop (§12)**: reproduce the failure
   yourself, write your own diagnosis next to the worker's, then create a new task for the fix.
7. When a quest opens, write the task files for it (from `docs/tasks/_TEMPLATE.md`) before anyone
   starts. A task without a file does not exist.
```

**The manager must be able to verify a task it never saw built.** That is why every task states
`## Done when` as runnable commands. If a task has no runnable check, fix the task file first.

---

## 6. Task file format

```markdown
# T-0xx · Short title

- status: ready            # ready | in-progress | review | done | blocked
- quest: Qx
- depends: T-0yy, T-0zz   # or: none
- owner: -                 # session label
- updated: -
- files: path/a.py, path/b.tsx

## Goal
One paragraph. What "good" looks like.

## Context you need
Only what this task needs. No project-wide context.

## Done when
- [ ] `command` → expected result
- [ ] `command` → expected result

## Files you may touch
## Do not touch

## Notes / gotchas
Anything the next session must not trip over.

## Research notes
Findings cached while working (versions, URLs, quirks, provider facts).
DO NOT re-research these.

## Work log
- 2026-11-06 s-1412: did X, blocked on Y

## Report
### 2026-11-06 · worker s-1412
- changed: files touched, in one line each
- verified: command → actual result (paste the real output line)
- issues: what broke, what's left
- next: suggested next task

## Blocker                        (only when the worker is stuck — see §12)
### 2026-11-06 · worker s-1412
- failed: `command` → the actual error, pasted
- worker diagnosis: what the worker thinks is wrong
- tried: what was attempted
- needs: a decision | a new task | more info

## Manager diagnosis              (manager only — see §12)
### 2026-11-06 · manager s-1500
- reproduced: yes | no  → `command` → output
- worker said: their diagnosis in one line
- manager found: the manager's own diagnosis
- combined conclusion: where they agree, where they differ, and the truth
- root cause: one paragraph
- fix approach: what the fix is
- new task: T-0xx

## Manager review
### 2026-11-06 · manager s-1500
- verdict: accepted | rework
- checked: what the manager re-ran
- notes: required changes, if any
```

---

## 7. Status values

| status | meaning |
|---|---|
| `ready` | dependencies done, can be claimed |
| `in-progress` | a worker owns it right now |
| `review` | worker finished, **manager must verify** |
| `done` | manager verified, checks passed |
| `blocked` | can't proceed — reason must be written in the task file |

---

## 8. Canonical verification commands

Dev runs inside Docker so the Python version is identical everywhere.

```bash
# infra
docker compose up -d
docker compose ps
docker compose logs -f api
docker compose logs -f ai
docker compose logs -f web

# api (inside the api container)
docker compose exec api pytest -q
docker compose exec api ruff check .
docker compose exec api ruff format --check .
docker compose exec api alembic upgrade head
docker compose exec api alembic current

# ai (inside the ai container)
docker compose exec ai pytest -q
docker compose exec ai ruff check .
docker compose exec ai ruff format --check .
docker compose exec ai pytest tests/golden -q      # the golden gate - runs with NO api key
docker compose exec ai alembic upgrade head        # the AI service's own migration tree
docker compose exec ai alembic current
docker compose exec ai alembic downgrade base      # then upgrade head again

# a provider call, only with a key in the env
docker compose exec ai pytest -q tests/spike -k reasoning

# web
cd apps/web
pnpm lint
pnpm typecheck
pnpm build

# smoke
curl http://localhost:8000/api/v1/health
curl http://localhost:8001/health
```

A task's `## Done when` must use commands from this table (or a new one added to this file).

---

## 9. Repo map

```
gap-finder/
├── AGENTS.md                <- you are here
├── README.md
├── docker-compose.yml        <- postgres(pgvector) + redis + api + ai + web
├── .env.example
├── apps/
│   ├── web/                 <- Next.js (T3-style): pure REST client, no API routes
│   ├── api/                 <- FastAPI: sessions, uploads, SSE, janitor, delete-on-leave
│   └── ai/                  <- FastAPI + LangChain: manager/worker agents, queue worker
├── docs/
│   ├── PLAN.md              <- product spec + scope
│   ├── ARCHITECTURE.md      <- how the three services fit
│   ├── DATA_MODEL.md        <- the tables, fields, indexes, ownership
│   ├── API.md               <- endpoint contract
│   ├── AGENT_PROTOCOL.md    <- manager/worker protocol (runtime) + the two worlds
│   ├── SETUP.md             <- dev environment, env vars, troubleshooting
│   ├── DECISIONS.md         <- ADRs (why we chose X)
│   ├── BACKLOG.md           <- raw ideas inbox
│   ├── GLOSSARY.md          <- plain-language terms
│   ├── research/            <- cached research (read, don't re-search)
│   │   ├── README.md
│   │   ├── 00-versions.md
│   │   ├── 01-minimax-api.md
│   │   ├── 02-deepseek-api.md
│   │   ├── 03-langchain-v1.md
│   │   └── 04-pgvector.md
│   ├── quests/              <- Q0..Q4 milestone files
│   └── tasks/               <- one file per task + README.md board
├── data/                    <- runtime, gitignored: uploads/ artifacts/ logs/
└── scripts/                 <- dev.ps1, seed_catalog.py, eval runner
```

---

## 10. Where the truth lives

| Question | File |
|---|---|
| What are we building? | `docs/PLAN.md` |
| How is it put together? | `docs/ARCHITECTURE.md` |
| What are the tables? | `docs/DATA_MODEL.md` |
| What endpoints exist? | `docs/API.md` |
| How do the manager and worker interact? | `docs/AGENT_PROTOCOL.md` |
| How do I run it locally? | `docs/SETUP.md` |
| Why did we choose this? | `docs/DECISIONS.md` |
| What do the words mean? | `docs/GLOSSARY.md` |
| Which versions / provider quirks? | `docs/research/00-versions.md` … `04-pgvector.md` |
| What should I work on? | `docs/tasks/README.md` |
| What is the milestone? | `docs/quests/Q*.md` |

---

## 11. Current state

- **Q0 is built.** The repo is no longer documentation-only: the three services exist, the stack
  runs, the schema is migrated, and every version is pinned and proven.
- **The stack runs.** `docker compose up -d` brings up **five services** — postgres (pgvector
  0.8.7), redis, api, ai (all healthy) and web (running — it has no healthcheck).
  `scripts/dev.ps1` does it and prints the URLs; `scripts/check-env.ps1` proves every pin.
  **Q0 is complete** (T-001…T-006).
- **The api service is real** (T-003): settings, structured JSON logs with request ids, the error
  envelope, async SQLAlchemy, the `sessions` / `documents` / `session_audit` tables and their
  Alembic migration. `/api/v1/health` and `/api/v1/ready` check Postgres and Redis.
- **Sessions work** (T-010): `POST /api/v1/session` sets a 256-bit token in an httpOnly cookie
  (`SameSite=Lax`, `Path=/`, `Secure` in production) and the row stores only its **sha256**. A GET
  never creates a session. `POST /extend` slides `delete_after = now + TTL`; `DELETE` is a hard
  delete and is idempotent.
- **Uploads work** (T-011): a PDF/DOCX/TXT/MD lands in `data/uploads/{session_id}/{uuid}.{ext}` —
  the type comes from the **bytes**, never the name; the cap is enforced while streaming; the write
  is atomic (`.part` → `os.replace()`); the same bytes in the same session return the existing
  document; a bad type is `415`, too big is `413`, and **a rejected upload leaves nothing on disk**.
- **The privacy promise holds** (T-012): `DELETE /api/v1/session` and the beacon
  `POST /api/v1/session/end` delete the rows **and the session's whole folder**; the janitor sweeps
  expired and half-purged sessions every 60 s; one PII-free `session_audit` row survives
  (`sha256(sessions.id)` + counts). Nothing user-derived reaches the logs.
- **The ai service is real** (T-004): the same shape plus a lazy model registry
  (`model_for('manager'|'worker'|'worker_fast'|'judge')`) and the `llm_calls` ledger table. It owns
  **only** `llm_calls**.
- **The provider layer works** (T-020): redact → budget → call → **exactly one** `llm_calls` row.
  The PII is redacted before the provider sees it; a failed call records the error **class** only.
- **The parsers work** (T-021): PDF/DOCX/TXT → LangChain `Document`s with page + character offsets,
  with a **local Tesseract OCR** fallback for image-only PDFs and the quality flags
  (`has_text_layer`, `ocr_used`, `is_empty`, …). The parser refuses a file whose bytes contradict
  the claimed type.
- **The chunker and the store work** (T-022): deterministic, paragraph-aware chunks whose
  concatenation reproduces the parsed text exactly, with **global** offsets; the chunks live in
  `chunks` with a **NULL** `halfvec(1536)` and **no HNSW index** — the vector path is one dormant
  function that refuses while embeddings are off (`AD-007b`).
- **The queue works** (T-023): `POST /internal/jobs` → the **arq worker** (a compose service) →
  `done`, with a gap-free `job_events` ledger and an SSE stream (`id: <seq>`) that closes on the
  terminal event. A crashed worker's job is requeued **once** by the lease sweeper, then failed.
- **The profile chain works** (T-024): the parsed document → a validated `CandidateProfile` where
  **every claim cites a real span** — the model quotes, the chain computes the offsets. A quote that
  is not in the document, or a claim that is not in its quote, is a hard error; nothing user-derived
  reaches an exception or the ledger.
- **The requirements chain works** (T-025): the JD → a validated `Requirements` with the
  **required / nice-to-have** flags read from the JD's own wording, and every requirement cited —
  including the number: a claim of "10 years" is refused unless the quote says 10.
- **The runtime protocol works** (T-026): the manager plans → the `tasks` rows (the durable step
  list) → the worker executes **only its brief** → the manager verifies with a deterministic gate
  and decides (accept / revise / reassign / retry / split / escalate / skip, enforced by a database
  CHECK). `allowed_tools` is enforced **in code**, and the budget turns a runaway task into a
  `blocked` task with a diagnosis the next decision cites.
- **MiniMax's reasoning needed a fix** (T-027): LangChain's OpenAI converter **drops**
  `reasoning_content` between turns, so `ReasoningPreservingChatOpenAI` re-attaches it for every
  role. The live verdict is still **`unknown`** (no API key) — the spike skips loudly and the
  research note says exactly what is and is not known.
- **The two services can talk** (T-028): the ai service answers the api's
  `POST /internal/sessions/{id}/purge`, `GET …/usage`, `POST …/running` and `GET …/jobs`, so a
  session delete now clears **both** sides and the audit row carries the real job count — and the
  api's janitor **defers** a session whose job is still running (`AD-015`).
- **The browser can watch a job** (T-029): `POST /api/v1/jobs` → the ai's queue → the worker, with
  the progress streamed to the browser over SSE with a **resumable cursor** (`Last-Event-ID`). The
  api is a pure relay — it never reads the ai's tables (`AD-002`, `AD-005`).
- **The web app is real** (T-005, T-013): App Router + Tailwind v4 + TanStack Query, a typed client
  in `src/lib/api/client.ts` (**the only** file allowed to call `fetch` — the ESLint rule enforces
  it), types generated from the live OpenAPI spec, and a Next rewrite proxy so the browser calls the
  API same-origin. **Uploads are the exception** — they post straight to the API origin because Next
  truncates a proxied body at 10 MB (`AD-013`). The landing page has the upload zones, the JD
  paste/upload field, the privacy banner and the "End session" modal with the pagehide beacon.
- **Two Alembic projects, one database** (`AD-012`): `apps/api/alembic` uses `alembic_version`,
  `apps/ai/alembic` uses `alembic_version_ai`. Apply them separately.
- **Q1 · Upload & session is the open quest** (`docs/quests/Q1-upload-and-session.md`). **T-010 … T-017
  are done** (sessions, uploads, delete-on-leave, the web UI, the session lifetime, the status
  endpoint, the typed client, the wizard). The next task is **T-018** (the status page) — the last
  one in Q1.
- **A session has two clocks** (`AD-014`): an **idle deadline** (30 min, slid by the client's
  heartbeat) and a **hard ceiling** (2 h, moved by nothing). `POST /api/v1/session/heartbeat` slides
  only the first; the janitor sweeps on either. The client heartbeats **only on real activity**
  (pointer/key/scroll/touch, the analysis view, or a running analysis), throttled to one per 3 min.
- **`GET /api/v1/status`** is public and reports `api`/`db`/`redis`/`ai` as **states only** — never
  a URL, a DSN, a hostname or a port.
- **Q0, Q1 and Q2 are complete** (Q2 closed 2026-11-12 with **T-029b**, the worker's **real
  handler**, and **T-029c**, the chains' **one repair pass** — a live analysis no longer dies on a
  single bad model turn, and the chains' strictness does not move on the retry).
  **Q3 is complete** (2026-11-15): T-030 … T-035, every task verified by the manager — the
  catalogue (350 skills, 203 courses, no dead links), the matcher, the score, the report row and
  the learning plan, and the gate (six checks, **one** repair pass, the doubt made visible).
  **Q4 is closed** (2026-11-16) — every task verified by the manager: the report page, the
  download, the `/ops` page, the golden dataset + CI, the production overlay + runbook (and its
  three sharp edges), and **T-046** ("New JD": the same resume against another job description —
  one upload, two analyses, the list with each score and band). **T-044** (the live search) stays
  **optional** and is parked in the backlog until there is a search key.
  **Q5 is open** (2026-11-16) — *Truth & clarity*, born from a **real** failure: a user's PDF resume
  died four times in a row and the cause was ours, not the model's. (1) The **quote locator**
  matched exactly, so a correct quote from a **wrapped** PDF line — and an em dash — was rejected as
  *"not in the document"*; (2) the **profile prompt** told the model to *"normalise skill names"*,
  which contradicts the validator that wants the claim inside its quote (the JD prompt says the
  opposite: *"keep skill names as written"*); (3) **one unsupported item out of ~15 killed the whole
  analysis** after two calls and ~14 500 tokens. Two unrelated models produced the **same**
  rejected claim on the same document ⇒ the prompt is the driver. **T-047** and **T-050** are both
  **done**: the locator tolerates a wrapped line, an em dash, a **bare line break** and a
  letter-spaced heading; an unsupported item is **excluded and named** in **both** chains; the
  **years claim** is resolved **in code** when the model's quote does not locate (the chain cites
  the document's own line that states the number — the code computes, the model explains); and the
  repair prompt names the failed claim and asks for quotes copied *character for character*. **No
  single item can end an analysis now** — the manager's live check: five consecutive extractions of
  a resume-shaped document, five completed, zero failed. **T-048** is **done**: the report carries the
  matcher's **fourth bucket** from both sides (with the document's own span), the chains' **warnings**
  and the catalogue's size — and the page says it in the project's own voice (*"outside our
  catalogue"*, *"not counted as a gap"*, *"we can't score it"*), with the score header stating its
  own denominator (*"Scored 4 of the 7 requirements we could resolve."*). **Nothing the product
  cannot place or cannot evidence is invisible any more.**
  **T-049** is **done**: the loader answers its three questions continuously — the **current step
  pulses** (only the current one), the finished ones are quiet, the **stall** says *"Still working on
  extract_profile — this step takes a while."*, the **stage count** ("step 2 of 6") sits beside the
  percent (the percent is not time), the bar **moves and shimmers** instead of jumping, the
  **skeleton of the report that is coming** is on screen in the same frame (nothing jumps), and a
  **failure keeps the whole trail** and names the step it died in (*"It stopped at extract_profile —
  Extracting your experience."*).
  **T-051** is **done**: the **running code is the repository's code** (compose keys a `build:`
  service on the image *name*, so `up -d` never replaced a stale container — that is how the worker
  ran a pre-fix image for a day). `scripts/check-drift.ps1` **proves** it (the repository against
  the running container and the image, and the `ai` against the `worker`), it **fails** when the code
  moves, and both `dev.ps1` and `release.ps1` recreate what they build and run it. A failed job
  leaves a **rendered** trace — the job id, the step it died in and the error class, never the
  message. **T-052** is **done**: a `queued` row is not evidence of a message, so the **queue is the
  authority** — the sweeper notices a job whose message is gone, re-enqueues it on a **fresh** arq
  id (the old one can block recovery for a day) and, when there is no budget, ends it with a fixed
  sentence (*"The analysis could not start because the queue lost the job."*). **Q5 is closed.**
  **The dev stack is one command**: `copy .env.example .env`, fill the two keys, `./scripts/dev.ps1`
  (build → migrate both trees → seed the catalogue → start → wait).
- **Q6 · Exact & fast is open** (2026-11-18, `docs/quests/Q6-exact-and-fast.md`) — **every task
  is done** (T-060…T-080, every one verified by the manager); what is left is the **switchover** and
  the **under a minute** line, which are **Q7's** (see below). The quest that makes the report
  **provably correct** and **under a minute**. It came out of a planning pass, not
  a failure: an analysis takes **~5 minutes** and the time is **decode**. Three findings: (1) the
  document is ~3 000 tokens — about **1 % of a reasoning call** — so chunking or embedding it moves
  nothing; **the number of reasoning calls is the clock**; (2) the chain asks the model to quote the
  document *"character for character"*, and the four-pass locator, the exclusion policy, the repair
  pass and the `warnings` channel **all exist to catch the model's copying mistakes** — a model that
  *names* the claim and code that *finds* the span cannot make the mistake; (3) two **silent false
  gaps** live today — the input is truncated at `profile_max_chars = 12000` (a long CV's tail is
  never extracted) and the catalogue's alias coverage is ~90 % (today the model's understanding
  absorbs the missing 10 %; without it they become false gaps). **The score, its six factors and its
  three bands do not change** (`AD-006`). The rule: **discovery needs completeness; retrieval
  optimises for relevance — never let a retriever decide what a gap is** (the vector path stays
  parked; there is no embedding provider, `AD-007b`). **T-060 is the gate**: it measures the real
  per-step latency out of `llm_calls` and the catalogue's real coverage, and **no pipeline change
  starts until it reports both**. The briefs are T-060 … T-071; the branch is
  `feature/q6-exact-and-fast`. **T-060 is done** (2026-11-18): the coverage gate holds at
  `350/350 skill terms = 100 %` (`>= 97 %`, zero undocumented misses) and it **bites** (removing an
  alias fails it); the measured baseline is `4m 32s` mean / `4m 53s` p95, **99 % model time** — and
  the manager's own re-measure of a 1062-char CV gave `1m 26s` with the **same shape**, so the
  latency is a **band (≈1½-5 min)**, not a constant.
  **T-063** is **done**: the budget is a **section**, not a character count — a long CV is read whole
  (12 000 → 48 000 characters; T-060 measured the document at ~1 % of a call, so the *unit* was the
  fix, not the number), a cut lands **between sections** or **between lines** so a claim is never
  halved, and what went unread is named in the unit it was dropped in (`document_unread:…`). The one
  gap: the **page** still drops that warning (the chain, the payload and the Markdown carry it) →
  **T-072**. **T-062** is **done**: the sections are found by shape (title case counts, and the
  detector invents none), carried across pages, and **shown to the model** — a live extraction now
  puts *"Senior Backend Engineer"* in `roles` instead of quoting it as a skill (the T-047 trap).
  **T-064** is **done**: the catalogue and a document in, a profile-shaped result with an **exact
  span** for every item out — no model, no vector, no pipeline change. The scan is faithful
  (every span is the document's own slice, character for character; two runs are byte-identical;
  `"K8s"` resolves through the alias table) and it **over-fires on ordinary prose** on purpose —
  the scan is the *evidence*, and T-066's triage + T-067's "two signals, one verdict" are where a
  false match dies (the manager measured six false positives in one paragraph of plain English and
  put the measurement in T-066's notes). **T-065** is **done**: a requirement the catalogue cannot
  name is **searched with the JD's own words** — so it is a gap only when the document genuinely
  does not name it, and a **question** when the JD's wording is a description rather than a name
  (*"one word is a name; a phrase is a description"*). The token fallback stays narrow (`"C"`,
  `"R"`, `"go"` are never search terms), so a false gap cannot happen.
  **T-066** is **done**: the spans a rule cannot read are marked by **deterministic** triggers (a
  negation word, a capitalised employer name, a title word — with *"not only"*, *"not sure"* and
  *"notable"* excluded), and **one small call** judges exactly those — the manager measured **109
  characters** of items for a **34 478-character** document, and a CV with no ambiguous span makes
  **no call at all**. A denial **drops the claim and names it** (never guessed), and the verdict is a
  **strength** (`evidenced` / `mentioned` / `negated`) stored with the span. The payload carries
  `judgements` and `docs/API.md` §4 documents it; **nothing shows them yet** → **T-073**.
  **T-068** is **back with the worker** on one item: the JD model now names the **line** instead of
  copying a quote — the copy-paste failure class is gone **by construction** ✓ — but the model is
  asked to *count* the lines, and the reasoning it spends doing that (2.5x) is why the call's total
  output tokens did **not** fall even though its answer shrank 46 %. The **code** builds that text,
  so it should **number** the lines it shows and the model should read the number off — then the call
  is cheaper than the old one *and* the miscount class disappears. The manager's own measurement
  also caught a defect: a model that lists a requirement **twice** doubles the report's counts
  (*"matched 2 / missing 2"* for one skill) → **T-074**.
  **T-068** is **done**: the JD model **never copies text** — it names the **line**, and the **code
  numbers the lines it shows** so the model *reads* the number instead of counting one (the numbered
  prompt strips back to the document **byte for byte**). The manager measured the same JD: the
  ledger's output tokens fell from **4693** (the counting version) to **3277** (−30 %), and every
  requirement's span carries its own name. A requirement the model omitted is **added and named**,
  and the reference stays a *hint* (the code searches the document when the name is not on the line).
  **T-067** is **done**: two signals, one verdict — the JD's own wording decides, and a **misread
  context never overrules the model**. The flag scan now takes the **nearest** heading, including a
  colon-ended one the detector skipped (a JD's mixed-case *"Nice to have:"*), and a heading with no
  flag wording stops the inheritance. The manager reproduced the defect first (a requirement under
  *"Nice to have:"* was read as required) and proved it fixed.
  **T-069** is **blocked, reproduced and reissued**: the worker re-recorded the golden dataset over
  the scan's output and the gate **fails** (`label_agreement` **0.682**, `checks_agreement`
  **0.864**, **9 of the 22 pairs** disagree). The manager reproduced every number exactly. The cause
  is **one thing**: the scan emits the matched **term** as the evidence, so the evidence carries no
  **context** — the **year** of a certification (`freshness` can never see it → every held
  certification fails), the **issuer** (a phantom skill → a false gap), a **name the canonicaliser
  can resolve** ("REST APIs"), a **certification the catalogue cannot name** (it vanishes → the
  gate reads "met" → the score goes **up**), and the **seniority input** (`roles` is empty by
  T-064's rule → the penalty vanishes → the score goes **up**). Five fix briefs are on the board:
  **T-075** (the date), **T-076** (the issuer), **T-077** (an unnamed certification is **never**
  counted as held), **T-078** (a resolvable name), **T-079** (an input we do not have may never
  **raise** the score). Two rulings: the **conservative direction wins** (the gate stays binary and
  the formula does not change, `AD-006`), and a hand label that the **document's own text**
  contradicts **may** be corrected — with every correction **named in the baseline's decision
  block**.
  **T-075** is **done** (accepted 2026-11-24 after one rework): a held certification's span now
  carries the date the document states next to the name — the parenthetical (`(2024)`, `(Issued
  2024)`, `(Mar 2024)`), the phrase (`in 2019`, `issued 2019`, `certified in 2024`), the **dash**
  (`- 2023`, `– 2023`, `— 2023` — the bullet-list form, and the em dash of T-047) and the comma
  (`, 2023`), with the bracket re-closed *after* the date so a date written inside the name's own
  bracket leaves `… (AZ-104, 2023)` balanced. The guards hold: an **expiry**, a **range**, a bare
  year and a date in the next sentence are never taken, because the `freshness` check reads the
  **last** year and an expiry would make a stale certification look current; an undated one still
  fails. `| 2023`, `Awarded 2023` and `received in 2023` are a **named limitation** (they fail
  conservatively). The manager's own probe measured `checks_agreement` **0.864 → 0.955** (21/22),
  with pairs **03** and **14** out of the disagree list and pair **19** still failing `freshness`;
  the tests bite (disabling the extension fails 13 of them).
  **T-076** is **verified and sent back for one fix**: the **requirement** side is right — the
  vendor inside a certification's name is no longer a skill requirement (pair 13's `missing` is now
  `[]`, its score **100.0**, `label_agreement` **0.636 → 0.682**, pair 13 out of the disagree
  list), the credential still reaches the gate, a technology named **separately** is still a
  requirement, and `Kubernetes` inside the CKA name still counts. But the scan cannot tell a **job
  description** from a **resume**, and the rule was applied to **both**: on the **profile** side the
  vendor inside the certification's name is **evidence the candidate uses the technology**, and
  deleting it creates a **false gap** — the CV *"Holds the AWS Certified Solutions Architect -
  Associate"* shows no AWS at all, so a JD that asks for *"Amazon Web Services experience"* tells the
  candidate to learn what they already have. It is invisible in the 22 golden pairs (no pair's CV
  names a credential whose issuer is a skill), and the live product is safe today (the scan's only
  in-app caller is the **JD** side), but **T-069's re-record measures the scan-as-profile path** —
  so the suppression has to become the caller's decision before that baseline is written.
  **T-076** is **done** (accepted 2026-11-25 after one rework): the vendor inside a certification's
  name is **not a requirement** on the requirement side (pair 13's `missing` is now `[]`, its score
  **100.0**, `label_agreement` **0.636 → 0.682**, pair 13 out of the disagree list) and **is
  evidence** on the profile side (holding the AWS certification *is* AWS experience) — the
  suppression is now the **caller's** decision (`scan_document(..., suppress_issuer_skills=False)`
  by default, `True` at the one in-app call site, the JD side). The manager's own probe, on both
  sides: the false gap is **gone**, `Kubernetes` inside the CKA name stays on both sides, the
  credential reaches the gate on both sides, and all **93** spans in the 22 pairs are still the
  document's own slice.
  **T-077** is **verified and sent back for one fix**: the **report layer** is right — a credential
  the catalogue cannot name is **named** (the unmapped bucket + the warnings), is **never held**, and
  a catalogue credential behaves exactly as before; the worker's own regression (the first pass put
  the question in `MatchTable.unmapped` and turned the recorded gate red) was found, reported and
  reverted, which was the right call. The scan probe confirms it: `checks_agreement`
  **0.955 → 1.000**, glue `label_agreement` **0.682 → 0.727**, pair 20 out of the disagree list.
  But two things are not right. (1) **The score still reads "met"** for a credential nobody
  checked: the pipeline passes `held_certifications` straight from the profile, so a CV that
  *claims* an unverifiable credential gives `cert_gate = 1.0` while the report says
  `held: False` — **the product now contradicts itself**. The fix is at the call site
  (`services/pipeline.py`), not in `scoring/**`; the brief's file list was the manager's defect and
  is amended. (2) **The wording scan invents credentials out of prose** — *"This certificate"*,
  *"Our Certificate"*, *"Her certification"* and the plural *"Certified Kubernetes
  Administrators"* each become a credential that can never be held: the candidate loses **10 to 37
  points** and a band. It is dormant today (no in-app caller reads `scan.certifications`) and the
  22 pairs are clean (exactly one wording credential — pair-20's genuine one), which is why only a
  prose probe finds it.
  **T-077** is **done** (accepted 2026-11-25 after one rework): a credential the catalogue cannot
  name is **named** (the unmapped bucket + the warnings), is **never held**, and is now **never
  scored as held** — the pipeline builds the certification report **before** the scorer and feeds it
  the report's own held entries, so the score and the report say the same thing (measured:
  `cert_gate` **0.0**, score 71.7). The wording scan invents **no** credential out of prose: a
  credential must be a **name** (a proper-name word besides the credential word, no determiners or
  pronouns), and a plural of a catalogue credential is recognised as **that** credential — the three
  pure-prose sentences leave the score and the band untouched (100.0, *strong*), and the corpus
  still finds **exactly one** wording credential, pair-20's genuine one.
  **T-078** is **done** (accepted 2026-11-25): the scan's profile names a skill by its
  **canonical** (`rest-api`), never by the display spelling (`REST APIs`, which the canonicaliser
  refuses) — so the matcher can place every profile skill (**90** skills across the 22 pairs, **0**
  unresolved), while the document's own words stay in the `term` and the span. The scan's **shape
  contract** is written down in three places (the module docstring, `profile_from_scan`'s
  docstring and `schemas/profile.Certification`): the chain's `name` is a quote and the chain's
  `require_in_quote` rule applies to it; the scan's `name` is the catalogue's **display label** and
  the **evidence span** is the citation. The scan probe: the glue path's `match_recall`
  **0.983 → 1.000**, `label_agreement` **0.727 → 0.773**, and **pair 01 leaves the disagree
  list** — the scan's disagreements with the labels are now down to the five pairs the manager
  already ruled on (04, 21 wrong labels; 15's label is the outlier; 05 and 22 the known `unmapped`
  limit).
  **T-079** is **done** (accepted 2026-11-25): an absent **seniority** input is no longer a free
  pass — `seniority_delta` returns `None` when the profile states no role at all, and the scorer
  resolves it to the **worst case** (+1) instead of a silent 0, so a candidate nobody judged can no
  longer score **higher** (the scan probe: pair-10 `71.7 → 61.7`, the recorded score exactly). The
  scan's own **level** is used when it found one — no role is invented — and a profile **with**
  roles scores exactly as today. The formula, the weights and the bands are untouched (`AD-006`).
  One recorded pair moves: **pair-07 `30.0 → 20.0`** (downward only; the baseline's per-pair scores
  are a record, not a gate). **T-080** carries the finding: the page still states *"Seniority delta
  **+1** — under the job's level"*, a claim the analysis cannot back, and the web does not render
  the warnings at all.
  **T-069** is **done** (accepted 2026-11-25): the golden gate now measures the **scan's own
  output** (`golden-v2`) and the chains' old recording stays as the **contract** for the
  deterministic surface, pinned by SHA-256. Five metrics hold at **1.000** and `label_agreement` is
  **0.909** (20/22) — the honest floor, on pairs **05** and **22**, the known `unmapped` limit; the
  labels were **not** weakened to hide it. The three **label corrections** (04, 15, 21) are named in
  the baseline's decision block, and the manager's own `git diff` proved they are the **only** labels
  that moved (no document, profile or requirements set moved). All three deliberate breaks bite —
  the manager ran them all, on a different pair than the worker used: the extraction broken
  (`match_recall 0.983 < 1.000`), the metric floor moved (`label_agreement 0.909 < 1.000`), the
  dataset shrunk (`22 pairs, the baseline recorded 23`) — each exits 1, and the restore exits 0.
  **T-070** is **verified and sent back for one fix**: the **surfaces** are right — `/admin/usage`
  and the api's relay carry the scan's `scan` block (counts and ratios only; a zero denominator
  reads `null`), the table holds **integers only** with the ordering as a CHECK constraint (the
  privacy promise is in the schema), the ops page renders the section and keeps the spend and
  latency tables (*"unknown (no price table)"* ✓), the loader's six stages are the pipeline's own
  `emit` names, the stall threshold is **8 s** against a **26 s** job, and a queued job reads
  *"step 1 of 6"* instead of *"step 6 of 6"* — but **the writer has no production caller** (the
  manager's own grep: only the definition, the model and the endpoint), so the page reads zeros
  forever; and the **purge does not delete the new table's rows** — a session-derived row must go
  with its session exactly as `llm_calls` does (`AGENTS.md` §2.7). The brief's file list was the
  manager's defect (the third time): `services/pipeline.py` and `services/session_endpoints.py`
  are now in scope.
  **T-070** is **done** (accepted 2026-11-26 after one rework): the writer now has its production
  caller (one call in `services/pipeline.py` after the match table is built) and the purge takes the
  rows with the session (a session-derived row must not outlive the document it describes,
  `AGENTS.md` §2.7). The manager's own live proof: the product's writer stores a row, `/admin/usage`
  and the api's relay show it **identically**, the purge leaves **0** rows for that job and the
  endpoints fall back to their previous counts. The counts are **counts only** — a zero denominator
  reads `null`, and every column of the table is an integer with the ordering as a CHECK
  constraint. A **pre-match** failure keeps no row (there is no scan to describe) and a
  **post-match** failure keeps a complete one (the scan happened; the ledger keeps a failed
  attempt's calls the same way).
  **T-071** is **done** (accepted 2026-11-26): the report ships with **no** narrative call — the
  deterministic, band-aware prose (`fallback_narrative`) — and with **no** critique call; the model's
  prose is a late polish on the new **`manager_fast`** role (`minimax/minimax-m3`, the fast MiniMax
  that `.env` configured and the registry never built), and the critic's verdict lands **after** the
  response and moves **no** number (the score, the band and the six factors are byte-identical; only
  `failed_checks` and `low_confidence` change ✓). Both late calls run in the worker **after** the
  `done` event, a late failure is logged **by class** and never fails a finished job, and the purge
  race is covered (the late pass never resurrects a purged report and takes its own ledger rows with
  it) ✓. The page sees the late updates — the report view polls every **1.5 s** ✓.
  **The stack was stale when T-071 arrived**: the worker committed without rebuilding, so the `ai`
  and `worker` containers ran the **old** image and its reported "484 passed" was the old suite. The
  drift check caught it, the manager rebuilt (`docker compose build` + `up -d --force-recreate`), and
  the real number is **500 passed, 9 skipped** ✓ — **run the drift check before believing any number
  a worker reports** (the T-051 trap again).
  **T-072** is **done** (accepted 2026-11-26): the report page now says **what the analysis did not
  read** — a quiet, separate section ("What we did not read") that is **not** an item in the
  exclusions list ✓, names **which document** it was (the resume or the job description) ✓, quotes
  the chain's own sentence **verbatim** (the payload's `warnings` are the contract) ✓ and reserves **no
  space** in the common case ✓. The manager's own probe, against the chain's own sentences (not the
  worker's fixtures): *"We did not read 1200 characters of your resume: the end of the section
  'Skills' in your resume was not read"* ✓; two documents cut → **two** notes ✓; the exclusions are
  still counted on their own ✓. One pre-existing wart is filed in the backlog: the **download** prints
  the same lines raw under *"Claims we could not support"* — the brief's "the Markdown is correct"
  was the manager's ruling, made without reading the builder.
  **T-073** is **verified and sent back for one fix**: the **judged** rows are right — *evidenced*
  and *mentioned* are two different sentences ✓ ("Mentioned — your document only names it; this
  does not prove you used it." ✓), the page shows the **document's own span** ✓, a negated claim
  is **not** presented as a match ✓, the only-mentioned count sits beside the score ✓ ("1 matched
  skill was only mentioned in your document") ✓, a report with no judgements renders exactly as
  today ✓, and the **Markdown download** carries the judgement ✓. But the **reason** a claim was
  excluded never reaches the user: the payload's `warnings` carry it ✓ ("Excluded 'Terraform' from
  skills: the sentence around it denies it (negation).") and the page **drops it** ✗ — so the reader
  is told *"We could not support 1 claim in your resume"* ✗, which is **false** for a claim the
  document **refuted** ✓. The view model's `excluded` list is dead code too: nothing renders it and
  the payload never carries a negated judgement (the ai drops the claim before it can match).
  **T-073** is **done** (accepted 2026-11-26 after one rework): the report says **how strongly** a
  match is supported ✓ (*evidenced* / *mentioned* are two different sentences ✓, with the
  document's own span ✓, the only-mentioned count beside the score ✓, a report with no judgements
  unchanged ✓, the Markdown carries it ✓) **and why a claim is not in it** ✓ — the chain's **own**
  reason is kept and shown ✓ ("the sentence around it denies it (negation) — never used" ✓), a
  **denied** claim gets its **own** line (*"Your own words rule out 1 claim in your resume — we did
  not count it as a match."* ✓) and is never called one we "could not support" ✓, and the dead
  `excluded` list is **gone** ✓ (the payload never fills it — the ai drops a negated claim before it
  can match) ✓.
  **T-074** is **verified and sent back for one fix**: the de-duplication is **right** — one row per
  canonical name with the **first** row winning ✓ ("Kubernetes" merges into "K8s" ✓), the counts
  follow (**matched 1 / missing 1**, not 2/2 ✓), the repetition is **named** ✓ ("Listed 'Python'
  twice in the job description; counted it once." ✓), the four buckets stay a **partition** ✓, the
  warning appears **exactly once** ✓ (the chain owns it ✓, the matcher is a silent safety net ✓), and
  **two different unnameable questions stay two** ✓. But the tree carries **four** lint errors from
  **T-071's** commit ✗ (two import blocks and two long lines ✓ — formatting only ✓) and **CI runs
  `ruff check .`** ✓, so the build is **red** ✗ and this task's own ruff box cannot be met ✗.
  **The manager owns half of it**: T-071's review claimed "ruff clean" ✗ because that check ran
  against the **stale image** ✓ — the same trap ✓ — and T-071's review has been **corrected in
  place** ✓. The fix (three lines ✓) is in T-074's rework ✓, and the warning must also be true when
  the JD spells the requirement two ways ✓ ("Listed 'K8s' twice" ✗ when it says "K8s" once and
  "Kubernetes" once ✓).
  **T-074** is **verified; one item is left** (rework R2): the de-duplication is **right** — one row
  per canonical name with the **first** row winning ✓ ("Kubernetes" merges into "K8s" ✓), the counts
  follow (**matched 1 / missing 1** ✓), the repetition is **named** ✓, the four buckets stay a
  **partition** ✓, the warning appears **exactly once** ✓, and **two different unnameable questions
  stay two** ✓. The warning is now **true in every case** ✓ — two spellings are named as two
  spellings ✓ (*"listed more than once, as 'K8s', 'Kubernetes'"* ✓) and the same spelling repeated
  still says *"twice"* ✓ — and the four lint errors from T-071 are **fixed** ✓ (`ruff check .` is
  green ✓). What is left is **one** file that `ruff format --check .` would reformat ✓
  (`app/services/pipeline.py` ✓ — T-071's late-pass block ✓, pure reflow ✓): the worker reported it
  and left it alone ✓ (per your direction ✓), and the manager **amends** the scope ✓ rather than
  re-split a task for three lines ✓ ✓.
  **T-074** is **done** (accepted 2026-11-26 after two reworks): a requirement listed twice is
  **one row** ✓ (the first row wins ✓, the canonical name is the identity ✓, two *different*
  unnameable questions stay two ✓), the **counts follow** ✓ (matched 1 / missing 1 ✓, not 2/2 ✓),
  the repetition is **named** ✓ and the name is **true in every case** ✓ (*"listed more than once, as
  'K8s', 'Kubernetes'"* ✓ — the same spelling repeated still says *"twice"* ✓), the warning appears
  **exactly once** ✓ (the chain owns it ✓, the matcher is a silent safety net ✓), the four buckets
  stay a **partition** ✓, and the tree is **lint-clean and format-clean** again ✓ — so the **CI gate
  is green** ✓ ✓.
  **T-080** is **verified and sent back for one fix**: the page no longer states a seniority it did
  not read ✓ — the factor row says **"not read"** ✓ with the payload's own sentence (*"We could not
  read your title, so the score does not give you the benefit of the doubt."* ✓), the common case is
  unchanged ✓, the **download** carries the same line ✓ (and never prints the machine flag ✓), and
  the **narrative** is told the fact ✓ (*"do not call them under-level or invent a reason for
  experience_fit"* ✓). The flag rides on the **result**, not the factors ✓, so the six factors and
  the golden contract's fingerprint are **byte-identical** ✓ (the worker found that the hard way ✓
  — the first attempt put the flag in the factors and the pinned fingerprint failed ✓). What is left:
  **`docs/API.md` §4 still documents the old contract** ✗ (*"`factors` carries the four scored
  components plus the two raw deltas"* ✗ — it now carries a third ✓) ✗, and the experience_fit's row
  should point at the same limitation ✓ instead of leaving the user to work out that the half came
  from our blindness ✓.
  **T-080** is **done** (accepted 2026-11-26 after one rework): the report no longer claims a
  seniority it did not read ✓ — the factor row says **"not read"** ✓ with the payload's own sentence
  ✓ (*"We could not read your title, so the score does not give you the benefit of the doubt."* ✓),
  the **experience_fit** row points at the same blind spot ✓ (*"Half of this comes from the title we
  could not read — see the seniority row."* ✓), the **download** quotes the same line ✓, the
  **narrative** is told the fact ✓, and **`docs/API.md` §4 documents the new keys** ✓ (`seniority_note`
  ✓ and the `factors.seniority_unread` flag ✓ — *"a note about an absent input, not a seventh
  scored factor"* ✓). The flag rides on the **result** ✓, so the six factors and the golden
  contract's fingerprint stay **byte-identical** ✓ ✓.
- **Q3 · Matching & score is complete** (`docs/quests/Q3-matching-and-score.md`): **T-030** (the
  skill catalogue) → **T-030b** (the course and certification coverage) → **T-030c** (the missing
  common skills) → **T-031** (canonicalisation + the matcher) → **T-032** (the score) → **T-033**
  (the gaps + the certs + the wiring) → **T-034** (the learning plan) → **T-035** (the self-check
  gate) — all **done**.
- **Q4 · Report & polish is closed** (`docs/quests/Q4-report-and-polish.md`) — every task verified
  by the manager: **T-040** (the report page) → **T-041** (the download + "End session") → **T-042**
  (the `/ops` page) → **T-043** + **T-043b** (the golden dataset + CI) → **T-044** (the live search —
  *optional, parked*) → **T-045** + **T-045b** (the prod overlay + the runbook + its sharp edges) →
  **T-046** ("New JD").
- **Q7 · The local path is open** (2026-11-26, `docs/quests/Q7-local-model.md`, **branch
  `feature/q7-local-model`**, cut from the Q6 HEAD) — **the product answers with no paid provider**.
  The user's local-model work lives here; **`feature/q6-exact-and-fast` is untouched and can be
  switched back to** (`git switch feature/q6-exact-and-fast`). **Q6's last acceptance line is Q7's
  first task.** Tasks: **T-081** (**done** 2026-11-26 after one rework: the live path uses the
  deterministic scan — no `extract_profile`/`extract_requirements` in `llm_calls`, no model is
  asked to extract, nothing is silently guessed; **and T-081 R1 reuses T-066**: a claim a rule
  cannot read — a negation word, an employer, a title word — is **not counted as held** and is
  named in the payload's `warnings`, conservative when no judgement can answer, no model call
  added, `golden-v2` still passes), **T-082** (**done** 2026-11-27 after one rework: the
  provider layer speaks to a local OpenAI-compatible endpoint — a local host gets **neither**
  `reasoning_effort` nor `thinking` (the exact request body is asserted), the reasoning channel is
  read in **four** shapes and put back under the same key, no key is needed, `provider` records what
  was **actually** called (`local`, never a paid provider), `.env.example` + `SETUP.md` document the
  switch both ways, PII redaction unchanged; **and T-082 R1** logs a failed late polish **by class
  only** (`late_polish_failed job=… error_class=…` — never the message or the facts, proven with a
  marker in the message *and* the gaps — and the comment now states the measurement: Ollama
  **ignores** unknown fields, 200), **T-083** (**done** 2026-11-27: the late pass must not hold the
  worker - `run_late_checks` is scheduled as a **detached task** and `process_job` returns at once
  (the `done` event is emitted first; a strong-reference set keeps it alive; `drain_late_checks()`
  drains it in tests), a late failure still never fails a `done` job and is logged by class only,
  `_drop_late_rows` still clears the purge race, one ledger row per late call, no number moves;
  **and** `LeaseHeartbeat`'s beat becomes a conditional `UPDATE … WHERE status = 'running'` - the
  known `test_a_long_handler_keeps_its_lease` flake's root cause, assertion unchanged).
- **The stack is decided:** Next.js (T3-style) + FastAPI + SQLAlchemy 2 async + Alembic +
  PostgreSQL 17 with **pgvector** + Redis 7 + LangChain v1 (`create_agent`, middleware) + Docker
  Compose. Local disk for files. No S3, no MinIO, no third-party observability.
- **The two models are decided:** manager = **MiniMax** `MiniMax-M3.1-Flash`, worker = **DeepSeek**
  `deepseek-v4-pro` / `deepseek-v4.1-flash-1017`. **Both are reached through OpenRouter**
  (`https://openrouter.ai/api/v1`) with **one token** — the slugs are `provider/model`
  (`minimax/minimax-m3.1-flash`, `deepseek/deepseek-v4-pro`). Both OpenAI-compatible, so one
  provider implementation covers both. The base URL needs the `/api` prefix — the bare `/v1`
  returns OpenRouter's **website** with a `404`. See
  `docs/research/05-minimax-reasoning-round-trip.md`.
- **Known open items** (do not re-derive them):
  - **Embeddings are OFF in v1** — no provider serves them here. The app runs **keyword + alias**
    matching only (that is T-031's matcher) until an embedding provider is chosen
    (`AI_EMBEDDING_*` in `.env.example`). The vector path is one dormant function.
  - **Courses/certifications come from a local catalog in v1.** Live web search is T-044 and needs a
    search API key.
  - **The catalog seed covers software engineering + data/analytics** (~300 skills) — **T-030**.
  - **The cost table is `0` ("unknown")** — the prices are per **model**, not per role (the flash
    model is ~40× cheaper than the pro one), and the user will price them later.
  - **`llm_calls.provider` is role-based for remote providers** — a call is still recorded as
    `minimax`/`deepseek` by role, so an OpenRouter call is recorded under the model's maker
    (flagged for T-045). **Since T-082** a **local** endpoint is recorded as `local`, and the model
    is the one actually served (`qwen3-coder-32k:latest`), never a paid provider's name.
- **The research from the planning sessions is cached** in `docs/research/` — read it, don't re-search.

---

## 12. Error escalation loop (worker error → manager diagnosis → new task)

Nothing gets hand-waved. When something breaks, it goes through this loop.

### Step 1 — Worker reports the failure
The worker does **not** fix it outside the task's scope and does **not** fake a pass. It appends to the
task file:

```markdown
## Blocker
### 2026-11-06 · worker s-1412
- failed: `command` → the actual error, pasted
- worker diagnosis: what the worker thinks is wrong
- tried: what was attempted
- needs: a decision | a new task | more info
```

Then sets `status: blocked`, updates the board row to `[!]`, and **stops**. The blocker report is the
deliverable this time — a clean blocker beats a messy half-fix.

### Step 2 — Manager reproduces it, independently
Never accept the worker's diagnosis on trust. Run the failing command yourself, read the actual code,
and form your own diagnosis. If you cannot reproduce it, say so — do not guess.

### Step 3 — Manager writes the combined diagnosis
In the same task file:

```markdown
## Manager diagnosis
### 2026-11-06 · manager s-1500
- reproduced: yes | no  → `command` → output
- worker said: their diagnosis in one line
- manager found: the manager's own diagnosis
- combined conclusion: where they agree, where they differ, and the truth
- root cause: one paragraph
- fix approach: what the fix is
- new task: T-0xx
```

### Step 4 — Manager creates a new task for the fix
- **A real file**: `docs/tasks/T-0xx-<slug>.md`, created from `docs/tasks/_TEMPLATE.md`.
- It has a goal, runnable `## Done when` checks, a `files:` list, and `depends:` pointing at the task
  that exposed the bug.
- Link it from `docs/tasks/README.md` (board row + error log) and from the original task file.
- The original task stays `blocked`, or is closed as `done` if the bug turned out to be outside its
  scope. It is never silently left `ready`.

### Step 5 — Worker fixes it
The worker picks up the new task, fixes the bug, appends its report, and sets `status: review`. The
manager verifies it like any other task — and then closes the loop by appending the outcome to the
original task's `## Manager diagnosis` section.

### Rules
- The worker's diagnosis is **input**, not truth. The manager's own reproduction decides.
- Where the two disagree, the manager says so explicitly and shows the evidence.
- "Not reproduced" is a legitimate outcome — record what was tried and move on. Guessing is not allowed.
- Every failure gets a task id, so the error log in `docs/tasks/README.md` stays countable.
- The same loop applies when the *manager's own* verification fails: the manager writes the diagnosis
  and creates the fix task.
