# 03 — LangChain v1 (agents, middleware, structured output)

**Question.** What is the current LangChain Python API for building the manager/worker agents, what
middleware exists, and how do we get validated output?

**Answer.**

### `create_agent` — the harness

```python
from langchain.agents import create_agent

agent = create_agent(
    model="anthropic:claude-sonnet-5",     # or a ChatOpenAI instance with our own base_url
    tools=[...],
    middleware=[...],
    system_prompt="…",
    response_format=Answer,                # a Pydantic model
    checkpointer=InMemorySaver(),
)
result = agent.invoke({"messages": [...]}, config)
result["structured_response"]              # Answer(summary=…, confidence=…)
```

| Argument | Meaning |
|---|---|
| `model` | a `"provider:model"` string **or** an initialised chat model (we pass `ChatOpenAI` instances configured per role) |
| `tools` | callables, `@tool` functions or tool dicts |
| `middleware` | plugins that shape the loop (see below) |
| `response_format` | a Pydantic model → validated structured output in `structured_response` |
| `checkpointer` | persists state across `thread_id`s; **required** by `HumanInTheLoopMiddleware` and `ModelCallLimitMiddleware` |
| `state_schema` | a subclass of `AgentState` to add custom state fields |
| `context_schema` + `context` | per-run data (user id, flags) that tools and middleware read via `runtime.context` |

**Invocation:** `config={"configurable": {"thread_id": "…"}}` scopes the conversation;
`context=Context(...)` carries per-run data. Both are usually passed together.

**Streaming:** `agent.stream_events({"messages": [...]}, version="v3")` yields snapshots for
progress UIs.

### The middleware catalogue (prebuilt, provider-agnostic)

| Middleware | Use it for |
|---|---|
| `ToolErrorMiddleware` | turn a tool exception into a message the model can recover from (`on_error` callback) |
| `ToolRetryMiddleware` | exponential backoff on tool calls (`max_retries`, `backoff_factor`, `initial_delay`, `jitter`) |
| `ModelRetryMiddleware` | exponential backoff on model calls; with `langchain>=1.3.16` it retries *retryable* model errors by default |
| `ModelFallbackMiddleware` | try a second model when the first fails — our provider-availability net |
| `ModelRefusalMiddleware` | raise instead of treating a refusal as an answer (needs `langchain>=1.4.9`) |
| `SummarizationMiddleware` | compress the history when the context fills (`trigger`, `keep`) |
| `HumanInTheLoopMiddleware` | pause for approval before a tool runs (needs a checkpointer) |
| `ModelCallLimitMiddleware` | `thread_limit` / `run_limit` — **our cost guard** (needs a checkpointer) |
| `ToolCallLimitMiddleware` | per-tool or global call caps — our search budget |
| `PIIMiddleware` | detect and redact identifiers before a model call; `strategy` = redact / mask / block / hash; `apply_to_input` / `apply_to_output` / `apply_to_tool_results`; custom `detector` regex or callable |
| `TodoListMiddleware` | gives the agent a `write_todos` tool — its plan becomes our progress list |
| `LLMToolSelectorMiddleware` | pick the relevant tools with a cheap model when there are many |
| `ModelFallback` + `ModelRefusal` | order matters: put fallback **before** refusal so the fallback catches the refusal |
| `RubricMiddleware` *(beta, from `deepagents>=0.6.5`)* | declare what "done" looks like as a rubric; the agent self-evaluates and iterates until the rubric is satisfied or `max_iterations` is hit |

**Ordering matters.** Middleware wraps the loop from the outside in: retries must be *inside* the
error handler for the error handler to see the final failure.

### Structured output

Two ways:
1. `with_structured_output(PydanticModel)` on a chain — the classic LCEL path.
2. `create_agent(..., response_format=PydanticModel)` → `result["structured_response"]`.

Both produce a validated object. **That object is what the deterministic gate checks** — the model
cannot invent a field, and a validation failure is a hard error rather than prose that happens to
look right.

### LangGraph underneath

`create_agent` returns a compiled LangGraph. You can drop the agent (middleware and all) into a
`StateGraph` as a node, and every middleware hook keeps working. Use this when the topology is more
than "loop until done" — for example: classify first, then route to one of several agents.

Checkpointers: `InMemorySaver` for tests, `langgraph-checkpoint-postgres` for real runs (resumable,
inspectable state).

### The model registry

`init_chat_model("provider:model")` is the switchboard, and `ChatOpenAI(base_url=…)` covers both our
providers. Model profiles (context size) can be supplied so `SummarizationMiddleware` can compute
token budgets:

```python
model = init_chat_model("gpt-5.5", profile={"max_input_tokens": 100_000})
```

**Verified how** (2026-11-06): `https://docs.langchain.com/oss/python/langchain/agents`,
`…/langchain/middleware`, `…/langchain/middleware/built-in`. The docs serve markdown with a `.md`
suffix and index everything at `https://docs.langchain.com/llms.txt`.

**Gotchas**

- `RubricMiddleware` is **beta** and lives in `deepagents`, not `langchain`. Treat it as an
  experiment; our own critic is the stable path.
- `ModelCallLimitMiddleware` and `HumanInTheLoopMiddleware` **require a checkpointer** — without one
  they raise at construction.
- `ToolErrorMiddleware` needs `langchain>=1.3.14`; the newer retry semantics need `>=1.3.16`;
  `ModelRefusalMiddleware` needs `>=1.4.9`. We pin `langchain==1.4.9`.
- `PIIMiddleware` only redacts the **wire output** when `apply_to_output=True` and
  `langchain>=1.3.2`.
- Legacy chains moved to `langchain-classic` in v1 — use `langchain-core` runnables instead.
- The docs' model names (`gpt-5.5`, `claude-sonnet-5`) are examples, not versions we use. Our
  registry points at MiniMax and DeepSeek with our own base URLs.
