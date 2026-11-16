# gap-finder

Upload a **PDF/DOCX/TXT** and a **job description** → get back what is missing, what to learn,
which certifications apply, and how strong the fit is.

> **Nothing is stored.** The session and your file are deleted the moment you leave.

## What you get

| Page | What it is |
|---|---|
| `/` | the wizard: upload a resume, paste or upload a job description, analyse |
| `/analysis/{id}` | **the report** — the match score and its band, the matched / gaps / extra split, and four tabs: **Gaps** (each one with the JD quote and the resume quote it came from), **Learning plan** (courses, order, prerequisites, hours, free or paid), **Certifications** (required vs preferred, and whether you hold them), **Resume tips & Fit** |
| | the **"New JD"** button at the top of the report: analyse the **same resume** against another job description. The file is **never uploaded twice**, and the earlier analyses stay in the session — listed with their score and band, re-openable |
| `/ops` | what the day cost: spend, latency and failures per model, from our own ledger |
| `/status` | the live health of the stack (states only — never an address) |

The report downloads as **Markdown** or **JSON**, and **"End session"** deletes everything: the
rows, the files and the folder.

Two rules shape everything you see:

- **The score is computed by code**, from a catalogue of **350 skills** (each with its aliases, its
  courses and its certifications). The model explains the numbers; it never computes them.
- **Every claim carries a quote.** A claim the model cannot cite from your document is **left out**
  of the report rather than guessed.

## Stack

| Piece | What |
|---|---|
| `apps/web` | Next.js (T3-style) — a pure REST client, no backend code in the browser |
| `apps/api` | FastAPI — sessions, uploads, SSE progress, delete-on-leave, the janitor |
| `apps/ai` | FastAPI + LangChain — the **manager (MiniMax) / worker (DeepSeek)** pipeline, the self-check gate, the usage ledger |
| infra | Docker Compose: PostgreSQL 17 + pgvector, Redis 7, api, ai, web. Local disk for files. No S3. |
| models | both roles reach **OpenRouter** with **one token**: `minimax/minimax-m3.1-flash` plans and verifies, `deepseek/deepseek-v4-pro` extracts and matches |
| catalogue | 350 skills with their aliases, 203 courses and 33 certifications — seeded, versioned, offline |
| CI | a **golden dataset** of 22 labelled resume/JD pairs runs with **no API key** and fails the build when a metric drops below the recorded baseline (match recall, match precision, citation correctness, label agreement, checks agreement, score stability) |

## Read this first

**[`AGENTS.md`](AGENTS.md)** — the operating contract. Read it completely before doing anything.

| Question | File |
|---|---|
| What are we building? | [`docs/PLAN.md`](docs/PLAN.md) |
| How is it put together? | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| What are the tables? | [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md) |
| What endpoints exist? | [`docs/API.md`](docs/API.md) |
| How do the manager and worker interact? | [`docs/AGENT_PROTOCOL.md`](docs/AGENT_PROTOCOL.md) |
| How is the quality measured? | [`docs/EVAL.md`](docs/EVAL.md) |
| How do I run it locally? | [`docs/SETUP.md`](docs/SETUP.md) |
| How do I run it in production? | [`docs/RUNBOOK.md`](docs/RUNBOOK.md) |
| Why did we choose this? | [`docs/DECISIONS.md`](docs/DECISIONS.md) |
| What do the words mean? | [`docs/GLOSSARY.md`](docs/GLOSSARY.md) |
| What should I work on? | [`docs/tasks/README.md`](docs/tasks/README.md) — the board and the quests |

## Local start

One command brings the whole stack up — **migrate → seed → start**, exactly like the production
release. See [`docs/SETUP.md`](docs/SETUP.md) for the environment and
[`docs/tasks/README.md`](docs/tasks/README.md) for the board.

```powershell
copy .env.example .env      # fill in the MiniMax + DeepSeek keys
./scripts/dev.ps1            # build, migrate both schemas, seed the catalogue, start, wait
```

Then: the web app on <http://localhost:3000>, the api on <http://localhost:8000/api/v1/health>, the
ai service on <http://localhost:8001/health>. The production overlay and its runbook are in
[`docs/RUNBOOK.md`](docs/RUNBOOK.md).

## Rules that are not negotiable

- The browser never talks to the AI service directly.
- The LLM never computes the score — code computes it, the model explains it.
- The API never imports LangChain; the AI service never imports the API.
- No user data is ever committed, logged, or pasted into a doc.
- Every model call is recorded in our own `llm_calls` table (model, tokens, cost, latency).
- A claim that cannot be evidenced is **excluded and named** — never guessed, never silently
  dropped.
