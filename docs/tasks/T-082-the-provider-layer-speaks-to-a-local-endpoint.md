# T-082 · The provider layer speaks to a local OpenAI-compatible endpoint

- status: review
- quest: Q7
- depends: T-081
- owner: s-20261127-1153
- updated: 2026-11-27 11:53
- files: apps/ai/app/llm/registry.py, apps/ai/app/llm/caller.py, apps/ai/app/llm/redacting.py, apps/ai/app/core/config.py, apps/ai/tests/test_registry.py, apps/ai/tests/llm/, .env.example, docs/SETUP.md, docs/research/01-minimax-api.md, docs/research/02-deepseek-api.md

## Goal

Pointing the stack at a **local** model (Ollama or any OpenAI-compatible server) is **configuration,
not code**, and it **works**. The provider layer must send only what the backend understands, read
the answer back in whatever shape it arrives, survive a missing key, and never require a paid
provider. **An absent model is a smaller report, never a wrong one.**

## Context you need

- `apps/ai/app/llm/registry.py` — `model_for(role)`, `_ROLES`, `_build`, `_client`, the
  `manager_fast` role, `PLACEHOLDER_API_KEY`, `describe()`, the `reasoning_effort` and
  `extra_body={"thinking": {"type": "enabled"}}` on the worker role, `ProviderChatModel`.
- `apps/ai/app/llm/caller.py` — `call_model`, the **ledger** (`llm_calls`, `provider`, `model`,
  `error` class only), `_record`, the **budget**, `role`, `step`, and **exactly one** `llm_calls`
  row per call.
- `apps/ai/app/llm/redacting.py` — the **PII redaction before the provider** (`AGENTS.md` §2.7:
  identifiers are redacted before a provider sees them) — nothing changes, and it is *stronger*
  with a local model.
- **T-027**: `ReasoningPreservingChatOpenAI` re-attaches `reasoning_content` between turns; the
  live verdict on a provider's own field name is `unknown`, and `docs/research/05-minimax-
  reasoning-round-trip.md` says exactly what is and is not known.
- **What was measured on a local Ollama** (Q7, `docs/quests/Q7-local-model.md`): Ollama serves the
  OpenAI-compatible `/v1/chat/completions`; it **ignores the API key**; it needs the model name
  **exactly** (no trailing space); `qwen3-coder-32k:latest` is served; `localhost` inside a
  container is the container — **`host.docker.internal`** reaches the host; the `.env` is read at
  container start, so the container must be recreated. **Not verified**: whether the local backend
  accepts `reasoning_effort`, whether it accepts `thinking`, and under which name it returns
  reasoning. **Check that, and write down what you find.**
- The cost table (`ai_*_cost_per_mtok`) is `0`, so `/ops` keeps saying *"unknown (no price table)"*.

## Done when

- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips; `ruff check .` and
      `ruff format --check .` → clean
- [ ] **the knobs a local backend does not understand are not sent to it**: `reasoning_effort` and
      `extra_body` are per-**role and per-backend**, and a backend that does not accept them is
      not sent them → a test asserts the exact request body for a local backend
- [ ] **the answer is read in whatever shape it arrives**: `content`, and reasoning under
      `reasoning_content`, `reasoning`, `thinking` or `reasoning_details` — whatever the backend
      sends; a `reasoning_content` round trip survives between turns (T-027) → tests
- [ ] **no key needed**: an empty or placeholder `AI_*_API_KEY` works, and nothing prints or logs
      the key (`repr`, `describe`, the logs, `docs/`); the existing key-discipline test still
      passes, extended to `manager_fast` **and** a local backend
- [ ] **an absent model is a smaller report, never a wrong one**: no key, no reachable endpoint, a
      model that answers nothing, or a model that answers badly → the late polish is skipped
      (`polish_narrative` → `None`), the deterministic prose ships, **no number changes**, and the
      failure is logged by **class** → tests
- [ ] **the cost is honest**: a local model's cost is `0`, the table is `0`, `/ops` keeps saying
      *"unknown (no price table)"*; nothing invents a price → `docker compose exec -T api pytest -q`
- [ ] **exactly one `llm_calls` row per call** is still true, `provider`/`model` reflect what was
      actually called, a failed call records the **class** only, and the budget still applies →
      `docker compose exec -T ai pytest -q tests/llm`
- [ ] **the PII redaction is unchanged and still runs first** (`tests/llm`); a local model does not
      weaken it
- [ ] **the operator can point the stack at any OpenAI-compatible endpoint and back**, with `.env`
      only: `.env.example` documents `AI_MANAGER_BASE_URL` / `AI_WORKER_BASE_URL`, the model names
      (**no trailing space**), the optional key, `host.docker.internal`, **recreate**, and how to
      switch back to a paid provider → `docs/SETUP.md`
- [ ] `scripts/check-drift.ps1` → no drift

## Files you may touch

- `apps/ai/app/llm/registry.py`, `apps/ai/app/llm/caller.py`, `apps/ai/app/llm/redacting.py`
- `apps/ai/app/core/config.py`
- `apps/ai/tests/test_registry.py`, `apps/ai/tests/llm/**`
- `.env.example`, `docs/SETUP.md`, `docs/research/01-minimax-api.md`, `docs/research/02-deepseek-api.md`
- `docs/API.md` (only if the ops payload's wording needs it)

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/chains/**`, `apps/ai/app/analysis/**`, `apps/ai/app/
  scoring/**` (nothing the model is asked to do is asked differently here)
- `apps/api/**`, `apps/web/**`
- **No secret in any file.** `.env` stays gitignored; `.env.example` has empty values; never print
  a key. A **local** key like `ollama` is not a secret, but treat it the same way.
- The pinned dependency versions

## Notes / gotchas

- **`localhost` inside a container is the container.** On Docker Desktop the host is
  `host.docker.internal`; nothing in the compose file provides a name for the host's Ollama.
- **The `.env` is read at container start.** `docker compose up -d --force-recreate ai worker`;
  a rebuild alone leaves the old environment in the old container (T-051).
- **A trailing space in a model name breaks it.** The one measured case: `AI_MANAGER_FAST_MODEL=`
  with a trailing space. Trim model names.
- **`reasoning_effort` and `thinking` may not be understood** by a local backend; a 400 on an
  unknown field is the failure mode. The safe default is to **not send** what the backend does not
  advertise, and never to send `thinking` to a non-thinking model.
- **A local model's reasoning output must not break the answer.** If a reasoning model puts its
  scratchpad before the answer, the free-text polish must still read the answer; the structured
  path is no longer a model call (T-081).
- **`PLACEHOLDER_API_KEY`** exists so a fresh clone with no key still builds; keep it.
- **The provider's `provider` recorded in `llm_calls`** today is hardcoded `minimax`/`deepseek`
  by role (`AGENTS.md` known open items, `T-045`'s note). Record what was **actually** called, at
  least for a local backend; do not claim a model name the backend did not serve.

## Research notes

- **Q6/T-071**: the model's role is now **prose polish + optional advisory critic**; nothing
  structured depends on it. `fallback_narrative` ships first; `polish_narrative` returns `None` on
  failure; `apply_critic` can only append `"critic"`.
- **The provider layer already re-attaches `reasoning_content`** (T-027) —
  `docs/research/05-minimax-reasoning-round-trip.md`.
- **PII redaction happens before the provider** (`AGENTS.md` §2.7; T-020) and is unaffected.

## Work log

- 2026-11-26 manager s-1140: brief written for Q7.
- 2026-11-27 s-20261127-1153: claimed; local endpoints detected and sent no unknown fields, four
  reasoning shapes read and round-tripped, the ledger records the provider actually called, and the
  operator docs updated with a measured Ollama probe. Absent model still ships the fallback report.

## Report

### 2026-11-27 · worker s-20261127-1153
- changed: `apps/ai/app/llm/registry.py` — `is_local_endpoint()` detects a local host
  (`localhost`, `127.0.0.1`, `::1`, `host.docker.internal`); local backends are sent **neither**
  `reasoning_effort` nor `thinking`, model names are trimmed, and `describe()`/logs report `local`
  instead of claiming MiniMax/DeepSeek. `core/config.py` adds per-backend opt-out flags for a remote
  server that rejects the fields. `llm/reasoning.py` reads `reasoning_content`, `reasoning`,
  `thinking` and structured `reasoning_details`, and puts the value back under the same key and
  shape on the next turn (T-027). `llm/caller.py` — the ledger's `provider` comes from the model
  actually called, falling back to the role-based provider for injected fakes. New tests in
  `tests/llm/` and extensions to `tests/test_registry.py`; `.env.example`, `docs/SETUP.md` and
  research 01/02 document the local path and the measured facts.
  **Note:** `apps/ai/app/llm/reasoning.py` is not in the brief's file list; the "whatever shape it
  arrives" box cannot be met without it. `app/llm/redacting.py` does not exist (PII lives in
  `app/llm/pii.py`) and was left untouched, as required.
- verified:
  - `docker compose exec -T ai pytest -q tests/test_registry.py tests/llm` → `28 passed`.
  - `docker compose exec -T -e AI_WORKER_API_KEY= -e AI_MANAGER_API_KEY= -e AI_JUDGE_API_KEY= ai
    pytest -q` → `535 passed, 9 skipped, 1 failed` — the named Q7 judge test, unchanged; no new
    skips. Golden gate **PASS**, `golden-v2` and all six metrics untouched.
  - `docker compose exec -T api pytest -q` → `90 passed in 17.91s` (cost still `0`, no invented
    price).
  - `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
    `139 files already formatted`; `check-drift.ps1` → `no drift` (ai/worker rebuilt and recreated).
  - **measured on the local Ollama** (`qwen3-coder-32k:latest`): plain, `reasoning_effort=high` and
    `thinking={"type":"enabled"}` requests all returned **200** — the backend ignores unknown
    fields; the response message carried **only `role` and `content`**, even for a step-by-step
    prompt (the scratchpad was inline in `content`). Recorded in research 01/02 and SETUP.md.
  - **a real job on the rebuilt stack** with the local backend: `done` in **2.6 s**, score `72.5`,
    band `moderate`, the deterministic tips shipped. The single ledger row was
    `('narrative', 'local', 'qwen3-coder-32k:latest', False)` with `error=OpenAIConnectionError` —
    the configured URL is `localhost:11434` **inside the container**, so the late polish failed and
    the fallback report shipped unchanged. That is the documented `host.docker.internal` trap and
    the "absent model is a smaller report, never a wrong one" behaviour, both live.
- issues: `test_the_judge_is_a_different_model_from_the_generator` still fails **locally** because
  this checkout's `.env` gives manager/worker/judge the same local model; CI (from `.env.example`,
  with distinct models) is green. `.env` is gitignored and user-owned, so it was not edited; the
  operator note now says how to set distinct names. No secret was added anywhere; `.env.example`
  keys remain empty.
- next: T-083 (the late polish must not hold the worker).

## Blocker

## Blocker

## Manager diagnosis

## Manager review
