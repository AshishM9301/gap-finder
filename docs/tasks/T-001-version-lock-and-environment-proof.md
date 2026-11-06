# T-001 · Version lock + environment proof

- status: ready
- quest: Q0
- depends: none
- owner: -
- updated: -
- files: apps/api/requirements.txt, apps/ai/requirements.txt, apps/web/package.json, docs/research/00-versions.md, scripts/check-env.ps1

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

- [ ] `python -m pip install --dry-run -r apps/api/requirements.txt` → resolves with no conflicts and
      no unpinned requirement
- [ ] `python -c "import fastapi, sqlalchemy, alembic, asyncpg, pydantic, langchain, langchain_core, langchain_openai, langgraph, arq, httpx; print('ok')"` → `ok`
- [ ] `python -c "import fitz; print(fitz.__doc__)"` → imports (PyMuPDF) — record the version you pinned
- [ ] `npm view next dist-tags && npm view react dist-tags && npm view tailwindcss dist-tags` → the `latest` tag is not a prerelease for each
- [ ] `cd apps/web && pnpm install` → installs with **no** `^`/`~` in the written `package.json`
- [ ] `scripts/check-env.ps1` prints the resolved versions of every pinned dependency and exits 0
- [ ] `docs/research/00-versions.md` records the two live-checked versions (pymupdf, typescript) and
      anything that deviated from the researched list, with the reason

## Files you may touch

- `apps/api/requirements.txt` (new)
- `apps/ai/requirements.txt` (new)
- `apps/web/package.json` (new)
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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
