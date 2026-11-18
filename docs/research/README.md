# RESEARCH CACHE

Read before you search the web. If a topic is not here, research it **once**, write it into a numbered
file here, and cite that file in your task's `## Research notes`. Never make two sessions pay for the
same lookup.

| File | Covers |
|---|---|
| [`00-versions.md`](00-versions.md) | Every pinned dependency version and the rule for pinning one |
| [`01-minimax-api.md`](01-minimax-api.md) | The manager's provider: base URL, models, the always-thinks quirk, reasoning effort, the `reasoning_content` round-trip |
| [`02-deepseek-api.md`](02-deepseek-api.md) | The worker's provider: base URL, models, thinking parameters, the Anthropic-compatible endpoint |
| [`03-langchain-v1.md`](03-langchain-v1.md) | `create_agent`, the middleware catalogue, structured output, checkpointers, LangGraph |
| [`04-pgvector.md`](04-pgvector.md) | `halfvec`, HNSW, cosine ops, iterative scans, hybrid search, the zero-vector trap |
| [`05-minimax-reasoning-round-trip.md`](05-minimax-reasoning-round-trip.md) | Does `reasoning_content` survive a tool-call turn? The stock client drops it; the adapter preserves it; the live verdict is pending a key |
| [`06-the-splitter-and-rag-recall.md`](06-the-splitter-and-rag-recall.md) | What LangChain v1 actually ships (`langchain.text_splitter` does not exist; the splitters are a separate package), why the repo's own chunker is better here, and why retrieval may never decide what a gap is |

## How to add one

Create `docs/research/<n>-<topic>.md` with:

1. **Question** — what was actually being answered.
2. **Answer** — the facts, with the exact versions/URLs/licences.
3. **Verified how** — the command that was run, so the next person can re-check it cheaply.
4. **Gotchas** — the traps (prerelease tags, casing bugs, rate limits, policy limits).

Keep it under ~150 lines. Link it from the task file that needed it.
