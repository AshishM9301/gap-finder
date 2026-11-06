# 01 — MiniMax API (the manager's provider)

**Question.** How do we call MiniMax from Python, which models exist, and what breaks if we treat it
like a normal OpenAI endpoint?

**Answer.**

### Endpoint and models

```
base_url : https://api.minimax.io/v1
api_key  : your MiniMax key
```

| Model | Context | Note |
|---|---|---|
| `MiniMax-M3.1-Flash` | 1,000,000 | the manager. **Always thinks.** Tunable thinking depth |
| `MiniMax-M3` | 1,000,000 | the cheap path. Thinking can be disabled |

Both accept text, image and video input; audio is not supported. The API is OpenAI-compatible, so
`langchain-openai`'s `ChatOpenAI` with a custom `base_url` works — no MiniMax-specific package.

### The parameters that differ from OpenAI

| Parameter | Behaviour |
|---|---|
| `reasoning_effort` | `low` \| `medium` \| `high` \| `xhigh` \| `max`. **`MiniMax-M3.1-Flash` only.** Defaults to `max`. `none` is rejected with a 400 |
| `thinking` | `{"type": "disabled" \| "adaptive"}`. `M3.1-Flash` **always** thinks and returns **400** if you send `disabled`. `MiniMax-M3` skips thinking when `adaptive` |
| `reasoning_content` | the thinking text comes back in this separate field (or inline in `<think>` tags if `reasoning_split` is false) |
| `reasoning_split` | `true` → thinking separated into `reasoning_content`. `M3.1-Flash` does not support `false` |
| `max_tokens` | **thinking tokens count toward it.** Too small ⇒ empty content with `finish_reason: "length"`. Prefer `max_completion_tokens` |
| `temperature` / `top_p` | **ignored** — always 1 and 0.95. Do not build anything that relies on sampling |
| `service_tier` | `standard` \| `priority` (1.5× price, better admission). Not available on `M3.1-Flash` |
| `n` | must be `1` |
| `function_call` | deprecated and unsupported — use `tools` |
| `max_completion_tokens` | the modern length cap. Use this one |

### Tool calling

In multi-turn tool-call conversations you must append the **complete** model response object to the
history — including the `tool_calls` field **and** the thinking content — so the reasoning chain
stays continuous.

> **This is our highest integration risk.** If the client drops `reasoning_content` between turns,
> the model's reasoning resets and multi-step tool use degrades. **T-027 is a spike to prove the
> round-trip before anything is built on it.** If it fails: write a thin message adapter that
> preserves `reasoning_content`, or use `MiniMax-M3` (thinking can be disabled) for the manager.

### Practical settings for our use

```
model            = "MiniMax-M3.1-Flash"
reasoning_effort = "high"        # set explicitly - the default is max (slow, expensive)
max_completion_tokens = 4096     # generous - thinking tokens count against it
tools            = [...]         # tools work
```

**Verified how** (2026-11-06): `https://platform.minimax.io/docs/api-reference/text-openai-api` —
the OpenAI-SDK page of the MiniMax docs (the docs also serve markdown with a `.md` suffix, and
`https://platform.minimax.io/docs/llms.txt` indexes every page).

**Gotchas**

- Forgetting `reasoning_effort` means you silently pay for `max` thinking on every call.
- Setting `temperature: 0` does nothing. Determinism must come from structured output + explicit
  rules, not from sampling.
- An empty completion with `finish_reason: "length"` is a **token-budget bug**, not a model refusal.
  Retry with a bigger budget.
- `M3.1-Flash` + `thinking: disabled` → HTTP 400.
- The docs use `abab` style model names in older examples — the current names are `MiniMax-M3` and
  `MiniMax-M3.1-Flash`.
