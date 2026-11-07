# T-027 · Provider spike: MiniMax tool-calling + the `reasoning_content` round-trip

- status: ready
- quest: Q2
- depends: T-020
- owner: -
- updated: 2026-11-08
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

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] the spike is a **test or a script under `apps/ai/tests/spike/`** (not a one-off in a shell) and
      it is **skipped, loudly**, when no API key is present — it must not fail the suite and it must
      not fake a result
- [ ] the spike performs a **two-turn tool call** against MiniMax: turn 1 asks for a tool, the
      tool is executed locally, turn 2 continues from the tool result
- [ ] the spike **asserts whether the reasoning survived**: it compares the reasoning content present
      in the second turn's request with the first turn's response, and it prints both
- [ ] the spike records the **verdict** as a named constant in the code — `REASONING_ROUND_TRIP =
      "preserved" | "dropped" | "unknown"` — so T-026 can read it instead of guessing
- [ ] if the reasoning is **dropped**, the spike **also proves the fallback**: either a message
      adapter that re-attaches `reasoning_content` (and a test that it survives) or the switch to
      `MiniMax-M3`
- [ ] the decision is written down in
      **`docs/research/05-minimax-reasoning-round-trip.md`** — the question, the answer, the exact
      commands, the raw evidence (the request/response shapes, with **no API key and no user
      content** in the paste), and the gotchas
- [ ] `docs/research/README.md` lists the new file
- [ ] **no API key in the repository, in the test, or in the research note** — a test asserts that
      the key is not in the file, and the note shows the key redacted
- [ ] **the whole suite still passes with no key set** (the spike skips)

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
