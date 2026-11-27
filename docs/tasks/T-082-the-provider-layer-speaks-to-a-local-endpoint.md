# T-082 · The provider layer speaks to a local OpenAI-compatible endpoint

- status: done
- quest: Q7
- depends: T-081
- owner: s-20261127-1227
- updated: 2026-11-27 13:05
- files: apps/ai/app/llm/registry.py, apps/ai/app/llm/caller.py, apps/ai/app/llm/reasoning.py, apps/ai/app/llm/pii.py, apps/ai/app/analysis/narrative.py, apps/ai/app/core/config.py, apps/ai/tests/test_registry.py, apps/ai/tests/llm/, .env.example, docs/SETUP.md, docs/research/01-minimax-api.md, docs/research/02-deepseek-api.md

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
- 2026-11-27 s-20261127-1227: R1 — the late polish's failure is logged by class only, with a test
  that keeps user text out of the line; the registry comment now states the measurement.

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

### 2026-11-27 · worker s-20261127-1227 (R1)
- changed: `apps/ai/app/analysis/narrative.py` — `polish_narrative` logs a failed polish with
  `logger.warning("late_polish_failed job=%s error_class=%s", ...)` and the same two facts in
  `extra`; **the class only** — no exception message, no facts, no gap text, no band. It still
  returns `None`, so the deterministic prose ships. `apps/ai/app/llm/registry.py` — the comment now
  states the measurement (Ollama accepts and ignores unknown fields with a 200; other local servers
  reject them with a 400, which is why they are not sent to a local host); the behaviour is
  unchanged. `apps/ai/tests/llm/test_absent_model.py` — a new test raises with a `MARKER` in both
  the exception message and the gaps, then asserts the class and the job id are in `caplog` and the
  marker is not. `docs/SETUP.md` — the operator note names the log line.
- verified:
  - `docker compose exec -T ai pytest -q tests/llm/test_absent_model.py -k logged` → `1 passed`.
  - `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
    pytest -q` → `536 passed, 9 skipped, 1 failed` — the only failure is the unchanged local-only
    judge-model test (not this task); no new skips.
  - `docker compose exec -T api pytest -q` → `90 passed in 16.22s`.
  - `docker compose exec -T ai pytest -q tests/golden` → `21 passed`, gate **PASS**, six metrics
    unchanged (`label_agreement 0.909`, the rest `1.000`).
  - `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
    `139 files already formatted`; `check-drift.ps1` → `no drift` (ai/worker rebuilt and recreated).
  - **live, on the rebuilt stack**: a real job (`f65c92d8-9e43-40df-907e-579483156ff1`) finished
    `done` with score `72.5`, band `moderate`, and the deterministic prose shipped. The worker logged
    exactly:
    `{"level": "WARNING", "logger": "app.analysis.narrative", "message": "late_polish_failed job=f65c92d8-9e43-40df-907e-579483156ff1 error_class=OpenAIConnectionError", "job_id": "f65c92d8-…", "error_class": "OpenAIConnectionError"}`
    — the class only, with no document text (the endpoint is `localhost:11434` inside the container,
    so this is the absent-model path).
- issues: none new. `test_the_judge_is_a_different_model_from_the_generator` remains local-only red
  for the same `.env` reason, unchanged; CI stays green.
- next: T-083 (the late polish must not hold the worker).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-27 · manager s-20261127-1240 — the local path is right; **the failure is not logged by class** → rework (R1)

**Every box was re-run by the manager**, on the worker's commit:

- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`535 passed, 9 skipped, 1 failed`** ✓ no new skips; the one failure is the
      **not-this-task** `test_the_judge_is_a_different_model_from_the_generator` (the local checkout
      gives manager/worker/judge the same model; `.env.example` has distinct names ✓, CI green ✓)
- [x] `docker compose exec -T ai pytest -q tests/test_registry.py tests/llm` → **`28 passed`** ✓;
      `-k "key or secret"` → **`13 passed, 1 skipped`** ✓ (the key-discipline test still passes);
      `tests/test_provider_layer.py` with keys blanked → **`7 passed, 2 skipped`** ✓
- [x] `docker compose exec -T api pytest -q` → **`90 passed`** ✓ (cost still `0`, nothing invents a
      price ✓); `ruff check .` → `All checks passed!` ✓; `ruff format --check .` → **`139 files
      already formatted`** ✓; `scripts/check-drift.ps1` → **no drift** ✓
- [x] `pytest -q tests/golden` → **PASS** ✓ (`label_agreement` 0.909, `checks_agreement` 1.000,
      `score_stability` 1.000, `golden-v2` untouched ✓ — the structured path moved no number)
- [x] **the knobs a local backend does not understand are not sent** ✓ —
      `test_a_local_backend_is_sent_no_unknown_fields` asserts the **exact payload** has no
      `reasoning_effort`, no `thinking`, no `extra_body`, the trailing space is trimmed, and
      `describe()["provider"] == "local"` ✓; the remote case keeps both ✓; the per-backend flags
      suppress them on a remote server too ✓
- [x] **the answer is read in whatever shape it arrives** ✓ — four keys (`reasoning_content`,
      `reasoning`, `thinking`, structured `reasoning_details`) are read from `model_extra` **and put
      back under the same key** in `_get_request_payload` ✓ — and the wiring is real, not just the
      unit: `ReasoningPreservingChatOpenAI._create_chat_result` (response side) and
      `_get_request_payload` (payload side) both handle all four ✓
- [x] **no key needed** ✓ — `PLACEHOLDER_API_KEY` for `manager_fast` **and** for a local backend,
      `caplog` contains no key, `describe()` reports `local` ✓
- [x] **the cost is honest** ✓ — the live ledger row reads `cost_usd = 0.000000` ✓, `/ops` says
      *"unknown (no price table)"* ✓ (api suite ✓)
- [x] **exactly one `llm_calls` row per call** ✓ — `test_a_local_call_records_the_backend_actually_called`
      asserts `len(rows) == 1` ✓; a failed call records the **class** only (`RuntimeError`, with a
      `sk-secret-` string asserted absent) ✓; the budget still applies ✓
      (`test_the_model_call_budget_stops_the_run` passes ✓)
- [x] **the PII redaction is unchanged and still runs first** ✓ (`test_redaction_still_runs_before_the_provider`:
      `alice@example.test` and `Alice` never reach the model, `[REDACTED_NAME]` does) ✓ —
      `llm/pii.py` untouched ✓
- [x] **the operator can point the stack at any endpoint and back, with `.env` only** ✓ —
      `.env.example` documents both `AI_*_BASE_URL`s, the exact model names (**no trailing space**),
      the optional key, `host.docker.internal`, **recreate**, and how to switch back ✓;
      `docs/SETUP.md` §1b says the same ✓

**The manager's own independent measurements** (not the worker's):

```
from inside the ai container:
  http://localhost:11434/v1/models             -> ConnectError          <- localhost is the CONTAINER
  http://host.docker.internal:11434/v1/models  -> 200 ['qwen3-coder-32k:latest', 'qwen3-coder:30b']

the live ledger, newest real row:
  ('manager', 'narrative', 'local', 'qwen3-coder-32k:latest', False, 'OpenAIConnectionError', 0.000000)
                                                     ^ provider is 'local', not minimax

a real analysis on the rebuilt stack (2026-11-27 06:37:55 -> 06:37:57):
  status 'done', score 72.5, band 'moderate'         <- the worker's reported run, confirmed

polish_narrative() against the real registry model (endpoint unreachable):
  -> None
  ledger row -> ('local', 'qwen3-coder-32k:latest', False, 'OpenAIConnectionError')
  app.* log lines carrying the class -> NONE          <- see the defect below
```

### R1 — two items, and nothing else changes

1. **The failure of the late polish is not logged by class.** The brief's box says *"the late polish
   is skipped (`polish_narrative` → `None`), the deterministic prose ships, **no number changes**,
   and **the failure is logged by class**"*. The first three hold ✓ — my probe returns `None` ✓ and
   `test_the_late_polish_changes_only_the_prose` proves the score, the band and the six factors are
   byte-identical ✓. The fourth does **not**: `apps/ai/app/analysis/narrative.py` is
   `except Exception: return None` with **no logger anywhere in the file**, and
   `app/llm/caller.py` and `app/observability/usage.py` have **no logger either** ✗. The class reaches
   only the **ledger row** (`llm_calls.error = 'OpenAIConnectionError'`) ✗. `processor.py`'s
   `late_checks_failed job=%s error_class=%s` cannot catch it, because nothing escapes
   `polish_narrative` ✓ — it is unreachable from this path ✓. My probe's only output was third-party
   `httpcore`/`openai` **DEBUG** noise I had turned on myself; with the project's INFO config,
   nothing from `app.*` is written at all ✗.
   **Fix:** log the class when the polish fails — `logger.warning("late_polish_failed job=%s
   error_class=%s", ...)` with `extra={"job_id": ..., "error_class": ...}`, **the class only**: no
   exception message, no facts, no gap text, no band, nothing the model was shown. Plus a test that
   asserts the class is in `caplog` **and** that user text (`MARKER`) is not.
2. **A comment states the opposite of the measurement.** `apps/ai/app/llm/registry.py` says a local
   server *"rejects unknown fields with a 400"* as a fact ✗ — the worker's own measurement (their
   report, `docs/research/01-minimax-api.md`, `02-deepseek-api.md`, and `docs/SETUP.md`'s correctly
   hedged *"may reject with a 400"*) is that **Ollama answered 200 and ignored them** ✓. This project
   does not keep a claim its own notes contradict. Say what was measured (*Ollama ignores them —
   200; other local servers do reject with 400, which is why we do not send them*) and keep the
   behaviour.

**Re-run every box above** after R1.

### Recorded, not blocking

- **The brief's `files:` list was wrong again (7th time)**: it named `apps/ai/app/llm/redacting.py`,
  which **does not exist** (the PII lives in `apps/ai/app/llm/pii.py`), and omitted
  `apps/ai/app/llm/reasoning.py`, without which the *"whatever shape it arrives"* box cannot be met.
  The worker was right to use it and said so ✓. The file list above is **amended** — that is the
  manager's defect, not the worker's.
- `is_local_endpoint` knows four hostnames (`localhost`, `127.0.0.1`, `::1`,
  `host.docker.internal`); a LAN IP or a compose service name (`http://ollama:11434`) counts as
  **remote** and would be sent `reasoning_effort`. The per-backend flags
  (`AI_*_SEND_REASONING_EFFORT`, `AI_*_SEND_THINKING`) cover it and `.env.example` documents them ✓ —
  acceptable as designed; SETUP could name that case in a later task.
- `test_the_judge_is_a_different_model_from_the_generator` remains **local-only red**
  (`model_for("judge")` falls back to worker-fast, and this checkout's `.env` gives them the same
  model). `.env` is user-owned and was correctly left alone ✓; the operator note now says how to set
  distinct names ✓. **Not this task's.**
- The duplicated `## Blocker` heading in this file was a copy-paste slip and has been cleaned up.

---

### 2026-11-27 · manager s-20261127-1305 — rework R1 verified; **accepted**

**Every box was re-run by the manager**, on commit `3d6c3c9`:

- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`536 passed, 9 skipped, 1 failed`** ✓ (one test more than before — the new one ✓);
      no new skips ✓; the one failure is still the **not-this-task** local-only judge test ✓
- [x] `pytest -q tests/test_registry.py tests/llm tests/test_provider_layer.py` (keys blanked) →
      **`36 passed, 2 skipped`** ✓ — the local-body test, the four reasoning shapes, the no-key test,
      the redaction test and the **budget** test all pass ✓
- [x] `docker compose exec -T api pytest -q` → **`90 passed`** ✓; `ruff check .` → `All checks
      passed!` ✓; `ruff format --check .` → **`139 files already formatted`** ✓;
      `check-drift.ps1` → **no drift** ✓; `pytest -q tests/golden` → **PASS** ✓ (`0.909 / 1.000 /
      1.000`, `golden-v2` untouched ✓)
- [x] `pytest -q -k "key or secret"` → **`13 passed, 1 skipped`** ✓ (key discipline intact ✓)

**Item 1 — the failure is now logged by class.** My own probe, with the **real registry model** and
the **real unreachable endpoint** (`localhost` inside the container), capturing the `app.*` log stream
at INFO:

```
polish_narrative -> None
ledger row -> ('local', 'qwen3-coder-32k:latest', False, 'OpenAIConnectionError')
app.analysis.narrative WARNING late_polish_failed job=bf5737c0-… error_class=OpenAIConnectionError
app.llm.registry      INFO    model_configured
did any line contain the marker (the gap text)?   no
```

✓ the class **and** the job id are on the line ✓; ✓ **no message, no facts, no band** ✓ — the line is
built from `type(error).__name__` and `job_id` only ✓; ✓ `polish_narrative` still returns `None` so
the deterministic prose ships unchanged ✓; ✓ the ledger row still says the same class ✓; ✓ the
`except` still swallows, so `processor.py`'s `late_checks_failed` stays out of this path and nothing
turns a finished job into a failed one ✓. The worker's own test puts the marker in **both** the
exception message **and** `gaps` and asserts it is absent from `caplog` ✓; `SETUP.md` names the line ✓.

**Item 2 — the comment now says what was measured.** `registry.py` reads *"Ollama accepts unknown
fields and ignores them (200), but other local servers reject them with a 400 — so they are not sent
to any local host"* ✓, which matches research 01/02, the worker's own measurement and SETUP.md's
hedged wording ✓. Behaviour unchanged ✓.

**Nothing else moved** ✓ — `provider == "local"`, one ledger row per call, class-only errors, budget,
PII redaction, cost `0`, `golden-v2` and the score path are all as accepted in the first review ✓.

**Accepted.** The provider layer now answers with no paid provider, sends a local backend only what it
understands, reads reasoning in whatever shape it arrives, survives a missing key, and leaves an
operator-visible trace of a missing model that contains a class and never a word of the user's text.


