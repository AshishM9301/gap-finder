# GLOSSARY

Plain language for every term that appears in these docs. If a word shows up in a task and is not
defined here, it is either obvious or a gap in this file.

## The product

| Term | Meaning |
|---|---|
| **document** | The file the user uploads: their resume, or any PDF/DOCX/TXT. |
| **JD** | Job description — the target role's requirements, pasted as text or uploaded as a file. |
| **profile** | The structured candidate profile extracted from the document: skills, roles, years, education, certifications. |
| **requirements** | The structured list extracted from the JD: skills, minimum years, required vs nice-to-have, required certs. |
| **gap** | A requirement the JD asks for that the profile does not satisfy. |
| **excess** | Something the profile has that the JD does not ask for (not a problem, just information). |
| **match score** | 0–100 number computed in code from coverage, experience, seniority and cert gates. |
| **band** | `strong` / `moderate` / `weak` — the plain-language read of the score. |
| **factors** | The components behind the score (coverage, years delta, cert gate…). Stored with it so it can be explained. |
| **artefact** | A file the AI produces: parsed text, extracted profile, match table, learning plan, report. |
| **report** | The final user-facing output. Also written as `report.md` / `report.json` per job. |
| **low confidence** | The badge shown when the self-check gate did not pass. The report is still shown; the doubt is visible. |

## The two sessions (dev workflow)

| Term | Meaning |
|---|---|
| **Manager** | The MiniMax session. Writes task briefs, owns the board, verifies work, diagnoses failures. Never implements a feature. |
| **Worker** | The DeepSeek session. Takes one task, implements it, runs the checks, writes the report. Never marks its own task done. |
| **brief / task file** | `docs/tasks/T-0xx-<slug>.md` — the unit of work: goal, files, checks, and the report/review sections. |
| **board** | `docs/tasks/README.md` — the table of every task with its status, owner and dependencies. |
| **quest** | A milestone (`docs/quests/Q0..Q4`) with a goal and a task table. |
| **claim** | Setting `status: in-progress` + `owner: <session label>` on a task file. |
| **gate** | The runnable checks under `## Done when`. The manager re-runs them; the report does not decide. |
| **verdict** | `accepted` or `rework` — the manager's decision on a task at `review`. |
| **escalation loop** | Worker blocker → manager reproduces it → combined diagnosis → new task → fix → close the loop. |
| **session label** | `s-20261106-1412` — identifies who worked on a task. |
| **ADR** | Architecture decision record: what we chose, why, and what it costs us. |

## The runtime (the app analysing a document)

| Term | Meaning |
|---|---|
| **AI service** | `apps/ai` — a separate FastAPI service that owns all AI work. Stateless, separately deployable. |
| **manager agent** | The MiniMax agent inside the app. Plans the work, writes briefs, verifies the worker's report. |
| **worker agent** | The DeepSeek agent inside the app. Executes one brief, produces artefacts, reports back. |
| **chain** | A fixed sequence of LLM calls (LangChain LCEL). Predictable and repeatable. |
| **agent** | An LLM that decides its own steps using tools. Used only where judgement is genuinely needed. |
| **tool** | A function an agent may call (parse a document, look up a skill, search for a course). |
| **middleware** | Plugins that wrap an agent run: retries, limits, fallbacks, PII redaction, budgeting. |
| **structured output** | Asking the model to answer with JSON matching a schema we define, so it cannot invent fields. |
| **checkpointer** | Saves an agent's state so a run can be resumed or inspected later. |
| **embedding** | A numeric fingerprint of a piece of text, used to find similar content. |
| **vector store** | Where embeddings live and are searched (here: PostgreSQL + pgvector). |
| **retrieval** | Finding the relevant chunk of the JD or the document for a given question. |
| **self-check gate** | The deterministic checks + the LLM critic that run before a report is shown. |
| **critic / judge** | A second model that grades the first model's output against a rubric. Advisory until measured. |
| **prompt version** | Which exact prompt text produced a result — stored so a result can be reproduced and diffed. |
| **job** | One analysis: one document + one JD, from upload to report. |
| **event** | One line in the job's event log (`job_events`): what happened, when, at which step. |
| **SSE** | Server-Sent Events — a live one-way stream from the API to the browser, used for the progress bar. |
| **queue** | Redis list of pending jobs. The API enqueues; the AI worker consumes. Long work never blocks a request. |
| **pub/sub** | Redis channel used to push progress from the AI service to the API, which streams it to the browser. |

## Infrastructure & data

| Term | Meaning |
|---|---|
| **pgvector** | The PostgreSQL extension that stores embeddings and does similarity search. |
| **HNSW** | The index type pgvector uses for fast approximate nearest-neighbour search. |
| **halfvec** | Half-precision float storage for embeddings — half the memory of `vector`. |
| **hybrid search** | Mixing keyword search and vector search, merged (RRF = Reciprocal Rank Fusion). |
| **SQLAlchemy** | The Python ORM we use to talk to PostgreSQL. |
| **Alembic** | The migration tool for SQLAlchemy (schema versions in git). |
| **compose profile** | An optional group of Docker services (`docker compose --profile x up -d`). |
| **local volume** | A directory on this machine mounted into a container. Our "storage" — no object storage. |

## Providers

| Term | Meaning |
|---|---|
| **MiniMax** | The model maker behind the **manager** (`minimax/minimax-m3.1-flash`). |
| **DeepSeek** | The model maker behind the **worker** (`deepseek/deepseek-v4-pro`). |
| **OpenRouter** | The **gateway** we call: one token, many models, an OpenAI-compatible API at `https://openrouter.ai/api/v1`. It is how the app reaches MiniMax and DeepSeek. |
| **OpenAI-compatible** | The gateway and both makers accept the same request shape, so one client implementation covers all of them. |
| **reasoning effort** | How hard a model thinks before answering (`low` … `max`). Higher = slower and more tokens. |
| **reasoning content** | The model's visible thinking text, returned in a separate field (`reasoning` at OpenRouter, `reasoning_content` at MiniMax). Must survive across tool-call turns. |
| **token** | The unit models read and write. Cost and limits are counted in tokens. |
