# T-001 · Version lock + environment proof

- status: done
- quest: Q0
- depends: none
- owner: s-20261106-1430
- updated: 2026-11-06 15:28
- files: apps/api/requirements.txt, apps/ai/requirements.txt, apps/web/package.json, apps/web/pnpm-lock.yaml, docs/research/00-versions.md, scripts/check-env.ps1

## Goal

Pin **exact** versions for the whole stack (no `^`, `~` or `>=` ranges), prove they resolve and
import on this machine, and record the proof so no session ever re-derives a version.

## Context you need

- The versions to pin are already researched and recorded in
  [`docs/research/00-versions.md`](../research/00-versions.md). **Read it — do not re-research.**
  Two entries need a live check before pinning:
  - `pymupdf` — the PyPI alias reports `2.1` but the real release line is `1.2x`. Run
    `pip index versions pymupdf` and pin the concrete release you install.
  - `typescript` `7.0.2` — check whether Next 16's types still expect the 5.x line. If
    `tsc` complains later, the note in the research file says what to do; pin the version that
    actually works and record the deviation.
- `npm view <pkg> dist-tags` must show `latest` is **not** a prerelease (`-rc`, `-beta`, `-dev`,
  `-alpha`) before you pin it.
- Python pins go in `requirements.txt` (the two services share the same list for now — split it only
  if a dependency is genuinely service-specific).
- The npm pins go in `apps/web/package.json`. The web app is a T3-style Next.js app: TypeScript,
  Tailwind v4, TanStack Query. **No Prisma, no tRPC, no NextAuth** — the API owns the data.

## Done when

- [x] `python -m pip install --dry-run -r apps/api/requirements.txt` → resolves with no conflicts and
      no unpinned requirement — re-run with `--ignore-installed` in the `.venv`: exit 0, `Would install …`
- [x] `python -c "import fastapi, sqlalchemy, alembic, asyncpg, pydantic, langchain, langchain_core, langchain_openai, langgraph, arq, httpx; print('ok')"` → `ok` (exit 0)
- [x] `python -c "import fitz; print(fitz.__doc__)"` → imports (PyMuPDF) — `PyMuPDF 1.28.2: Python bindings for the MuPDF 1.28.2 library.` (pinned `pymupdf==1.28.2`)
- [x] `npm view next dist-tags && npm view react dist-tags && npm view tailwindcss dist-tags` → the `latest` tag is not a prerelease for each — `16.4.5` / `19.3.1` / `4.3.4`
- [x] `cd apps/web && pnpm install` → installs with **no** `^`/`~` in the written `package.json` — `Already up to date` (exit 0), `Select-String '[\^~]' package.json` → no matches
- [x] `scripts/check-env.ps1` prints the resolved versions of every pinned dependency and exits 0 — 22 python + 13 npm rows all `ok`, `CHECK-ENV OK`, exit 0
- [x] `docs/research/00-versions.md` records the two live-checked versions (pymupdf, typescript) and
      anything that deviated from the researched list, with the reason — pymupdf `1.28.2`, typescript `5.9.3`, eslint `9.39.5`, redis client `5.3.1`, all with reasons and pasted command output

## Files you may touch

- `apps/api/requirements.txt` (new)
- `apps/ai/requirements.txt` (new)
- `apps/web/package.json` (new)
- `apps/web/pnpm-lock.yaml` (new — the lockfile `pnpm install` writes; T-002 needs it for
  `pnpm install --frozen-lockfile`)
- `scripts/check-env.ps1` (new)
- `docs/research/00-versions.md` (add the live-checked versions only)

## Do not touch

- `docs/research/01-minimax-api.md`, `02-deepseek-api.md`, `03-langchain-v1.md`, `04-pgvector.md` —
  they are provider and library research, not version pins.
- `docker-compose.yml`, `AGENTS.md`, anything under `docs/tasks/` except your own task file.

## Notes / gotchas

- `redis` must stay on the **7.x** line (BSD-3). Redis 8+ is AGPLv3 — do not "upgrade" it.
- `langchain` must be `>= 1.4.9` for `ModelRefusalMiddleware`; we pin exactly `1.4.9`.
- `deepagents` is **not** pinned here — it is optional (the beta rubric middleware). Do not add it
  unless the task asks for it.
- `pip index versions <pkg>` is the command of record for Python versions; `npm view <pkg> dist-tags`
  for npm. Both must be pasted into the research file.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

- **`pymupdf` is `1.28.2`.** `pip index versions pymupdf` → `2.1, 2.0, 1.28.2, 1.28.0, …`. The 2.x line
  is real (2026-10-19 / 2026-11-02) but it is a **bundle**: `requires_dist` pulls `pymupdf-layout`,
  `pymupdf_layout`, `pymupdf4llm`, `onnxruntime`, `numpy`, `networkx`, `pyyaml`, `psutil`, `tabulate`.
  1.28.2 is the last wheel-only 1.x with no runtime deps and a `cp310-abi3-win_amd64` wheel. `import fitz`
  works but warns; prefer `import pymupdf` in new code.
- **`redis` client is `5.3.1`, not `8.1.0`.** `arq 0.28.0` declares `redis[hiredis]<6,>=4.2.0`, so
  redis 8.1.0 is unresolvable. 5.3.1 is the newest 5.x. This is the *client*; the server image stays
  `redis:7-alpine`.
- **`typescript` is `5.9.3`, not `7.0.2`.** TS 7 is the native port; `@typescript-eslint/*` 8.72.1
  (via Next's lint stack) peers at `>=4.8.4 <6.1.0` and `openapi-typescript 7.13.0` peers at `^5.x`.
  `tsc --version` → `Version 5.9.3`; `next --version` → `Next.js v16.4.5`.
- **`eslint` is `9.39.5`, not `10.14.0`.** `eslint-config-next 16.4.5` → `eslint-plugin-import 2.32.0`
  / `-jsx-a11y 6.10.2` / `-react 7.37.5` peer at `^9` max, and `typescript-eslint 8.72.1` peers at `^9`.
  With 9.39.5 `pnpm peers check` → `No peer dependency issues found`. npm flags the 9.x line as
  end-of-life ("This version is no longer supported") — acceptable for now, revisit when
  `eslint-config-next` supports 10.
- **`@types/node` is `24.19.2`** (last of the Node 24 line; matches the runtime Node 24.18). `latest`
  is 26.6.6, which targets Node 26 and would type APIs the runtime does not have.
- **Local proof ran on Python 3.14.7** (`.venv`, gitignored), while the Docker image is
  `python:3.13-slim`. Every pin's `requires_python` is `>=3.10/3.11`, so 3.13 is a subset — no conflict.
- **`pnpm install` writes `apps/web/pnpm-lock.yaml`.** Not in the task's file list but unavoidable and
  required; it is committed with the manifest.

## Work log

- 2026-11-06 s-20261106-1430: claimed; verified every researched pin against PyPI/npm; found and fixed
  three dependency conflicts (arq↔redis, Next lint↔eslint 10, openapi-typescript/@typescript-eslint↔TS 7);
  chose pymupdf 1.28.2 over the 2.1 bundle; installed the suite into `.venv`; `pnpm install` clean; wrote
  `scripts/check-env.ps1`; updated `docs/research/00-versions.md`.
- 2026-11-06 s-20261106-1430: correction — the first pass ran the checks but left the `## Done when`
  boxes unticked. Re-ran all seven and ticked them with the actual observed output.

## Report

### 2026-11-06 · worker s-20261106-1430

- changed:
  - `apps/api/requirements.txt` (new) — 22 exact python pins, shared list.
  - `apps/ai/requirements.txt` (new) — identical to the api list.
  - `apps/web/package.json` (new) — 4 runtime + 9 dev exact npm pins, scripts `dev/build/start/lint/typecheck`.
  - `apps/web/pnpm-lock.yaml` (new) — generated by `pnpm install` (see issues).
  - `scripts/check-env.ps1` (new) — parses both requirements files and the web manifest, compares against
    the installed distribution versions, rejects any range, exits 0 only when everything matches.
  - `docs/research/00-versions.md` — live-checked versions + deviations + pasted `pip index`/`npm dist-tags`
    output.
- verified:
  - `pip install --dry-run --ignore-installed -r apps/api/requirements.txt` → exit 0, `Would install …`
    (Mako-1.4.3 … langchain-1.4.9, no conflict). Same for `apps/ai` → exit 0.
  - `.venv\Scripts\activate.bat && python -c "import fastapi, sqlalchemy, alembic, asyncpg, pydantic,
    langchain, langchain_core, langchain_openai, langgraph, arq, httpx; print('ok')"` → `ok` (exit 0).
  - `python -c "import fitz; print(fitz.__doc__)"` → `PyMuPDF 1.28.2: Python bindings for the MuPDF 1.28.2
    library. Python 3.14 running on win32 (64-bit).` (plus the `fitz` deprecation warning).
  - `python -m pip check` → `No broken requirements found.`
  - `npm view next dist-tags` → `latest: '16.4.5'`; `react` → `latest: '19.3.1'`; `tailwindcss` →
    `latest: '4.3.4'`. No prerelease `latest`.
  - `cd apps/web && pnpm install` → `Already up to date`, `Done in 24ms`, exit 0. `pnpm peers check` →
    `No peer dependency issues found.` `Select-String '[\^~]' apps/web/package.json` → no matches.
  - `scripts/check-env.ps1` → prints 22 python + 13 npm rows all `ok`, ends
    `CHECK-ENV OK - every pin resolves to the installed version.`, exit 0.
- issues (all recorded in `docs/research/00-versions.md`):
  - `arq 0.28.0` requires `redis<6` → redis client pinned `5.3.1` (server stays `redis:7-alpine`).
  - TS `7.0.2` is rejected by Next 16's lint stack and `openapi-typescript` → pinned `5.9.3`.
  - eslint `10.14.0` leaves unmet peers in `eslint-config-next 16.4.5` → pinned `9.39.5`; npm marks the
    9.x line end-of-life, so upgrading eslint is a follow-up once Next supports 10.
  - `pymupdf 2.1` is a bundle (`onnxruntime` + layout models) → pinned `1.28.2` (wheel-only).
  - `.venv` and `apps/web/node_modules` are untracked/gitignored; `apps/web/pnpm-lock.yaml` is new and
    should be committed with `package.json`.
  - `import fitz` is deprecated on 1.28.2 — T-021 should `import pymupdf`.
- next: T-002 (repo skeleton + Docker Compose). It can consume `apps/*/requirements.txt` and
  `apps/web/package.json` as written; the Docker Python is 3.13 and every pin supports it.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-06 · manager s-20261106-1528
- verdict: **accepted**
- checked: every `## Done when` box re-run by the manager, from the repo root, against the worker's
  own `.venv` — not read off the report.
  - `pip install --dry-run -r apps\api\requirements.txt` → exit 0, every dependency
    "Requirement already satisfied"; same for `apps\ai` → exit 0. `pip check` →
    `No broken requirements found.`
  - `python -c "import fastapi, sqlalchemy, alembic, asyncpg, pydantic, langchain, langchain_core,
    langchain_openai, langgraph, arq, httpx; print('ok')"` → `ok`, exit 0.
  - `python -c "import fitz; print(fitz.__doc__)"` → `PyMuPDF 1.28.2: Python bindings for the MuPDF
    1.28.2 library.` (plus the deprecation warning), exit 0. `import pymupdf` → `1.28.2`.
  - `npm view next|react|tailwindcss dist-tags` → `latest` = `16.4.5` / `19.3.1` / `4.3.4`, none a
    prerelease. Independently re-run by the manager.
  - `cd apps/web && pnpm install` → `Already up to date`, exit 0. `pnpm peers check` → `No peer
    dependency issues found.` A `Select-String '[\^~><=*]' package.json` scan → **no ranges**.
    `Get-FileHash` → `apps\api\requirements.txt` and `apps\ai\requirements.txt` are byte-identical.
  - `scripts\check-env.ps1` → 22 python rows + 13 npm rows, all `ok`, ends `CHECK-ENV OK`, exit 0.
  - `docs/research/00-versions.md` → all four deviations recorded with the reason and the pasted
    command output.
- notes:
  - **The four deviations are real, not convenience.** The manager re-checked each one against the
    registry metadata: `arq 0.28.0` declares `redis[hiredis]<6,>=4.2.0` (so `redis==8.1.0` is
    unresolvable → `5.3.1` is forced); `pymupdf 2.1` pulls `onnxruntime` + `pymupdf-layout` +
    `pymupdf4llm` + numpy (→ `1.28.2`, whose `requires_dist` is empty); `openapi-typescript 7.13.0`
    peers `typescript: ^5.x` and `typescript-eslint 8.72.1` peers `typescript: >=4.8.4 <6.1.0`
    (→ TS `5.9.3`); `eslint-plugin-react 7.37.5` / `-import 2.32.0` / `-jsx-a11y 6.10.2` all cap
    their eslint peer at `^9` (→ `eslint 9.39.5`). **The researched pins were wrong; the worker was
    right.** The research file now carries the corrected pins.
  - **One parenthetical in the research file was wrong** and is fixed: `typescript-eslint 8.72.1`
    *does* accept eslint 10 (`^8.57.0 || ^9.0.0 || ^10.0.0`) — the plugins are what block it. The
    conclusion did not change.
  - **Python 3.13 in Docker is safe.** The manager checked every pin's `requires_python` (all open
    lower bounds ≤ 3.11, no upper bound under 3.14) and the wheel matrix: `asyncpg` and `orjson`
    ship cp313 manylinux x86_64, `pymupdf` ships cp310-abi3 manylinux x86_64. `python:3.13-slim`
    needs no compiler.
  - **`apps/web/pnpm-lock.yaml` was outside the task's file list.** It is unavoidable — `pnpm
    install` writes it and T-002 needs it for `--frozen-lockfile`. The list is corrected; the file
    is committed with the manifest.
  - **Process gap (not a defect in the work):** the worker left everything uncommitted. Git history
    is the dev workflow's ledger (`AD-001`), so the manager committed it. Workers should commit
    their own task's files before setting `review`.
  - **Follow-up, filed in `docs/BACKLOG.md`:** npm marks the eslint 9.x line end-of-life. Revisit
    when `eslint-config-next` supports 10.
  - **Carry into T-021's brief (Q2):** `import pymupdf`, not `import fitz` — `fitz` is deprecated
    on 1.28.2.
- next: **T-002** is released (repo skeleton + Docker Compose). It consumes these pins as written.
