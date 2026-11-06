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
| `greenlet` | `3.5.6` | **required by SQLAlchemy's async support.** `sqlalchemy==2.1.8` declares `greenlet>=1` only under the `asyncio` **extra**, so a plain `pip install sqlalchemy` does not install it and `from sqlalchemy.ext.asyncio import ...` raises `ImportError: The SQLAlchemy asyncio module requires that the Python 'greenlet' library is installed`. Pin it explicitly — both services use async SQLAlchemy |
| `alembic` | `1.20.1` | migrations |
| `asyncpg` | `0.32.0` | the async postgres driver |
| `langchain` | `1.4.9` | agents + middleware. **≥ 1.4.9** is required for `ModelRefusalMiddleware`; ≥ 1.3.16 for the newer retry behaviour |
| `langchain-core` | `1.7.6` | LCEL runnables, the base interfaces |
| `langchain-openai` | `1.7.4` | the OpenAI-compatible client — covers **both** MiniMax and DeepSeek |
| `langgraph` | `1.2.20` | the graph runtime the agents run on |
| `langgraph-checkpoint-postgres` | `3.2.0` | resumable agent state |
| `arq` | `0.28.0` | the Redis queue worker |
| `redis` | `5.3.1` | queue + pub/sub **client**. `arq 0.28.0` requires `redis<6`, so the 8.x client cannot coexist with it. The *server* is still `redis:7-alpine` — client and server versions are independent |
| `pymupdf` | `1.28.2` | PDF parsing. The last 1.x release; wheel-only, no runtime deps. The 2.x line is a bundle that pulls `pymupdf-layout` + `onnxruntime` + `pymupdf4llm` — weight we do not need |
| `python-docx` | `1.2.0` | DOCX parsing |
| `python-multipart` | `0.0.33` | FastAPI multipart uploads |
| `httpx` | `0.28.1` | the test client + calling providers |
| `orjson` | `3.13.0` | fast JSON responses |
| `pytest` | `9.2.0` | tests |
| `pytest-asyncio` | `1.4.1.post1` | async tests |
| `ruff` | `0.17.4` | lint + format |

> **PyMuPDF:** `pip index versions pymupdf` (2026-11-06) lists `2.1, 2.0, 1.28.2, 1.28.0, 1.27.x…`.
> The 2.x line is real (2.0 → 2026-10-19, 2.1 → 2026-11-02) but it is a **bundle**:
> `requires_dist` = `pymupdf-layout`, `pymupdf_layout`, `pymupdf4llm`, `onnxruntime`, `numpy`,
> `networkx`, `pyyaml`, `psutil`, `tabulate`. `1.28.2` (2026-08-06) is the last wheel-only 1.x and has
> **no** runtime deps — pin it. Both ship a `cp310-abi3-win_amd64` wheel that runs on 3.14.
> `import fitz` still works on 1.28.2 but prints a deprecation warning; new code should
> `import pymupdf`.

**Optional:** `deepagents` — only if we switch the critic to the beta `RubricMiddleware`, which needs
`deepagents>=0.6.5`. Check `pip index versions deepagents` before pinning.

### Node (the `web` app)

| Package | Version | Note |
|---|---|---|
| `next` | `16.4.5` | App Router |
| `react` / `react-dom` | `19.3.1` | |
| `typescript` | `5.9.3` | **deviation from the researched `7.0.2`**: TS 7 is the native port, but Next 16.4.5's lint toolchain (`@typescript-eslint/*` 8.72.1, peer `>=4.8.4 <6.1.0`) and `openapi-typescript 7.13.0` (peer `^5.x`) do not support it. `tsc --version` on 5.9.3 resolves and Next starts |
| `tailwindcss` | `4.3.4` | v4 syntax (`text-(--ink)`, `bg-(--pill)`) |
| `@tanstack/react-query` | `5.106.1` | server state |
| `eslint` | `9.39.5` | **deviation from the researched `10.14.0`**: `eslint-config-next 16.4.5` pulls `eslint-plugin-import` / `-jsx-a11y` / `-react` whose peer ranges stop at `^9`, so 10 leaves unmet peers. (`typescript-eslint 8.72.1` itself *does* accept `^10` — `^8.57.0 || ^9.0.0 || ^10.0.0` — but the plugins are the blocker.) 9.39.5 is the newest 9.x. Note: npm marks the 9.x line end-of-life — revisit when `eslint-config-next` supports 10. The rule that bans a second `fetch(` call site lives in the web ESLint config (T-005) |
| `openapi-typescript` | `7.13.0` | generates the typed client from the live spec |
| `@types/node` | `24.19.2` | typed Node globals; tracks the Node 24 runtime (latest `26.x` targets Node 26) |
| `@types/react` / `@types/react-dom` | `19.3.0` | React 19 types |
| `@tailwindcss/postcss` | `4.3.4` | the Tailwind v4 PostCSS plugin |
| `eslint-config-next` | `16.4.5` | must match the `next` version |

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

- `typescript` `7.x` is the native port; Next 16's lint chain rejects it (see the node table). Stay on `5.9.3`.
- `pymupdf` 2.x is a bundle, not a drop-in upgrade of 1.x (see above).
- `langchain` has a fast release cadence and the middleware requirements move (`>=1.3.14`, `>=1.3.16`,
  `>=1.4.9` in the docs we read). Pin it, and re-read the middleware requirements when upgrading.
- `redis` 8 is AGPLv3. 7.x is BSD-3. Keep 7. The **client** is `redis==5.3.1` because `arq 0.28.0`
  pins `redis<6`; do not "upgrade" the client to 8 without replacing or upgrading `arq`.
- **Extras are invisible to `pip install --dry-run`.** A dependency declared only under an
  `extra == "..."` marker is never installed by a plain pin, and the dry-run resolves **happily**
  without it — the failure appears only at import time, in a container, after the image is built.
  `greenlet` (SQLAlchemy's `asyncio` extra) is the one we hit: T-003's api container crash-looped
  until it was pinned by hand (2026-11-06). When an import fails with *"requires that the Python
  'X' library is installed"*, look the extra up on PyPI and pin `X` explicitly.
- **Python 3.13 in Docker is safe.** Every pin's `requires_python` has an open lower bound (≤ 3.11)
  and no upper bound below 3.14. The three compiled packages all ship cp313 / cp310-abi3
  manylinux x86_64 wheels — `asyncpg-0.32.0-cp313-cp313-manylinux…`, `orjson-3.13.0-cp313-cp313-manylinux…`,
  `pymupdf-1.28.2-cp310-abi3-manylinux_2_28_x86_64` — so `python:3.13-slim` needs no compiler.

### Live checks (2026-11-06, worker `s-20261106-1430`)

Environment: Python 3.14.7 · Node v24.18.0 · pnpm 11.3.0. All Python pins were installed into a repo
`.venv` (gitignored) from both `requirements.txt` files, and `pip check` reported
`No broken requirements found.`

```text
$ python -m pip index versions pymupdf
pymupdf (2.1)
Available versions: 2.1, 2.0, 1.28.2, 1.28.0, 1.27.2.3, 1.27.2.2, 1.27.2, 1.27.1, 1.26.7, ...
```

```text
$ npm view next dist-tags          -> latest: '16.4.5'        (not a prerelease)
$ npm view react dist-tags         -> latest: '19.3.1'        (not a prerelease)
$ npm view tailwindcss dist-tags   -> latest: '4.3.4'         (not a prerelease)
$ npm view typescript dist-tags    -> latest: '7.0.2'         (native port; rejected by Next's lint chain)
$ npm view eslint dist-tags        -> latest: '10.14.0', maintenance: '9.39.5'
$ npm view @tanstack/react-query dist-tags -> latest: '5.106.1'
$ npm view openapi-typescript dist-tags    -> latest: '7.13.0'
$ npm view @types/node dist-tags   -> latest: '26.6.6' (Node 24 line pinned: 24.19.2)
$ npm view @types/react dist-tags  -> latest: '19.3.0'
$ npm view @types/react-dom dist-tags -> latest: '19.3.0'
$ npm view @tailwindcss/postcss dist-tags -> latest: '4.3.4'
$ npm view eslint-config-next dist-tags   -> latest: '16.4.5'
```

`pnpm peers check` in `apps/web` → `No peer dependency issues found.` with the pinned set.
`scripts/check-env.ps1` → every Python and npm pin matches the installed version, exit 0.

### Correction (2026-11-06, worker `s-20261106-1710`, T-003)

One pin was missing from the list above and has been added: **`greenlet==3.5.6`**. `sqlalchemy==
2.1.8` declares `greenlet>=1` only under the `asyncio` extra, so the T-001 dry-run resolved without
it and the api container could not import `sqlalchemy.ext.asyncio` until the pin was added by hand.
Verified against PyPI: `sqlalchemy 2.1.8` → `greenlet>=1; extra == "asyncio"`; `greenlet 3.5.6`
ships a `cp313-cp313-manylinux_2_24_x86_64` wheel. **A dry-run cannot prove an extra is present** —
see the gotcha above.
