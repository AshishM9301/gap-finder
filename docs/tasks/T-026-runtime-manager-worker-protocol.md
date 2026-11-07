# T-026 · The runtime manager/worker protocol: briefs, reports, verifications, decisions

- status: ready
- quest: Q2
- depends: T-023, T-024, T-025, T-027
- owner: -
- updated: 2026-11-08
- files: apps/ai/app/agents/**, apps/ai/app/db/models.py, apps/ai/alembic/**, apps/ai/app/api/v1/**, apps/ai/tests/agents/**, apps/ai/app/observability/**

## Goal

The runtime's two-agent protocol, working end to end: the **manager** (MiniMax) plans the work and
writes a **brief**; the **worker** (DeepSeek) executes exactly that brief and reports back; the
manager **verifies** the report and decides — accept, revise, reassign, retry, split, escalate or
skip. The whole chain is visible afterwards in the database and in `/admin/jobs/{id}`.

## Context you need

- **The protocol is written down** — read [`docs/AGENT_PROTOCOL.md`](../AGENT_PROTOCOL.md) in full.
  It is the contract: the brief's fields, the report's fields, the verification's decision
  vocabulary, the failure handling.
- The tables are `tasks`, `task_reports`, `task_verifications` and `decisions` in
  [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2.
- **The roles** (`docs/AGENT_PROTOCOL.md` §2): the manager never executes domain tools and never
  wades through raw document text; the worker receives **one brief and nothing else** and never
  creates a task, never marks anything verified.
- **The brief is the contract**: objective, inputs, output path + schema, acceptance criteria,
  allowed tools, budget. **`acceptance` is never empty** — a task without acceptance criteria cannot
  be verified.
- The middleware stack is in [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) §8 and
  [`docs/research/03-langchain-v1.md`](../research/03-langchain-v1.md): `PII` (on by default),
  `ModelCallLimit`, `ToolCallLimit`, `ModelFallback`, `ModelRetry`, `ToolError`, `Summarization`,
  `TodoList`.
- **T-027's verdict matters here** — if MiniMax's `reasoning_content` does not survive a tool
  call, the manager's tool use has to change. Read `docs/research/05-minimax-reasoning-round-trip.md`
  before you build the manager's tool loop.

## Done when

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `docker compose exec ai alembic upgrade head && docker compose exec ai alembic current` → the
      new revisions applied in `alembic_version_ai`; `downgrade base` → `upgrade head` → both work
- [ ] `tasks`, `task_reports`, `task_verifications` and `decisions` exist with the columns of
      `DATA_MODEL.md` §2
- [ ] the manager agent produces a **brief** with every field of `AGENT_PROTOCOL.md` §4 — and
      **`acceptance` is never empty** (a test asserts it for every brief the manager writes)
- [ ] the worker agent receives **one brief and nothing else** — no project context, no other task's
      artefacts (a test asserts the worker's input is exactly the brief)
- [ ] the worker **reports**: `status`, `summary`, `findings`, `claims` (each citing evidence),
      `artifacts` (with their sha256) and `self_check`
- [ ] **every claim cites evidence** — a claim without evidence fails the verification (a test
      asserts it)
- [ ] the manager **verifies** and writes a `task_verifications` row with one of the seven
      decisions, a rationale and a confidence
- [ ] the decision vocabulary is exactly `accept · revise · reassign · retry · split · escalate ·
      skip` — a test asserts no other value can be written
- [ ] **`revise` creates a new task row** pointing at the same logical step (`parent_task_id`,
      `attempt + 1`) and cites what was wrong
- [ ] `allowed_tools` is **enforced by the tool layer**, not by a line in the prompt — a test proves
      a tool outside the list cannot be called
- [ ] the **budget** is enforced: `max_tool_calls` / `max_model_calls` stop the task and it goes
      `blocked` with a diagnosis — it does not run away
- [ ] the **PII middleware is on** for both agents: identifiers are redacted **before** the
      provider sees them (a test asserts no email reaches the model call)
- [ ] a **failed worker task** produces a `diagnosis` (root cause, evidence, suggested fix) — and
      the manager's next decision **cites it** (a test asserts the decision's rationale mentions the
      diagnosis)
- [ ] the manager's plan is visible as the **step list** (the `TodoList` middleware) — the progress
      the browser sees is the manager's actual plan, not a fake progress bar
- [ ] `GET /admin/jobs/{id}` returns the **whole run**: every task, report, verification, decision,
      artefact and model call — with no user content in it
- [ ] **nothing user-derived reaches a log line, an event payload or an exception message** — a test
      asserts the document's text is absent from all of them
- [ ] the protocol works **without a network** in the test suite: the agents are stubbed

## Files you may touch

- `apps/ai/app/agents/**` (the manager, the worker, the brief, the report, the tools)
- `apps/ai/app/db/models.py` (the four runtime tables)
- `apps/ai/alembic/**` (the revisions)
- `apps/ai/app/api/v1/**` (the `/admin/jobs/{id}` endpoint)
- `apps/ai/tests/agents/**`
- `apps/ai/app/observability/**`

## Do not touch

- `apps/api/**` — the browser-facing jobs contract is T-029.
- `apps/ai/app/chains/**` (T-024/T-025), `apps/ai/app/queue/**` (T-023), `apps/ai/app/llm/**
  (T-020), `apps/ai/app/parsers/**` (T-021).
- The pinned dependency versions — `deepagents` (the beta rubric middleware) is **not** pinned and
  is **not** needed; our own critic is the stable path.

## Notes / gotchas

- **`acceptance` is never empty.** A task without acceptance criteria cannot be verified, so it is
  not ready to start. This is the single most important rule in the protocol.
- **The worker must not see the project.** Its brief is the contract. If a worker needs something
  the brief does not name, the brief is wrong — fix the brief, not the worker's context.
- **The worker's `self_check` is self-reported and is not trusted.** The manager re-verifies. Do
  not let a passing self-check be the verification.
- **`allowed_tools` is enforced in the tool layer.** A prompt that says "only use these tools" is
  not enforcement.
- **The budget is a hard ceiling.** Exceeding it produces a `blocked` task with a diagnosis, not a
  runaway bill. `ModelCallLimitMiddleware` and `HumanInTheLoopMiddleware` **require a checkpointer**
  — without one they raise at construction.
- **Middleware order matters**: retries must be *inside* the error handler, and the fallback
  *before* the refusal check.
- **A decision must have a rationale.** "the worker's report is wrong" is not a rationale; "the
  claim about Kubernetes has no evidence" is.
- **Never write user content into a decision, a verification, an event or a log.** The artefacts
  hold the content; the rows hold the pointers.
- The manager and the worker are **different models** on purpose — the manager judges, the worker
  executes. The judge (the self-check critic) must be a **different model** from the generator.
- Read **T-027's verdict** before the manager's tool loop: if the reasoning does not survive, the
  manager may need a message adapter or the `MiniMax-M3` model.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
