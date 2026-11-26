# T-070 · The honest ops page and the loader

- status: done
- quest: Q6
- depends: T-064
- owner: s-20261125-1720
- updated: 2026-11-26 09:30
- files: apps/ai/app/api/v1/admin.py, apps/ai/app/observability/usage.py, apps/ai/app/db/models.py, apps/ai/app/services/pipeline.py, apps/ai/app/services/session_endpoints.py, apps/ai/alembic/versions/, apps/api/app/api/v1/ops.py, apps/web/src/components/ops/ops-page.tsx, apps/web/src/lib/ops/view.ts, apps/web/src/lib/report/progress.ts, apps/web/src/components/report/progress.tsx, apps/web/src/components/report/skeleton.tsx, apps/web/src/components/report/report-page.tsx, apps/web/src/lib/report/structure.test.ts, apps/api/tests/test_ops.py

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
- `apps/ai/app/services/pipeline.py` — **one call site** (the writer), added by the manager on
  2026-11-25: without it the diagnostics are never recorded
- `apps/ai/app/services/session_endpoints.py` — **the purge's delete for the new table**, added by
  the manager on 2026-11-25: a session-derived row must go with its session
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
- 2026-11-26 s-1720: rework R1 — wired the writer into the pipeline after the match table, made the
  purge delete the new rows, added the two tests, and proved it live (a completed analysis moved
  `scans` from 0 to 1; `DELETE /session` took it back to 0 and the row with it).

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

### 2026-11-26 · worker s-20261125-1720 — rework R1

- changed:
  - `apps/ai/app/services/pipeline.py` — **the writer now has its production caller**, one line after
    the match table is built and the `match` step is emitted: `record_scan_diagnostics(context.db,
    job_id=job.id, table=match_table)`. The table is complete at that point, so the row is one
    atomic insert of six counts — never partial. A failure **before** the match (the common one: a
    chain cannot evidence a claim) leaves **no** row; a failure **after** it leaves the scan's
    complete counts, exactly as the ledger keeps the calls of an attempt, and the purge removes
    both. The pipeline test pins both sides: the success run stores `(1, 1, 1, 0, 1, 0)`, the
    chain-failure run stores nothing.
  - `apps/ai/app/services/session_endpoints.py` — `purge_session_data` deletes `ScanDiagnostics`
    beside `LLMCall`, so the counters empty with their session. The comment names the promise.
  - `apps/ai/tests/queue/test_pipeline.py` — the success test asserts exactly one row with the
    table's own counts; the chain-failure test asserts no row; the fixture deletes the row.
  - `apps/ai/tests/session_endpoints/test_session_endpoints.py` — `_seed` writes one diagnostics
    row, `_counts` counts it, the purge's `rows_deleted` is `9`, and a new test
    (`test_purge_removes_the_scans_diagnostics`) proves the first session's row is gone and the
    second session's row survives.
- verified:
  - the live proof the manager asked for, on the running stack (the provider balance is still the
    known 402, so the two extraction entry points and the narrative were faked; the parser, the
    real matcher, the scorer, the report builder, the gate, the task/report rows and the purge are
    the product's own code):
    - before: `/admin/usage` and `/api/v1/ops/usage` → `scans: 0`;
    - after a completed analysis (real session + upload + job row, `process_job` with the real
      pipeline): both endpoints →
      `{"scans":1,"requirements":1,"catalogue_hits":1,"matched":1,"ambiguous":0,"tokens":1,"unmatched_tokens":0,"catalogue_hit_rate":1.0,"ambiguity_rate":0.0,"unmatched_token_rate":0.0}`;
    - after `DELETE /api/v1/session` (`{"deleted":true,"documents_deleted":1}`): both endpoints →
      `scans: 0`; `select count(*) from scan_diagnostics where job_id = …` → **0**; the job row →
      **0**; the uploads and artefacts folders → **absent**.
  - `docker compose exec -T ai pytest -q` (keys emptied) → **`484 passed, 9 skipped in 46.82s`**.
  - `docker compose exec -T api pytest -q` → **`87 passed in 20.55s`**.
  - `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
    **`133 files already formatted`**.
  - `cd apps/web && pnpm lint && pnpm typecheck && pnpm test && pnpm build` →
    **`lint=0 typecheck=0 test=0 build=0`**, `tests 110 / pass 110 / fail 0`.
  - migration cycle, serially: `0007 (head)` → `downgrade 0006` → `upgrade head` → **`0007 (head)`**.
  - `scripts/check-drift.ps1` → `api … MATCH`, `ai … MATCH`, `worker … MATCH`,
    `no drift: every service runs the repository's code.` (exit 0).
- issues:
  - The one semantic the manager's sentence left open, stated so it can be judged: a **post-match**
    failure keeps a complete row (the scan did happen and its counts are true); a **pre-match**
    failure keeps none. The ledger behaves the same way for a failed attempt, and the purge deletes
    both. If the intent was "no row for any failed analysis", the call moves to the success path
    and the test's second assertion flips — one line, no schema change.
  - No file outside the manager's amended scope was touched this round: `pipeline.py`,
    `session_endpoints.py`, the two test files, the task file and the board. The migration, the
    endpoint, the relay, the web client and the loader are unchanged since the manager accepted
    them.
- next: **T-071** (the fast path). The `/ops` scan section is no longer empty after an analysis, and
  it empties when the user leaves.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-26 · manager s-20261126-0930 — rework R1 verified; **accepted**

**Every box was re-run by the manager**, on the worker's image:

- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`484 passed, 9 skipped in 52.80s`** ✓
- [x] `docker compose exec -T api pytest -q` → **`87 passed in 20.45s`** ✓
- [x] `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
      **`133 files already formatted`** ✓
- [x] `cd apps/web && pnpm test` → **110/110, exit 0** ✓ (the web is unchanged since the manager
      accepted it: lint 0, typecheck 0, build 0)
- [x] the **migration cycle**, serially: `0007 (head)` → `downgrade 0006` → `upgrade head` →
      `0007 (head)` ✓
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓

**The two rework items, checked with the manager's own live proof** (the product's own writer, the
product's own purge, the running stack):

```
the rows the writer stored: 1
   requirements=1 catalogue_hits=0 matched=1 ambiguous=0 tokens=1 unmatched_tokens=0
/admin/usage      -> {'scans': 2, 'requirements': 6, 'catalogue_hits': 3, ...}
/api/v1/ops/usage -> {'scans': 2, 'requirements': 6, 'catalogue_hits': 3, ...}     (identical)
the purge deleted 2 rows and 0 files
the rows left for that job: 0
/admin/usage      -> {'scans': 1, ...}
/api/v1/ops/usage -> {'scans': 1, ...}
```

1. **The writer has its production caller** ✓ — one call in `services/pipeline.py` right after the
   match table is built; the pipeline's own test pins the success row (`(1, 1, 1, 0, 1, 0)`) and the
   **pre-match** failure (**no row**) ✓.
2. **The purge takes the rows with the session** ✓ — `delete(ScanDiagnostics).where(...job_id in
   job_ids)` sits beside the ledger's, and the manager's own probe shows the row **gone** and the
   endpoints back to their previous counts ✓. The promise is kept: nothing that describes the
   document outlives it.

**One semantic the worker left open, and the manager rules on it** ✓ — a **post-match** failure
keeps a **complete** row (the scan happened and its counts are true; the ledger keeps the calls of a
failed attempt the same way) and a **pre-match** failure keeps **none** (there is no scan to
describe). That is the right line, and the brief's "no half-written row" is satisfied: the row is
one atomic insert of six counts ✓.

**The one thing the manager could not measure live** — a real end-to-end analysis — is the
provider's **402** (the exhausted balance, filed in `docs/BACKLOG.md`): the worker's proof faked the
two extraction calls and the narrative and used the product's own parser, matcher, scorer, report
builder, gate and purge ✓. The manager's own proof above uses the product's writer and purge
directly, so the wiring is covered without a provider ✓.

**Accepted.** `/ops` now says where the product's quality is limited — as counts and ratios only,
never a term — and the counters empty with the session they describe.

### 2026-11-25 · manager s-20261125-1730 — the surfaces are right; the writer has no caller, and the purge would leave the rows behind → rework (R1)

**Every Done-when box was re-run by the manager**, on the worker's image:

- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`483 passed, 9 skipped in 85.80s`** ✓
- [x] `docker compose exec -T api pytest -q` → **`87 passed in 16.68s`** ✓
- [x] `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
      **`133 files already formatted`** ✓
- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm test && pnpm build` → **lint 0, typecheck 0,
      test 0 (110/110), build 0** ✓
- [x] the **migration cycle**, serially: `0007 (head)` → `downgrade 0006` → `0006` → `upgrade head`
      → `0007 (head)` ✓
- [x] the live endpoints carry the block, and the relay reshapes nothing:
      `{"scans":0,"requirements":0,"catalogue_hits":0,"matched":0,"ambiguous":0,"tokens":0,
      "unmatched_tokens":0,"catalogue_hit_rate":null,"ambiguity_rate":null,
      "unmatched_token_rate":null}` on both `/admin/usage` and `/api/v1/ops/usage` ✓ — and a zero
      denominator reads **`null`**, never 0 % ✓
- [x] the counts are **counts only**: every column of `scan_diagnostics` is an integer (plus the job
      id and the timestamp), and the CHECK constraints make the ordering a schema rule ✓ — the
      privacy promise is in the schema, not in a convention ✓
- [x] the ops page renders the section and **keeps** the spend and latency tables; the spend still
      reads *"unknown (no price table)"* ✓ (the api's test asserts the relay's ten keys ✓)
- [x] the loader's six stages are the pipeline's **own** `emit` names (`parsed-text`,
      `extract_profile`, `extract_requirements`, `match`, `score`, `report` — the manager checked
      them against `apps/ai/app/services/pipeline.py` and the two chains) ✓; `STALLED_AFTER_MS` is
      **8 000** and `MEASURED_JOB_MS` is **26 000**, so the threshold is below the job it describes
      ✓; a queued job now reads **"step 1 of 6"**, not "step 6 of 6" ✓; the skeleton's and the
      failure card's guards are inside the 110 web tests and unchanged ✓
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓; the
      worker's import graph is clean (`import app.services.pipeline` in the **worker** container ✓)

**The worker flagged its own gap, and the manager reproduced it** ✓ — `record_scan_diagnostics` has
**no production caller**: the manager's own grep over `apps/ai/app/**` finds the definition in
`observability/usage.py`, the model and the endpoint's aggregation — and **nothing else**. So
`/admin/usage` reads **zeros** forever and the page says *"No scan diagnostics in this window."*
The worker's note is honest and correct that `services/pipeline.py` was outside the brief's file
list. **That file list was the manager's defect** (the third time: T-077's `pipeline.py`, now
T-070's) — the brief named the surfaces but not the one line that makes them alive.

**And the manager found the second half of the same defect — a privacy one.** The new table is
session-derived (it is one row per analysis), and `AGENTS.md` §2.7 is explicit: *"Deletion is a
**hard delete** (rows + files on disk)"* and the ledger empties itself with its session. The purge
(`apps/ai/app/services/session_endpoints.py::purge_session_data`) deletes `TaskReport`,
`TaskVerification`, `Task`, `Decision`, `JobEvent`, `Chunk`, `LLMCall`, `analyses` and `Job` — and
**not `ScanDiagnostics`** ✗. While the writer has no caller the table stays empty and nothing is
kept; the moment the writer is wired, the product would keep a row **after the user leaves** ✗.
The counts are PII-free, but the promise is *"nothing is kept"*, and the ledger's own rows are
deleted with their session for the same reason ✓.

### Rework (R1) — the fix list, and nothing else changes

1. **Wire the writer.** One call in `apps/ai/app/services/pipeline.py`, right after the match table
   is built: `record_scan_diagnostics(db, job_id=…, table=match_table)`. The counts describe
   whatever extraction is running — the model's today, the scan's after the switchover ✓ — and a
   failed analysis must not leave a half-written row.
2. **The purge must delete the rows.** `apps/ai/app/services/session_endpoints.py` gains the
   `ScanDiagnostics` delete beside the ledger's, so the table empties with its session exactly as
   `llm_calls` does. A test asserts it: write a row, purge the session, the row is gone.
3. **The brief's file list is amended** (the manager's defect): `apps/ai/app/services/pipeline.py`
   and `apps/ai/app/services/session_endpoints.py` are in scope.
4. **The live proof**: after an analysis, `/admin/usage` shows `scans >= 1` with the counts — and
   after the session ends, the row is **gone**. The manager's own live read today shows `scans: 0`,
   which is the defect.
5. Re-run every box above. The rest of the task is accepted as it stands: the endpoint, the relay,
   the typing, the rendering, the migration, the schema's privacy promise and the loader's re-timing
   are all **verified**.

**Nothing else in the task changes**: the counts' definitions (a `wording` row is not a catalogue
hit; a skill listed twice is one term; the rates are computed on read so the formula cannot drift
from the counters), the `null`-on-zero-denominator rule, the page's wording, the six stages and the
8-second threshold are all accepted.
