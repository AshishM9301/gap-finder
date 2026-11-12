# 05 — MiniMax `reasoning_content` across a tool-call turn

**Question.** In a multi-turn tool-call conversation, does the model's thinking content survive the
round-trip — i.e. is the first turn's reasoning present in the second turn's request?

**Answer.** **Measured live** (2026-11-12, against OpenRouter). The verdict is `preserved` — with two
caveats that are part of the finding.

## What was measured

The stack now runs on **OpenRouter** (`https://openrouter.ai/api/v1`), not MiniMax's own API. Two
things changed, and both are recorded here because the next session will hit them.

### 1. The field name is `reasoning`, not `reasoning_content`

OpenRouter returns the thinking text as **`reasoning`** (plus a structured `reasoning_details`).
MiniMax's own API returns `reasoning_content`. The adapter preserves **whichever it was given, under
the same key** — sending `reasoning_content` to OpenRouter (or `reasoning` to MiniMax) is not the
same request.

### 2. The reasoning was being dropped *before* the adapter could see it

The `openai-python` client keeps a message's unknown fields in **`model_extra`** — but LangChain only
copies the fields in **`model_fields_set`** into `additional_kwargs`. `reasoning` is an *extra* field,
so it never reached `additional_kwargs` and the adapter was watching for a key that was not there.

`ReasoningPreservingChatOpenAI` therefore overrides **two** methods:

* `_create_chat_result` — moves the reasoning out of the provider's extra fields into
  `additional_kwargs` (the **response** side);
* `_get_request_payload` — puts it back into the outgoing assistant message (the **payload** side).

Before that fix the reasoning was lost even in an ordinary turn. After it, a live turn shows:

```
FIRST-TURN reasoning key: reasoning
FIRST-TURN reasoning: The user asks to call lookup_skill with name='postgres', then answer …
SECOND-TURN payload assistant: {…, 'reasoning': 'The user asks to call lookup_skill with name=…'}
VERDICT: preserved
```

### 3. The provider does not always hand the reasoning back

In a **tool-call** turn the provider returns the `reasoning` key **empty** — intermittently. Two runs
of the same spike:

* run A — `reasoning` present, the payload carried it back → `preserved`;
* run B — `reasoning` key present but **empty** → nothing to preserve.

So the honest statement is: **whenever the provider gives us the reasoning, we send it back**; whether
it gives it to us in a tool-call turn is the provider's business, and it varies. The live test
therefore **skips** when there is nothing to measure, and asserts our own contract when there is.

**Cost of the provider's behaviour:** when the reasoning is missing, a long tool chain reasons worse
(the model starts the next turn cold). That is a quality difference, not a failure.

## How to re-run it

```bash
# .env: AI_MANAGER_API_KEY=<redacted>
docker compose up -d ai
docker compose exec ai pytest -q tests/spike -k reasoning -s
```

The test performs a two-turn tool call (turn 1 asks for `lookup_skill`, the tool runs locally, turn 2
continues), prints the first-turn reasoning and the second-turn payload, and asserts that the
reasoning we were given is the reasoning we send back. `REASONING_ROUND_TRIP` in
`tests/spike/test_reasoning_round_trip.py` records the verdict (**`preserved`**).

## Evidence (key-free)

The stock converter output for an assistant message carrying
`additional_kwargs = {"reasoning_content": "THINKING-TEXT"}`:

```json
{"content": null, "role": "assistant", "tool_calls": [{"type": "function", "id": "call_1",
 "function": {"name": "t", "arguments": "{\"x\": 1}"}}]}
```

No `reasoning_content` key — the drop the adapter fixes. The OpenRouter shape is the same with
`reasoning` in place of `reasoning_content`.

## Gotchas

- **OpenRouter's API base is `https://openrouter.ai/api/v1`** — not `/v1`. The bare `/v1` returns
  OpenRouter's **website** with a `404` and an HTML body, which looks like a broken key.
- **OpenRouter accepts the bare model names** (`MiniMax-M3.1-Flash`, `deepseek-v4-pro`) and routes
  them itself — but the explicit `provider/model` slugs are what the config uses, so the routing is
  ours and not implicit.
- **MiniMax always thinks** and rejects `thinking: {"type": "disabled"}` with a `400`.
- **`temperature` is ignored by MiniMax**; do not build determinism on sampling.
- **The API key never appears in this note, the test, or a log**; the spike reads it from the env
  only, and a test asserts the note does not contain it.
- **Thinking tokens count against `max_tokens`.** An empty completion with
  `finish_reason: "length"` is a **token-budget** bug, not a refusal.
