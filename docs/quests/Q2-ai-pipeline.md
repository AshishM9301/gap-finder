# Q2 · AI pipeline

- **status:** done
- **goal:** the AI service analyses an uploaded document end to end through the manager/worker
  protocol, and every model call is visible.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-020 | Provider layer: MiniMax + DeepSeek, usage logging, budgets | ready | T-004, T-001 |
| T-027 | Provider spike: MiniMax tool-calling + the `reasoning_content` round-trip | ready | T-020 |
| T-021 | Parsers: PDF (PyMuPDF), DOCX, TXT + OCR fallback + quality flags | ready | T-004 |
| T-022 | Chunking + embeddings + the pgvector store (off until a provider exists) | ready | T-003, T-021 |
| T-023 | Queue + worker + job_events + Redis pub/sub + SSE to the browser | ready | T-003, T-004 |
| T-028 | AI: the session endpoints the API calls (purge, running, the session's jobs) | ready | T-023 |
| T-024 | Chain: extract the candidate profile (structured output) | ready | T-020, T-021 |
| T-025 | Chain: extract the JD requirements (structured output) | ready | T-020, T-021 |
| T-026 | The runtime manager/worker protocol: briefs, reports, verifications, decisions | ready | T-023, T-024, T-025, T-027 |
| T-029 | API: the jobs endpoints (create, status, result, events, cancel, download) | ready | T-003, T-023 |
| T-029b | AI: wire the chains into the worker (the real handler) | done | T-023, T-024, T-025 |
| T-029c | AI: one repair pass for the extraction chains (the retry the protocol promises) | done | T-024, T-025, T-029b |

## Acceptance

- A job runs from `queued` to `done` and the browser's progress bar moves step by step.
- The manager produces a brief; the worker executes it and reports; the manager verifies and either
  accepts or creates the next task. The whole chain is visible in `/admin/jobs/{id}`.
- Every model call lands in `llm_calls` with model, tokens, cost and latency.
- A failed worker task produces a diagnosis, and the manager's next decision cites it.
- The MiniMax spike proves that `reasoning_content` survives a multi-turn tool call — **or** the
  fallback (a message adapter, or `MiniMax-M3`) is chosen and written down.
- **Amended (2026-11-12):** the worker's handler runs the **real** chains — parse → profile →
  requirements — writes the artefacts and records the prompt versions. The pipeline is no longer
  the `placeholder`. **T-029b is done and verified** (the manager re-ran every check against the
  running stack: a live job to `done` in 64 s, three artefacts with matching hashes, two model
  calls, the protocol rows, the admin view, the purge, and the leak sweep).
  **T-029c** is the last piece: the extraction chains get **one repair pass**, because a live
  analysis was failing about **one time in five** on a bad model turn — and
  `docs/AGENT_PROTOCOL.md` §9 already promises *"the job retries once"*. **T-029c is done and
  verified** (the manager re-ran the chains five times each live: 10 turns, 10 successes; the
  repair pass fires when a turn is bad and the strictness does not move on the second attempt).

**The quest is now fully closed (2026-11-12):** T-020 … T-029c, every task verified by the
manager against the running stack.

## Notes

- **The quest is complete** (2026-11-11). T-020 … T-029 are all `done` and every acceptance line
  was re-run by the manager against the running stack. Three things came out of it that the next
  quest inherits:
  - **the pipeline is real but not yet wired to the model** — the worker still runs the
    `placeholder` handler; T-026 built the protocol and the chains, and the worker assembles them
    (the `analyses` table, the result payload and the ai's cancel endpoint are the remaining gaps).
    → **T-029b** is this piece, written down on 2026-11-12; it is the last task of Q2.
    → **T-029b is done** (verified 2026-11-12): the worker runs parse → profile → requirements,
      writes three hashed artefacts and the protocol rows, and the placeholder is gone.
  - **every model call is visible** — one `llm_calls` row per call, with the model, the tokens, the
    cost, the latency and the error *class* only.
  - **the browser can watch a job** — the api's SSE relay streams the durable events with a
    resumable cursor (`Last-Event-ID`).
- **The provider is OpenRouter now** (`https://openrouter.ai/api/v1`), with two models behind one
  token — see [`docs/research/05-minimax-reasoning-round-trip.md`](../research/05-minimax-reasoning-round-trip.md).
  The manager is MiniMax and the worker is DeepSeek; both are reached through the same OpenAI-shaped
  API, so one provider implementation covers both.
- **The live model calls found things the stubbed tests could not.** A number in a document may be
  spelled out ("five years") — the citation rule now accepts both forms. And the provider returns
  its thinking text **intermittently** in a tool-call turn, so the round-trip spike asserts *our*
  contract ("given the reasoning, we send it back") and skips when there is nothing to measure.
- **The live tests are non-deterministic** and must stay **out** of the offline CI gate — they need
  a key, and the model's output varies between runs. The chains' strictness is the design (no
  unverified evidence); the runtime's answer is the protocol's `revise` decision and, later, the
  gate's one repair pass.
- **T-027 is a spike, not a feature.** It exists to de-risk the single most likely integration
  failure. It should be done before T-024/T-025 depend on multi-turn tool use.
- Embeddings stay **off** until a provider is chosen (AD-007b). T-022 builds the machinery and the
  schema; it does not embed anything.
- The chain steps (parse → extract → canonicalize → match → score) are **code**, not agents. The
  agent is used for one thing only: turning missing skills into cited courses and certifications.
- The self-check gate lands in Q3, but the deterministic checks that the gate will use (schema
  validity, evidence present) are already in scope for the extraction chains.
- **The job-progress channel is SSE, as `docs/API.md` §1 already specifies.** The user's objection
  to long-lived sockets was about the **session keepalive** — "don't hold a connection open just to
  check whether the tab is alive" — and that is answered by the client→server **heartbeat**
  (`AD-014`), which holds nothing open. The progress stream is a different thing: it exists only
  while a job runs, and its lifetime is the analysis's own duration — the AI work is the load
  either way. The **browser-facing** stream stays SSE (`GET /api/v1/jobs/{id}/events`, with the
  `EventSource` wrapper in `src/lib/api/client.ts`); the **api ↔ ai service** hop stays on Redis
  pub/sub, and the API keeps its documented polling fallback
  (`GET /internal/jobs/{id}/events?after=<seq>`) for when that connection is down.
- **The AI service needs two session endpoints** that the API calls defensively:
  `POST /internal/sessions/{id}/purge` (already called by T-012) and
  `POST /internal/sessions/{id}/running` ("does this session have a job in flight?" — called by
  T-015's deferral, `AD-015`). Until the second one exists the answer is "no job running" and the
  deferral is inert.
- **A committed migration is frozen.** T-015 re-sorted the imports in the already-applied
  `0001_api_initial.py` because a ruff config change moved the isort grouping. Alembic does not
  checksum migrations, so nothing broke — but from now on, fix the *config* (or exclude the file)
  rather than edit a migration that has been applied.
- **The jobs API must expose the session's own jobs** (`GET /api/v1/jobs` → the analyses of this
  session) — the web app needs it for the analysis list and the "New JD" flow (Q4/T-046).
