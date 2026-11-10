# 05 — MiniMax `reasoning_content` across a tool-call turn

**Question.** In a multi-turn tool-call conversation with MiniMax (`MiniMax-M3.1-Flash`), does the
thinking content survive the round-trip — i.e. is the first turn's `reasoning_content` present in the
second turn's request?

**Answer.** **Not measured live in this environment** (`AI_MANAGER_API_KEY` is empty). The verdict
constant is therefore `unknown`, not a guess.

What *was* measured without a key — and it matters more than it looks:

- LangChain's OpenAI message converter **drops** `additional_kwargs["reasoning_content"]` when it
  builds the outgoing request. A first-turn assistant message with reasoning becomes a plain
  `{role: "assistant", content, tool_calls}` in the next request.
- `apps/ai/app/llm/reasoning.py` adds a `ReasoningPreservingChatOpenAI` that re-attaches
  `reasoning_content` to the outgoing assistant message; the registry now returns it for every role.
  A unit test verifies the payload contains the reasoning text.
- So even if MiniMax returns reasoning, the **stock client** would lose it; with the adapter it is
  sent back. Whether MiniMax actually returns the field into `additional_kwargs` remains to be seen
  with a key.

**How to finish it with a key:**

```bash
# .env: AI_MANAGER_API_KEY=<redacted>
docker compose up -d ai
docker compose exec ai pytest -q tests/spike -k reasoning -s
```

The test performs a two-turn tool call (turn 1 asks for `lookup_skill`, the tool runs locally, turn 2
continues), prints the first-turn reasoning and the second-turn assistant payload, and fails if the
provider returns no reasoning. Record the printed verdict here and update
`REASONING_ROUND_TRIP` in `tests/spike/test_reasoning_round_trip.py`.

**Evidence (key-free).** The stock converter output for an assistant message carrying
`additional_kwargs = {"reasoning_content": "THINKING-TEXT"}`:

```json
{"content": null, "role": "assistant", "tool_calls": [{"type": "function", "id": "call_1",
 "function": {"name": "t", "arguments": "{\"x\": 1}"}}]}
```

No `reasoning_content` key — the drop the adapter fixes.

**Gotchas.**

- `MiniMax-M3.1-Flash` always thinks and rejects `thinking: {"type": "disabled"}` with a 400.
- `temperature` is ignored by MiniMax; do not build determinism on sampling.
- The API key never appears in this note, the test, or a log; the spike reads it from the env only.
- Until a key runs the live test, treat the round-trip as unproven: the manager must keep the full
  assistant message (adapter) rather than rely on the stock conversion.
