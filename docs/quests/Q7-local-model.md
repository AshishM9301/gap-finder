# Q7 · The local path

- **status:** open (2026-11-26 — opened so the product can run with a **local** model (Ollama, any
  OpenAI-compatible endpoint) and no paid provider; the LLM work stays untouched on
  **`feature/q6-exact-and-fast`**, and you can `git switch feature/q6-exact-and-fast` at any time to
  go back to the paid-LLM configuration)
- **branch:** `feature/q7-local-model` (cut from the Q6 HEAD; nothing on the Q6 branch is modified)
- **goal:** the product answers **without a paid provider**. The extraction is **deterministic**
  (the scan already is, T-064…T-079); a model is an **optional polish after the report is served**;
  and the operator can point the stack at a **local** OpenAI-compatible endpoint (or back at a paid
  one) with `.env`, no code change.

## Why this quest exists

Q6 built a deterministic extraction and left it **additive**: the live path still calls the model
(`apps/ai/app/chains/profile.py`, `apps/ai/app/chains/requirements.py`) and then uses the scan only
as a completeness net (T-068). And every live analysis therefore **needs provider credit** — a
provider with no balance dies at **step 3, `extract_profile`**, exactly as measured. The scan, the
matcher, the scorer, the report, the self-check and the golden gate are all proven offline ✓. What
is missing is the **switchover**: use what is already proven.

A **local** model changes the calculus: no credit, nothing leaves the machine, no per-token cost —
**but it is slower**, and it is worse at the *structured* JSON the extraction needs. Both problems
are answered by the same two facts this quest rests on: the extraction is no longer a model call,
and the only remaining call is a **free-text polish after the response**.

## The rule this quest obeys

> **The product's answers must not depend on a provider.** No claim, no score, no count, no fact
> comes from a model. A model may only rewrite what the deterministic layer already knows, after the
> report has shipped. And **an absent model is a smaller report, never a wrong one**.

`AD-006` (the score is code) and the privacy promise are untouched; so is the `unmapped` line and
the "not read" honesty of Q5/Q6.

## Tasks

| ID | Task | Status | Depends |
|---|---|---|---|
| T-081 | The switchover: the live path uses the deterministic scan | done | none (Q6 done) |
| T-082 | The provider layer speaks to a local OpenAI-compatible endpoint | done | T-081 |
| T-083 | The late polish must not hold the worker | done | T-071, T-082 |
| T-084 | Years check conservative, report ships | ready | T-083 |

## Acceptance

- A real document + a real JD produces a **complete report with no extraction call in
  `llm_calls`** — no `extract_profile`, no `extract_requirements` — and `scan_diagnostics` records
  the counts (T-070).
- The run **finishes in under 60 seconds** on the local path, measured with
  `scripts/measure_extraction.py`, and `llm_calls` shows only what was called.
- **An absent provider is a smaller report, never a wrong one**: no model key, no model reachable,
  or a model that answers nothing → the deterministic prose ships and no number changes.
- The same `.env` moves between a **local** endpoint (`http://host.docker.internal:11434/v1`, or any
  OpenAI-compatible URL) and a **paid** one, with **no code change**; the operator's docs say so.
- The score, its six factors and its three bands are **unchanged** (`AD-006`); the golden gate
  (**golden-v2**) still passes, offline, with no provider key.
- The privacy promise is unchanged — and stronger: with a local model, no document content leaves
  the machine at all.

**Measured so far (T-081 + T-082 + T-083, verified by the manager):** the *absent provider is a smaller
report* line and the *same `.env`, no code change* line are **met** — a job with the local endpoint
configured finished `done` in **2.6 s** with score **72.5** / band `moderate` (that row is since
purged by delete-on-leave ✓), and its ledger row was
`('manager', 'narrative', 'local', 'qwen3-coder-32k:latest', False, 'OpenAIConnectionError',
0.000000)` — provider `local`, error **class only**, cost `0`. `SETUP.md` §1b documents both
switches. The **under-60-seconds** line is **not yet measured** and stays with the final acceptance run;
what **is** now measured end-to-end on the local path is the *no extraction call* line and that the
queue is not held: one real job on the rebuilt stack finished `done` in **1.7 s**, `llm_calls`
carried **only** `narrative`, the `done` event was emitted **before** the late call, and
`done` + `report` are never delayed by it (T-083).

## Notes

- **Q6 stays as it is.** Its "no extraction call" / "under a minute" acceptance line was waiting on
  this switchover; it lands **here**, in Q7, and Q6's own note says so. Switch back to
  `feature/q6-exact-and-fast` and everything is exactly where it was.
- **The scan is the source; the model is the polish.** Anything still asked of a model must be
  free-text prose that cannot change a number.
- **Local quirks to expect** (not defects to re-diagnose): `localhost` inside a container is the
  container — use `host.docker.internal`; the `.env` is read at container start, so recreate; a
  trailing space in a model name breaks it; Ollama ignores the API key; the cost table is `0`, so
  `/ops` says *"unknown (no price table)"*; a local reasoning model is **slow**.
- The provider layer already re-attaches `reasoning_content` (T-027) — what a local backend sends
  under that name, or instead, is T-082's subject.


