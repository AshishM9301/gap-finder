# Q2 · AI pipeline

- **status:** planned
- **goal:** the AI service analyses an uploaded document end to end through the manager/worker
  protocol, and every model call is visible.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-020 | Provider layer: MiniMax + DeepSeek, model registry, usage logging | ready | T-004, T-001 |
| T-021 | Parsers: PDF (PyMuPDF), DOCX, TXT + OCR fallback + quality flags | ready | T-004 |
| T-022 | Chunking + embeddings + the pgvector store (off until a provider exists) | ready | T-003, T-021 |
| T-023 | Queue + worker + job_events + Redis pub/sub + SSE to the browser | ready | T-003, T-004 |
| T-024 | Chain: extract the candidate profile (structured output) | ready | T-020, T-021 |
| T-025 | Chain: extract the JD requirements (structured output) | ready | T-020, T-021 |
| T-026 | The runtime manager/worker protocol: briefs, reports, verifications, decisions | ready | T-023, T-024, T-025 |
| T-027 | Provider spike: MiniMax tool-calling + the `reasoning_content` round-trip | ready | T-020 |

## Acceptance

- A job runs from `queued` to `done` and the browser's progress bar moves step by step.
- The manager produces a brief; the worker executes it and reports; the manager verifies and either
  accepts or creates the next task. The whole chain is visible in `/admin/jobs/{id}`.
- Every model call lands in `llm_calls` with model, tokens, cost and latency.
- A failed worker task produces a diagnosis, and the manager's next decision cites it.
- The MiniMax spike proves that `reasoning_content` survives a multi-turn tool call — **or** the
  fallback (a message adapter, or `MiniMax-M3`) is chosen and written down.

## Notes

- **T-027 is a spike, not a feature.** It exists to de-risk the single most likely integration
  failure. It should be done before T-024/T-025 depend on multi-turn tool use.
- Embeddings stay **off** until a provider is chosen (AD-007b). T-022 builds the machinery and the
  schema; it does not embed anything.
- The chain steps (parse → extract → canonicalize → match → score) are **code**, not agents. The
  agent is used for one thing only: turning missing skills into cited courses and certifications.
- The self-check gate lands in Q3, but the deterministic checks that the gate will use (schema
  validity, evidence present) are already in scope for the extraction chains.
- **The browser polls job progress; it does not hold an SSE connection.** The user-facing progress
  channel is short requests to the API (`GET /api/v1/jobs/{id}/events?after=<seq>`), so 100
  concurrent users cost 100 short requests, not 100 connections held open for the length of an AI
  analysis. The **long-lived SSE/Redis pub-sub stays server-to-server** (api ↔ ai service) — one
  connection per *job*, not per browser. The API's SSE fallback is already documented in
  `docs/API.md` §3.
- **The AI service needs two session endpoints** that the API calls defensively:
  `POST /internal/sessions/{id}/purge` (already called by T-012) and
  `POST /internal/sessions/{id}/running` ("does this session have a job in flight?" — called by
  T-015's deferral, `AD-015`). Until the second one exists the answer is "no job running" and the
  deferral is inert.
- **The jobs API must expose the session's own jobs** (`GET /api/v1/jobs` → the analyses of this
  session) — the web app needs it for the analysis list and the "New JD" flow (Q4/T-046).
