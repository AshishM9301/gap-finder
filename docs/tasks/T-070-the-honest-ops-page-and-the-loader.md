# T-070 · The honest ops page and the loader

- status: review
- quest: Q6
- depends: T-064
- owner: s-20261125-1610
- updated: 2026-11-25 17:00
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

- 2026-11-25 s-1610: claimed; read the admin/usage views, the ops relay + page + view model, the
  loader constants and its tests, and the pipeline that emits the six stage names.
- 2026-11-25 s-1610: built the scan's diagnostics as an ai-owned counter table + a pure counter
  builder + the writer (nothing wired into the pipeline — that is the switchover task), added the
  `scan` block to `/admin/usage`, typed it through the API relay and the web client, rendered it on
  `/ops`, and re-timed the loader against the measured job.

## Report

### 2026-11-25 · worker s-20261125-1610

- changed:
  - `apps/ai/app/db/models.py` — `ScanDiagnostics`: one row per analysis, six counts and a job id;
    CHECK constraints make the ordering (`hits <= requirements`, `ambiguous <= matched`,
    `unmatched <= tokens`) a schema rule, and no column can hold text.
  - `apps/ai/alembic/versions/0007_scan_diagnostics.py` — new ai-tree revision `0007` on `0006`;
    created/deleted in a verified downgrade/upgrade cycle.
  - `apps/ai/app/observability/usage.py` — `ScanCounts` + `scan_counts(table)` (pure, integers only)
    and `record_scan_diagnostics(db, job_id=…, table=…)`. Definitions: `requirements` is the table's
    own count (`matched + missing + requirement-side unmapped`); a `wording` row is **not** a
    catalogue hit (T-065's workaround is a miss, not a hit); `ambiguous` is a matched row whose
    profile span the triage judged (T-066); `tokens` are the profile-side terms (a skill listed
    twice is one term) and `unmatched_tokens` the ones outside the catalogue. The `MatchTable` is
    imported under `TYPE_CHECKING` only — a runtime import is a circular import at worker boot.
  - `apps/ai/app/api/v1/admin.py` — `/admin/usage` gains a `scan` block: the counts plus the three
    rates (`_ratio` → `null` on a zero denominator, 4 decimals), aggregated over the same window;
    not per model, since the scan is not a model.
  - `apps/ai/tests/test_scan_diagnostics.py` (**new, beyond the brief's list** — the endpoint needs
    proof): the counts, the wording exclusion, the judgement count, the PII-free column types, the
    writer, the window boundary, the exact rates, zero denominators → `null`, and the response
    carrying none of the fixture's terms or artefact names.
  - `apps/api/app/api/v1/ops.py` — docstring only: the relay stays a pass-through, now saying what
    it relays.
  - `apps/api/tests/test_ops.py` — the `USAGE` fixture carries `scan`; a test asserts the relay
    returns it byte-for-byte with exactly the ten keys.
  - `apps/web/src/lib/api/client.ts` — `OpsScan` + an **optional** `OpsUsage.scan`, so an ai service
    from before T-070 reads as "no diagnostics" instead of a type break.
  - `apps/web/src/lib/ops/view.ts` — `scanView` + `rateLabel`: percentages with their counts as the
    hint, `null` → `—` (never 0 %), and `available: false` when the window holds no row.
  - `apps/web/src/components/ops/ops-page.tsx` — a "Scan diagnostics" section (five cards) that
    keeps the spend/latency tables and the "unknown (no price table)" wording untouched; the empty
    window says so in one line.
  - `apps/web/src/lib/ops/view.test.ts` (**beyond the brief's list**) — the rates, the hints, the
    dash, and the PII-free rendering guard.
  - `apps/web/src/lib/report/progress.ts` — the six stage names are documented as the pipeline's own
    `emit` calls; `MEASURED_JOB_MS = 26_000` (the brief's measurement) and `STALLED_AFTER_MS`
    `20_000 → 8_000`; the step count now starts at **stage 1** for a queued job (it used to start at
    "step 6 of 6") and reads the last finished stage between stages.
  - `apps/web/src/lib/report/progress.test.ts` (**beyond the brief's list** — the stall assertion
    belongs with the constants): the stage order, `STALLED_AFTER_MS < MEASURED_JOB_MS`, and the two
    step-count cases.
- verified:
  - `docker compose exec ai pytest -q` → `483 passed, 9 skipped in 112.11s (0:01:52)` (keys emptied,
    so the live provider tests skip loudly; the six balance-402 tests are the known backlog item).
  - `docker compose exec api pytest -q` → `87 passed in 68.63s (0:01:08)`.
  - `docker compose exec ai ruff check .` → `All checks passed!`;
    `ruff format --check .` → `133 files already formatted`.
  - `alembic upgrade head` → `Running upgrade 0006 -> 0007`; `alembic current` → `0007 (head)`;
    `downgrade 0006` → `to_regclass('public.scan_diagnostics')` = `absent`;
    `upgrade head` → version `0007`, `to_regclass` = `scan_diagnostics`.
  - live `/admin/usage` and `/api/v1/ops/usage` → identical blocks:
    `{"scans":1,"requirements":5,"catalogue_hits":3,"matched":3,"ambiguous":1,"tokens":5,"unmatched_tokens":1,"catalogue_hit_rate":0.6,"ambiguity_rate":0.3333,"unmatched_token_rate":0.2}`
    — counts and ratios only, and the relay reshapes nothing.
  - `cd apps/web && pnpm lint && pnpm typecheck && pnpm test && pnpm build` →
    `lint=0 typecheck=0 test=0 build=0`; `tests 110 / pass 110 / fail 0` (the existing
    `structure.test.ts` guards — skeleton shape, pulse, failure card — are inside that count and
    unchanged).
  - `scripts/check-drift.ps1` → `api … MATCH`, `ai … MATCH`, `worker … MATCH`,
    `no drift: every service runs the repository's code.` (exit 0).
- issues:
  - **The writer has no production caller yet, by design.** `services/pipeline.py` is outside this
    task's file list, so `/ops` will honestly say "No scan diagnostics in this window." until the
    switchover task calls `record_scan_diagnostics` with the table it just built. The endpoint, the
    relay, the typing, the rendering and the writer are all proven; the one missing line is the
    switchover's, and the task's brief forbids touching it here.
  - One verification note, not a product defect: my first downgrade/upgrade ran **concurrently** with
    `pytest`, whose `migrated_schema` fixture also runs `alembic upgrade head` against the same
    database — the two collided on the table's composite type. Re-run serially (no tests in flight)
    the cycle is clean, as recorded above.
  - Files touched outside the brief's `files:` list, all named here: `apps/ai/tests/test_scan_diagnostics.py`,
    `apps/web/src/lib/ops/view.test.ts`, `apps/web/src/lib/report/progress.test.ts`, and
    `apps/web/src/lib/api/client.ts` (the typed accessor the brief explicitly permits). No file in
    `## Do not touch` was changed: `apps/ai/app/matching/**`, `scoring/**`, `chains/**` and the three
    report components are untouched.
- next: **T-071** (the fast path), and the switchover that calls `record_scan_diagnostics` — after
  that call the `/ops` section stops being empty. **T-080**'s finding (the page still states a
  seniority delta the analysis cannot back, and the web does not render the warnings) is untouched
  and still open.

## Blocker

## Manager diagnosis

## Manager review
