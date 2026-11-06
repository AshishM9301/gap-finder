# gap-finder

Upload a **PDF/DOCX/TXT** and a **job description** → get back what is missing, what to learn,
which certifications apply, and how strong the fit is.

> **Nothing is stored.** The session and your file are deleted the moment you leave.

## Stack

| Piece | What |
|---|---|
| `apps/web` | Next.js (T3-style) — a pure REST client, no backend code in the browser |
| `apps/api` | FastAPI — sessions, uploads, SSE progress, delete-on-leave, the janitor |
| `apps/ai` | FastAPI + LangChain — **manager (MiniMax) / worker (DeepSeek)** pipeline, the self-check gate, usage tracking |
| infra | Docker Compose: PostgreSQL 17 + pgvector, Redis 7, api, ai, web. Local disk for files. No S3. |

## Read this first

**[`AGENTS.md`](AGENTS.md)** — the operating contract. Read it completely before doing anything.

| Question | File |
|---|---|
| What are we building? | [`docs/PLAN.md`](docs/PLAN.md) |
| How is it put together? | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| What are the tables? | [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md) |
| What endpoints exist? | [`docs/API.md`](docs/API.md) |
| How do the manager and worker interact? | [`docs/AGENT_PROTOCOL.md`](docs/AGENT_PROTOCOL.md) |
| How do I run it locally? | [`docs/SETUP.md`](docs/SETUP.md) |
| Why did we choose this? | [`docs/DECISIONS.md`](docs/DECISIONS.md) |
| What do the words mean? | [`docs/GLOSSARY.md`](docs/GLOSSARY.md) |
| What should I work on? | [`docs/tasks/README.md`](docs/tasks/README.md) |

## Local start

The application code does not exist yet — it is being built as tasks in `docs/tasks/`. See
[`docs/SETUP.md`](docs/SETUP.md) for the environment, and [`docs/tasks/README.md`](docs/tasks/README.md)
for the board.

```powershell
copy .env.example .env      # fill in the MiniMax + DeepSeek keys
docker compose up -d        # postgres + redis today; api/ai/web arrive with T-002..T-005
```

## Rules that are not negotiable

- The browser never talks to the AI service directly.
- The LLM never computes the score — code computes it, the model explains it.
- The API never imports LangChain; the AI service never imports the API.
- No user data is ever committed, logged, or pasted into a doc.
- Every model call is recorded in our own `llm_calls` table (model, tokens, cost, latency).
