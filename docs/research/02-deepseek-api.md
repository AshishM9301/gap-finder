# 02 — DeepSeek API (the worker's provider)

**Question.** How do we call DeepSeek from Python, which models exist, and what is different about
its reasoning parameters?

**Answer.**

### Endpoint and models

```
base_url : https://api.deepseek.com
api_key  : your DeepSeek key
```

| Model | Use |
|---|---|
| `deepseek-v4-pro` | the worker on hard steps (reasoning, synthesis, tricky extraction) |
| `deepseek-flash` | the worker on bulk steps (classification, alias normalisation, formatting) |

> `deepseek-flash` is currently served by DeepSeek-V4.1-Flash-1017; the calling method is unchanged.
> The legacy names `deepseek-v4-flash` and `deepseek-v4-flash-vision-exp` are still accepted but the
> models behind them are retired and are billed at the Flash price. **Use `deepseek-flash` and
> `deepseek-v4-pro`; do not use the legacy names.**

The API is OpenAI-compatible (and also Anthropic-compatible — see below). `langchain-openai` with a
custom `base_url` covers it.

### Local OpenAI-compatible backends (measured 2026-11-27, T-082)

The same OpenAI-compatible client covers an Ollama (or any local) endpoint: set
`AI_WORKER_BASE_URL=http://host.docker.internal:11434/v1`, an exact model name, and an empty key.
The registry omits `reasoning_effort` and `thinking` for a local host; on a remote backend that
rejects them, `AI_WORKER_SEND_REASONING_EFFORT=0` / `AI_WORKER_SEND_THINKING=0` turn them off.

Measured on a local Ollama with `qwen3-coder-32k:latest`: both unknown fields were **accepted and
ignored** (HTTP 200); the response had only `role` and `content`. A reasoning-shaped prompt put its
scratchpad inline in `content` rather than in a separate reasoning field. The free-text polish
parses the JSON object out of `content`, so this does not break the report; the structured path is
no longer a model call (T-081). A local model has no price table — cost stays `0` and `/ops` keeps
saying *"unknown (no price table)"*.

### Reasoning parameters

```jsonc
{
  "model": "deepseek-flash",
  "messages": [ … ],
  "thinking": { "type": "enabled" },
  "reasoning_effort": "high",
  "stream": false
}
```

| Parameter | Behaviour |
|---|---|
| `thinking` | `{"type": "enabled"}` turns reasoning on |
| `reasoning_effort` | `"high"` (and lower) controls how hard it thinks |
| `max_tokens` | as usual — check whether thinking tokens count against it for our models before assuming |
| `stream` | `true` for SSE token streaming |

### The Anthropic-compatible endpoint

```
base_url (Anthropic) : https://api.deepseek.com/anthropic
```

Useful if we ever want the Anthropic client instead of the OpenAI one. We do **not** use it: the
OpenAI-compatible path is uniform with MiniMax, so one client implementation covers both providers.

### Agent integrations

DeepSeek publishes an agent-harness guide and lists integrations with Claude Code, Codex, OpenCode,
Cline, and others. Not needed for us — we use LangChain's own harness — but it confirms the models
work as a coding/agent backend.

**Verified how** (2026-11-06): `https://api-docs.deepseek.com/` — the "Your First API Call" page
lists the base URLs and the current model names.

**Gotchas**

- The legacy model names still work but point at retired models — they will be removed.
- `deepseek-flash` and `deepseek-v4-pro` have different price points. Route bulk work to flash.
- The Anthropic-compatible endpoint is a **different base URL** — mixing it up with the OpenAI one
  gives confusing 404s.
- Pricing and rate limits change; check `https://api-docs.deepseek.com/quick_start/pricing` if a
  cost number looks wrong, and record it here rather than re-searching.
