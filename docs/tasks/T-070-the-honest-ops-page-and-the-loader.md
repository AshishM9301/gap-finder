# T-070 · The honest ops page and the loader

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/api/v1/admin.py, apps/ai/app/observability/usage.py, apps/ai/app/db/models.py, apps/ai/alembic/versions/, apps/api/app/api/v1/ops.py, apps/web/src/components/ops/ops-page.tsx, apps/web/src/lib/ops/view.ts, apps/web/src/lib/report/progress.ts, apps/web/src/components/report/progress.tsx, apps/web/src/components/report/skeleton.tsx, apps/web/src/components/report/report-page.tsx, apps/web/src/lib/report/structure.test.ts, apps/api/tests/test_ops.py

## Goal

Two things Q6 changes that the product's own surfaces must not lie about.

**`/ops` gets thinner.** The extraction rows leave the `llm_calls` ledger, so the page that exists to
show "what the day cost" would show less. The replacement is **better**: the scan's own diagnostics —
the catalogue hit rate, the ambiguity rate, the unmatched rate, the requirements flagged — say exactly
where the product's quality is limited, which "the model spent 30 000 tokens" never did.

**The loader becomes over-engineered.** T-049 built a pulse, a 20-second stall message, a six-stage
count and a skeleton for a job that took minutes. At ~26 seconds the user sees a flicker — so the
loader must be **re-timed**, not removed: the skeleton (no layout jump) and the failure card still
matter.

"Good" means: the ops page shows the scan's diagnostics, and the loader's timings and stage count
match the pipeline that is actually running.

## Context you need

- `apps/ai/app/api/v1/admin.py` — the `/admin/usage` and `/admin/jobs/{id}` views.
- `apps/ai/app/observability/usage.py` — the ledger writer.
- `apps/api/app/api/v1/ops.py` — the relay to the AI service's admin endpoints.
- `apps/web/src/components/ops/ops-page.tsx`, `src/lib/ops/view.ts` — the page and its view model.
- `apps/web/src/lib/report/progress.ts` — `ANALYSIS_STAGES`, `STALLED_AFTER_MS`, `ROW_CLASS`.
- `apps/web/src/lib/report/structure.test.ts` — the source-level guards on the report page.

## Done when

- [ ] `docker compose exec ai pytest -q` and `docker compose exec api pytest -q` → all pass
- [ ] `/admin/usage` (and the API's `/api/v1/ops/usage` relay) returns the **scan diagnostics**:
      the catalogue hit rate, the ambiguity rate, the unmatched-token rate and the requirement count,
      per window — and they are **counts and ratios only**, never document text
- [ ] The ops page renders those diagnostics **and keeps** the existing spend/latency tables
- [ ] The spend table still says *"unknown (no price table)"* while the price table is `0` — the
      existing test for that still passes
- [ ] The loader's stage count matches the pipeline that now runs (the current six stages become the
      stages the pipeline actually emits) and the stall threshold is **shorter** than the whole job —
      a test asserts the stall threshold is below the measured total, so the page never says "still
      working" about a job that already finished
- [ ] The skeleton still mirrors the report's shape (the existing `structure.test.ts` guards still
      pass) and the failure card still names the step it died in
- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm test && pnpm build` → all exit 0
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/api/v1/admin.py`, `apps/ai/app/observability/usage.py`, `apps/ai/app/db/models.py`
- `apps/ai/alembic/versions/` (a new migration, if the diagnostics need a table)
- `apps/api/app/api/v1/ops.py`
- `apps/web/src/components/ops/ops-page.tsx`, `src/lib/ops/view.ts`
- `apps/web/src/lib/report/progress.ts`, `src/components/report/progress.tsx`, `skeleton.tsx`,
  `report-page.tsx`, `src/lib/report/structure.test.ts`
- `apps/api/tests/test_ops.py`

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**` — the score does not change
- `apps/ai/app/chains/**` — the extraction does not change here
- `apps/web/src/lib/api/client.ts` — unless a new ops field needs a typed accessor, and then **only**
  that file (the fetch ban is enforced by ESLint)
- `apps/web/src/components/report/report-tabs.tsx`, `score-header.tsx`, `coverage-note.tsx` — the
  report's shape is unchanged

## Notes / gotchas

- **A migration is a committed artefact.** If the diagnostics need a table, it is a new revision in
  `apps/ai/alembic/versions/` on the `alembic_version_ai` tree (`AD-012`) — and the file must never be
  edited after it is applied.
- **The diagnostics must be PII-free.** Rates and counts only. The audit row's rule is the precedent:
  a hash, counts, tokens, cost, duration — never a filename, never a text.
- **The web app's tests are `node:test`** and run with `pnpm test` (no jsdom, no vitest).
  `structure.test.ts` reads the component **source as text** — renaming a component or a prop breaks
  it even when the UI is identical.
- **The pulse lives in `src/lib/report/progress.ts`,** not in the component. `progress.tsx` must not
  contain `animate-pulse` itself, and the existing test asserts it.
- The ops page is **unlinked and `noindex`** — it is not authenticated in v1. Do not put anything
  user-derived on it.
- If the pipeline's stage names change, the **API's** job status and the web's stage list must agree;
  a mismatch shows a wrong label, not an error.

## Research notes

- `docs/GLOSSARY.md` — the vocabulary the ops page and the report use. Keep the terms.
- `docs/DATA_MODEL.md` — the tables and their owners; the diagnostics belong to the AI service.

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:

## Blocker

## Manager diagnosis

## Manager review
