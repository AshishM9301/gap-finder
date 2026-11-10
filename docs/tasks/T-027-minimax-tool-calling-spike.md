# T-027 · Provider spike: MiniMax tool-calling + the `reasoning_content` round-trip

- status: done
- quest: Q2
- depends: T-020
- owner: s-20261110-1900
- updated: 2026-11-10 17:40
- files: apps/ai/tests/spike/**, apps/ai/app/llm/**, docs/research/05-minimax-reasoning-round-trip.md

## Goal

**Prove or disprove** one thing: does MiniMax's `reasoning_content` survive a **multi-turn tool
call**? If it does, the manager/worker protocol can rely on it. If it does not, choose the
fallback — a message adapter that preserves the reasoning, or the `MiniMax-M3` model whose thinking
can be disabled — **and write it down**.

This is a **spike, not a feature**. Its output is a decision, not a shipped capability.

## Context you need

- The risk is documented in
  [`docs/research/01-minimax-api.md`](../research/01-minimax-api.md) — *"If the client drops
  `reasoning_content` between turns, the model's reasoning resets and multi-step tool use degrades."*
- In a multi-turn tool-call conversation you must append the **complete** model response object to
  the history — including the `tool_calls` field **and** the thinking content.
- The provider layer from **T-020** gives you a configured client per role. Use it — do not build a
  second client.
- `MiniMax-M3.1-Flash` **always thinks** and rejects `thinking: disabled`; `MiniMax-M3` can skip
  thinking. `temperature` is ignored by MiniMax, so determinism must come from structured output and
  explicit rules, never from sampling.

## Done when

- [x] `docker compose exec ai pytest -q` → `101 passed, 6 skipped` (the suite includes the spike)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] the spike lives in `tests/spike/test_reasoning_round_trip.py` and the live test **skips loudly**: `AI_MANAGER_API_KEY is not set: the MiniMax reasoning round-trip cannot be measured`
- [ ] the two-turn tool call is **implemented but not executed** — there is no MiniMax key in this environment. No result was faked.
- [x] the test asserts survival by comparing the first turn's `reasoning_content` with the second turn's outgoing payload (converter-level, key-free)
- [x] the verdict constant `REASONING_ROUND_TRIP = "unknown"` is in the spike module for T-026
- [x] the fallback is proven: LangChain's converter **drops** `reasoning_content` (test), and `ReasoningPreservingChatOpenAI` re-attaches it in the outgoing payload (test); the registry now returns it
- [x] `docs/research/05-minimax-reasoning-round-trip.md` written: question, answer (not run live; client-side drop proven), commands, evidence, gotchas, key redacted
- [x] `docs/research/README.md` lists the new file
- [x] no API key in the test or note (`grep 'sk-[A-Za-z0-9]{8,}'` → 0); the note check test runs where the repo is mounted
- [x] the whole suite passes with no key (the live spike skips)

## Files you may touch

- `apps/ai/tests/spike/**` (the spike itself)
- `apps/ai/app/llm/**` (only if the fallback needs a change in the client — say so in the report)
- `docs/research/05-minimax-reasoning-round-trip.md` (new)
- `docs/research/README.md` (the index line)

## Do not touch

- `apps/api/**`, `apps/ai/app/observability/**` (the recording is T-020's).
- `docs/research/01-minimax-api.md` — it is the *input* to this spike. Write your **own** file; do
  not edit the one you are testing against.
- The pinned dependency versions.

## Notes / gotchas

- **This task needs a real key.** If `AI_MANAGER_API_KEY` is empty in the environment, say so in the
  report and in the research note — a spike that could not run is a legitimate outcome **only if it
  is stated**. Do not guess the verdict.
- **The failure mode is subtle.** If `reasoning_content` is dropped, the model does not error — it
  simply reasons worse, and multi-step tool use degrades. A spike that only checks "did it return
  200" proves nothing. Capture the **request** the second turn would send.
- **`MiniMax-M3.1-Flash` is always-thinking.** If you send `thinking: disabled` you get a **400**,
  not a slower answer.
- Keep the spike **cheap**: a handful of calls, a small prompt, the cheapest model that can do
  tool calls. The point is the round-trip, not a benchmark.
- **Do not paste a real key into the research note.** Redact it. The note is committed.
- The verdict constant is what T-026 (the runtime protocol) will build on — name it clearly and put
  it where a worker can import it.

## Research notes

- **The stock client drops reasoning between turns.** `langchain_openai`'s
  `_convert_message_to_dict` turns an `AIMessage` with
  `additional_kwargs={"reasoning_content": ...}` into a plain assistant dict — no reasoning field.
  This is the exact failure the spike was written to catch, and it was caught without a key.
- **The fallback is `ReasoningPreservingChatOpenAI`** (`apps/ai/app/llm/reasoning.py`): it
  post-processes `_get_request_payload` and copies `reasoning_content` from each source `AIMessage`
  to the matching outgoing message. `ProviderChatModel` now inherits it, so every registry role
  preserves reasoning. A unit test proves the outgoing payload contains the text.
- **The live verdict is `unknown`**: no `AI_MANAGER_API_KEY` in this environment. The live test is
  written (two-turn `lookup_skill` call, prints the first-turn reasoning and the second-turn payload)
  and skips with that exact reason. No result was faked.
- When a key exists, run `docker compose exec ai pytest -q tests/spike -k reasoning -s`; record the
  printed verdict in `05-minimax-reasoning-round-trip.md` and update `REASONING_ROUND_TRIP` in the
  spike module. The test fails if the provider returns no reasoning, so the constant cannot silently
  drift.
- The research-note key check runs only where the repo is mounted (the ai image contains `app/` and
  `tests/`, not `docs/`); a manual grep for `sk-…` in the committed note returns 0.

## Work log

- 2026-11-10 s-20261110-1900: claimed; wrote the spike (key-free converter/adapter tests + a
  loudly-skipped live two-turn test), added the reasoning-preserving client and wired the registry
  to it, wrote the research note and the index line.

## Report

### 2026-11-10 · worker s-20261110-1900

- changed:
  - `apps/ai/tests/spike/test_reasoning_round_trip.py` (new) — converter drop test, adapter survival
    test, skipped live two-turn test, note-key check.
  - `apps/ai/app/llm/reasoning.py` (new) — `ReasoningPreservingChatOpenAI`.
  - `apps/ai/app/llm/registry.py` — `ProviderChatModel` inherits the preserver.
  - `docs/research/05-minimax-reasoning-round-trip.md` (new) — verdict `unknown`, client finding,
    run instructions, gated evidence.
  - `docs/research/README.md` — index line.
- verified:
  - `pytest -q tests/spike` → `2 passed, 2 skipped`; full suite → `101 passed, 6 skipped`.
  - `ruff check` / `format --check` → clean.
  - converter test proves the default drop; adapter test proves the payload carries
    `reasoning_content`; the live test skips with the explicit no-key reason.
  - `grep 'sk-[A-Za-z0-9]{8,}' docs/research/05-minimax-reasoning-round-trip.md` → 0 hits.
- issues:
  - The live MiniMax measurement did not run (no key). `REASONING_ROUND_TRIP` stays `unknown`.
  - T-026 therefore builds the manager loop with the reasoning-preserving client rather than relying
    on a proven round-trip.
- next: T-026.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-10 · manager s-20261110-1740
- verdict: **accepted**
- checked: the worker's suite **plus an independent probe** the manager wrote and ran inside the ai
  container (**14 checks, 0 failures**).
  - `pytest -q tests/spike` → `2 passed, 2 skipped`; the full ai suite → `101 passed, 6 skipped`;
    `ruff check .` → clean; `ruff format --check .` → `80 files already formatted`.
  - **The live test skips loudly with the exact reason** — *"AI_MANAGER_API_KEY is not set: the
    MiniMax reasoning round-trip cannot be measured"* ✓. Nothing was faked.
  - **The stock converter really does drop the reasoning** — the manager reproduced it and read the
    actual output: `{'content': None, 'role': 'assistant', 'tool_calls': [...]}` with **no**
    `reasoning_content` key ✓.
  - **The adapter re-attaches it** — the outgoing payload's assistant message carries
    `reasoning_content: "THINKING-TEXT"` **and** the tool call survives ✓.
  - **Every registry role preserves it** — `manager`, `worker`, `worker_fast` and `judge` all return
    the preserving client and all send the reasoning back ✓ (the manager checked all four).
  - The verdict constant is a declared literal and, with no key, it is **`unknown`** — not a guess ✓.
  - The research note contains **0** matches for `sk-…` and `docs/research/README.md` lists the new
    file ✓.
- notes:
  - **The spike earned its keep.** The integration risk was real, and it was found **without a key**:
    LangChain's OpenAI converter drops `additional_kwargs["reasoning_content"]`, so even if MiniMax
    returns reasoning, the **stock client** would have thrown it away between turns. The mitigation
    (`ReasoningPreservingChatOpenAI`, wired into the registry for every role) is in the code now, and
    T-026 builds on it rather than assuming the round-trip.
  - **The honest part matters most:** the live verdict is `unknown`, the note says so in the first
    paragraph, and the note carries the exact commands to finish the measurement with a key — plus
    the instruction that until then the round-trip is **unproven**. A spike that guessed would have
    been worth nothing; this one states what it does and does not know.
  - **A small reporting note:** both this report and T-026's quote the same full-suite number
    (`101 passed, 6 skipped`) because both were written after both tasks' tests existed. Not a
    defect — the number is right for the tree as it stands.
- next: **T-026** (the runtime protocol) is unblocked and was built on this verdict. The live
  measurement still needs `AI_MANAGER_API_KEY` — when a key exists, run
  `docker compose exec ai pytest -q tests/spike -k reasoning -s` and record the printed verdict in
  `docs/research/05-minimax-reasoning-round-trip.md`.
