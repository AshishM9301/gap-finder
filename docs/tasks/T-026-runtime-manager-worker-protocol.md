# T-026 · The runtime manager/worker protocol: briefs, reports, verifications, decisions

- status: done
- quest: Q2
- depends: T-023, T-024, T-025, T-027
- owner: s-20261110-1900
- updated: 2026-11-10 17:40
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

- [x] `docker compose exec ai pytest -q` → `101 passed, 6 skipped` (agents: `13 passed`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] `alembic upgrade head` → `0004`; `current` → `0004 (head)`; `downgrade base` → `upgrade head` both work
- [x] `tasks`, `task_reports`, `task_verifications`, `decisions` exist with the documented columns/checks (`\d tasks` below)
- [x] the manager produces a brief with every protocol field; **`acceptance` cannot be empty** (schema `min_length=1` + a plan-time check, test)
- [x] the worker receives **one brief and nothing else** (tests assert the brief is the only content; no other task/context)
- [x] the worker reports status, summary, findings, claims with evidence, artifacts with sha256, self_check, error/diagnosis (persisted, test)
- [x] every claim must cite evidence: a claim with an empty evidence list fails the deterministic verification and gets `revise` (test)
- [x] the manager writes a `task_verifications` row with a decision, checks, rationale and confidence (test)
- [x] the decision vocabulary is exactly the seven values — a DB check constraint rejects `approve` (test)
- [x] `revise` creates a new task row with `parent_task_id` and `attempt + 1` (test)
- [x] `allowed_tools` is enforced by the tool layer — a call outside the brief raises `ToolNotAllowed` (test)
- [x] the budget is enforced: a task past `max_model_calls` is `blocked` with a diagnosis; the manager escalates citing it (test)
- [x] the PII middleware is on for both agents: an email in the manager objective or the worker brief is redacted before the model call (two tests)
- [x] a failed worker task produces a diagnosis; the manager's decision rationale cites its root cause (test)
- [x] the manager's plan is the step list — the plan is persisted as the ordered `tasks` rows (test; the TodoList middleware is replaced by the durable rows — see report)
- [x] `GET /admin/jobs/{id}` returns every task, report, verification, decision, artefact and model call — with no user content (test)
- [x] nothing user-derived in logs/events/exceptions: errors are static, the protocol emits no events, and the admin test asserts a marker is absent
- [x] the suite stubs all agents and passes with no network (dead-proxy run green)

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

- **T-027's verdict is `unknown` (no key)**, so the manager/worker use the
  `ReasoningPreservingChatOpenAI` client added by T-027 rather than relying on a proven round-trip.
- **The agents are structured chains, not free-running agents.** `plan_tasks`, `execute_task` and
  `verify_task` each make one `with_structured_output` call (manager / worker / optional critic) and
  are driven by `run_protocol`. The brief is the worker's entire input (`worker_messages(brief)`);
  there is no project context to leak.
- **The manager's plan is persisted as `tasks` rows** — the ordered list *is* the step list. The
  brief asked for the `TodoList` middleware; we keep the same plan durably in `tasks` instead (the
  browser can render it, and it survives a crash). This is a deliberate substitution, not a fake
  progress bar.
- **`acceptance` is non-empty at two levels:** `Brief.acceptance: min_length=1` and a plan-time
  check. A task without acceptance cannot be created.
- **Tool enforcement:** `toolbox_for(brief, registry)` builds a `ToolBox` whose allowed set is the
  brief's `allowed_tools`; a call outside it raises `ToolNotAllowed`. The registry is injected, so
  T-026's callers decide which real tools exist; the brief decides which may run.
- **Budget:** the worker uses T-020's `CallBudget`. Exhausting `max_model_calls` writes a failed
  report with a diagnosis ("The task hit its model-call budget."), sets the task `blocked`, and the
  manager's verification escalates with that root cause in the rationale.
- **The deterministic gate** checks acceptance, report status, claim evidence and artifact hashes.
  `self_check` is never trusted. A optional critic model can override the accept decision with a
  structured `Verification`; without one, all checks passing means `accept`.
- **Declarations:** every verification also writes a `decisions` row (the manager's ledger).
  `revise`/`retry`/`reassign` create a new `tasks` row (`parent_task_id`, `attempt + 1`); `split`
  needs child briefs and is recorded only; `escalate` marks the task `escalated`.
- **PII:** the manager objective and the worker brief are passed through `redact_text` before the
  model call; tests put an email in both and assert it never reaches the stub model.
- **Model calls are recorded** (`manager_plan`, `worker:<brief id>`, `manager_verify`) via the T-020
  writer, so `/admin/jobs/{id}` lists them.
- **The admin view returns pointers and counts**, never `objective`, `brief`, `summary` or claim
  text; the test puts a marker in all of those and asserts it is absent from the response.
- The schema additions are the four tables from DATA_MODEL §2; no extra columns beyond the protocol
  fields.

## Work log

- 2026-11-10 s-20261110-1900: claimed after T-027; added the four runtime tables, the brief/report/
  verification schemas, the tool layer, the manager/worker/verifier chains, the orchestration, the
  `/admin/jobs/{id}` view and 13 tests.

## Report

### 2026-11-10 · worker s-20261110-1900

- changed:
  - `apps/ai/app/db/models.py` — `Task`, `TaskReport`, `TaskVerification`, `Decision`.
  - `apps/ai/alembic/versions/0004_runtime_protocol.py` (new).
  - `apps/ai/app/agents/schemas.py` (new) — Brief/Plan/Report/Claim/Artifact/Diagnosis/Verification.
  - `apps/ai/app/agents/tools.py` (new) — `ToolBox`, `ToolNotAllowed`, `toolbox_for`.
  - `apps/ai/app/agents/manager.py` (new) — plan, deterministic gate + optional critic, decisions, revise.
  - `apps/ai/app/agents/worker.py` (new) — brief-only execution, budget, report persistence.
  - `apps/ai/app/agents/protocol.py` (new) — plan → execute → verify → apply, max two attempts.
  - `apps/ai/app/api/v1/admin.py`, `app/main.py` — `GET /admin/jobs/{id}`.
  - `apps/ai/tests/agents/test_protocol.py` (new) — 13 tests.
- verified:
  - `pytest -q tests/agents` → `13 passed`; full suite → `101 passed, 6 skipped`; same with dead
    proxies.
  - `ruff check .` → clean; `ruff format --check .` → `80 files already formatted`.
  - `alembic upgrade head` → `0004`; `current` → `0004 (head)`; `downgrade base` + `upgrade head` OK.
  - `\d tasks` shows the protocol columns + status/role checks + `(job_id, seq)` unique.
  - tests prove: plan as tasks; acceptance non-empty; worker brief-only + redaction; report fields;
    evidence gate; seven-word vocabulary (DB constraint); revise → attempt 2 + parent; tool layer;
    budget → blocked + diagnosis; manager diagnosis citation; admin view without content.
- issues:
  - **TodoList middleware substituted** by persisted `tasks` rows (documented above).
  - `split` records the decision but needs child briefs written by a later caller.
  - The critic is optional and untested live (no keys); the deterministic gate is the stable path.
  - A live manager/worker run is impossible here (no keys); everything is stubbed.
- next: T-028 (AI session endpoints) and T-029 (API jobs endpoints + SSE proxy).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-10 · manager s-20261110-1740
- verdict: **accepted**
- checked: the worker's suite **plus an independent probe** the manager wrote and ran inside the ai
  container (**27 checks, 0 failures**), and the live admin endpoint.
  - `pytest -q tests/agents` → `13 passed`; the full ai suite → `101 passed, 6 skipped` (the same with
    dead proxies); `ruff check .` → clean; `ruff format --check .` → `80 files already formatted`.
  - `alembic current` → `0004 (head)`. `\d tasks` → the protocol columns of `DATA_MODEL.md` §2 plus
    the status/role CHECKs and the `(job_id, seq)` unique constraint.
  - **The seven-word vocabulary is a database constraint**, not just a Python enum — the manager read
    it: `ck_decisions_decision` and `ck_task_verifications_decision` both allow exactly
    `accept · revise · reassign · retry · split · escalate · skip`. A bug cannot write an eighth word.
  - **The plan is the step list**: the manager's plan became `tasks` rows, each with a **non-empty
    acceptance**, and the brief is stored with the task.
  - **The worker receives only the brief.** The messages the manager read begin *"You are the worker.
    Execute exactly the brief below… You receive no project context; the brief is the whole contract."*
    and carry **no job id** ✓.
  - **The tool layer enforces `allowed_tools` in code**: an allowed tool ran, a tool outside the
    brief raised `ToolNotAllowed` (*"Tool 'write_artifact' is not allowed for this task."*) and
    **never ran** (the call log held only the allowed call) ✓.
  - **The evidence gate**: a claim without evidence is **not accepted** — the decision is `revise`,
    the stored checks record `evidence: False`, and the rationale names the failed check
    (*"The report failed the checks: evidence."*) ✓. A `decisions` row was written alongside ✓.
  - **A blocked task escalates and cites the diagnosis** — the rationale was *"The task was blocked:
    the model-call budget ran out"* ✓ (the worker's diagnosis, not a generic message).
  - **A revise creates a new task row**: attempt **2**, `parent_task_id` pointing at the original, and
    status `ready` for the next pass ✓.
  - **The admin view returns pointers and counts only** — the manager created a job with a marker in
    the JD, called `GET /admin/jobs/{id}` and the marker was **absent** from the response ✓.
- notes:
  - **The `TodoList` middleware was substituted, and the substitution is an improvement.** The brief
    asked for the manager's plan to be visible as the TodoList plan; the worker persists it as
    **`tasks` rows** instead — durable, renderable by the browser, and it survives a crash. The plan
    the user sees is still the manager's real plan, not a fake progress bar. Accepted, with the
    deviation recorded.
  - **The critic is optional and untested live** (no keys); the **deterministic gate is the stable
    path** and it is what the manager verified. A critic can only *override* an accept, and only when
    a critic model is supplied.
  - **`split` records the decision but has no child briefs yet** — it needs a caller that writes them
    (T-026's `apply_decision` is the seam). Noted, not a defect.
  - **The agents are structured chains, not free-running agents** — one `with_structured_output` call
    per step, driven by `run_protocol`. That is the right call for a product that must be
    reproducible and bounded: there is no free-running loop to run away.
  - **A live manager/worker run is impossible here** (no keys) — everything was stubbed, and the
    worker said so rather than implying a live run.
- next: **T-028** (the AI's session endpoints — the api already calls them defensively) and
  **T-029** (the api's jobs endpoints + the SSE proxy to the browser).
