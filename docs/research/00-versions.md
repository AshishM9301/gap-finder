# 00 — Pinned versions

**Question.** Which exact versions do we pin for the whole stack, and what is the rule for pinning
one?

**Answer.** Everything is pinned exactly — no `^`, `~` or `>=` ranges in `requirements.txt`,
`pyproject.toml` or `package.json`.

### Python (the `api` and `ai` services)

| Package | Version | Why this one |
|---|---|---|
| `fastapi` | `0.162.0` | the framework |
| `uvicorn` | `0.54.0` | the ASGI server |
| `pydantic` | `2.14.3` | schemas + OpenAPI |
| `pydantic-settings` | `2.16.2` | env config |
| `sqlalchemy` | `2.1.8` | the ORM (2.x async style) |
| `alembic` | `1.20.1` | migrations |
| `asyncpg` | `0.32.0` | the async postgres driver |
| `langchain` | `1.4.9` | agents + middleware. **≥ 1.4.9** is required for `ModelRefusalMiddleware`; ≥ 1.3.16 for the newer retry behaviour |
| `langchain-core` | `1.7.6` | LCEL runnables, the base interfaces |
| `langchain-openai` | `1.7.4` | the OpenAI-compatible client — covers **both** MiniMax and DeepSeek |
| `langgraph` | `1.2.20` | the graph runtime the agents run on |
| `langgraph-checkpoint-postgres` | `3.2.0` | resumable agent state |
| `arq` | `0.28.0` | the Redis queue worker |
| `redis` | `8.1.0` | queue + pub/sub client |
| `pymupdf` | see the note | PDF parsing |
| `python-docx` | `1.2.0` | DOCX parsing |
| `python-multipart` | `0.0.33` | FastAPI multipart uploads |
| `httpx` | `0.28.1` | the test client + calling providers |
| `orjson` | `3.13.0` | fast JSON responses |
| `pytest` | `9.2.0` | tests |
| `pytest-asyncio` | `1.4.1.post1` | async tests |
| `ruff` | `0.17.4` | lint + format |

> **PyMuPDF:** the PyPI `pymupdf` alias currently reports `2.1`, but the real release line is `1.2x`
> (the project changed its versioning). Verify with `pip index versions pymupdf` and pin the
> concrete release you install. Do not trust the alias version.

**Optional:** `deepagents` — only if we switch the critic to the beta `RubricMiddleware`, which needs
`deepagents>=0.6.5`. Check `pip index versions deepagents` before pinning.

### Node (the `web` app)

| Package | Version | Note |
|---|---|---|
| `next` | `16.4.5` | App Router |
| `react` / `react-dom` | `19.3.1` | |
| `typescript` | `7.0.2` | **verify**: Next 16's types may still expect the 5.x line. If `npm run typecheck` complains, pin the latest `5.x` instead and note it here |
| `tailwindcss` | `4.3.4` | v4 syntax (`text-(--ink)`, `bg-(--pill)`) |
| `@tanstack/react-query` | `5.106.1` | server state |
| `eslint` | `10.14.0` | the rule that bans a second `fetch(` call site |
| `openapi-typescript` | `7.13.0` | generates the typed client from the live spec |

### Infrastructure

| Service | Image | Note |
|---|---|---|
| postgres | `pgvector/pgvector:pg17` | Postgres 17 + pgvector 0.8.7 |
| redis | `redis:7-alpine` | 7.x is BSD-3. **Redis 8+ is AGPLv3** — stay on 7 unless that changes |
| python base | `python:3.13-slim` | the image both services use |

### The pinning rule

Before pinning any npm package:

```bash
npm view <pkg> dist-tags          # confirm "latest" is not a prerelease (-rc, -beta, -dev, -alpha)
```

Before pinning any Python package:

```bash
pip index versions <pkg>
```

A prerelease `latest` is a trap: it breaks a month later with no obvious cause.

**Verified how** (2026-11-06):

```bash
# pypi
curl -s https://pypi.org/pypi/<pkg>/json | python -c "import json,sys;print(json.load(sys.stdin)['info']['version'])"
# npm
curl -s https://registry.npmjs.org/<pkg>/latest | python -c "import json,sys;print(json.load(sys.stdin)['version'])"
```

**Gotchas**

- `typescript` `7.x` is the native port; the 5.x line is still widely used. Check what Next expects.
- `pymupdf`'s PyPI alias version is not the release version (see above).
- `langchain` has a fast release cadence and the middleware requirements move (`>=1.3.14`, `>=1.3.16`,
  `>=1.4.9` in the docs we read). Pin it, and re-read the middleware requirements when upgrading.
- `redis` 8 is AGPLv3. 7.x is BSD-3. Keep 7.
