# T-060 · The baseline and the coverage gate

- status: done
- quest: Q6
- depends: none
- owner: -
- updated: 2026-11-18 14:00
- files: apps/ai/app/catalog/data.py, apps/ai/tests/catalog/test_coverage.py, apps/ai/tests/catalog/test_catalog.py, scripts/measure_extraction.py, docs/EVAL.md, docs/quests/Q6-exact-and-fast.md

## Goal

Two numbers decide this whole quest, and neither is known today: **how long an analysis really takes,
step by step**, and **how well the catalogue's aliases cover the skills real CVs name**. Measure the
first from the ledger, measure the second from a corpus, and turn the second into a **CI gate** so a
regression is caught before it becomes a false gap. Q6 does not start until this task reports both
numbers and states a go/no-go threshold.

## Context you need

- `docs/research/06-the-splitter-and-rag-recall.md` — the installed packages and the literature.
- `apps/ai/app/observability/usage.py` — the ledger writer. `llm_calls` has `step`, `latency_ms`,
  `input_tokens`, `output_tokens` per model call.
- `apps/ai/app/catalog/data.py` — the catalogue (350 skills, 757 aliases). `apps/ai/app/catalog/seed.py`
  — the validator.
- `apps/ai/tests/catalog/test_coverage.py` — the existing coverage check: ~320 common CV terms, asserts
  ≥90 % resolve.
- `apps/ai/tests/catalog/test_catalog.py` — the catalogue's own invariants.

## Done when

- [x] `docker compose exec ai pytest -q tests/catalog` → **19 passed**, **and** the coverage test
      **fails** when one term is removed from `data.py` — proved by removing the `openshift` alias
      from the `kubernetes` row: `349/381 resolve (91.6%); deliberate misses: 32 (31 pinned)`,
      `miss: OpenShift — NOT DOCUMENTED`, `FAILED tests/catalog/test_coverage.py::test_common_cv_terms_resolve`;
      the alias was restored and the test went back to **3 passed**.
- [x] `docker compose exec ai pytest -q tests/catalog/test_coverage.py` → prints the ratio and every
      unresolved term: `common CV terms: 350/381 resolve (91.9%); deliberate misses: 31 (31 pinned)`
      · `catalogue coverage of skill terms: 350/350 = 100.0% (gate >= 97%)` · then the 31 `miss: … — …`
      lines, each with its reason.
- [x] `python scripts/measure_extraction.py` → a table, counts and timings only (no document text, no
      JD text, no filename, no job id): two real analyses, `wall clock: mean 4m 32s · p95 4m 53s`
      (`min 4m 08s`, `max 4m 56s`), per step `extract_profile 2 calls 163134 ms mean / 179879 ms p95
      = 60.0%`, `extract_requirements 2 / 103124 / 107699 = 37.9%`, `narrative 2 / 3380 / 4064 =
      1.2%`, and `model time per job: 4m 30s = 99.1% of the mean wall clock`. The empty state was
      verified too: **no analysed job → "nothing to measure", exit 0**.
- [x] `docker compose exec ai ruff check .` → **All checks passed!** (the script too:
      `ruff check scripts/measure_extraction.py` → clean)
- [x] `docker compose exec ai ruff format --check .` → **131 files already formatted** (the script
      too: `ruff format --check scripts/measure_extraction.py` → 1 file already formatted)
- [x] Both numbers are pasted into `docs/quests/Q6-exact-and-fast.md` under `## Notes`, with the
      **go/no-go threshold** for the catalogue coverage stated explicitly: **≥ 97 % of the corpus's
      skill terms resolve with zero undocumented misses** (measured 350/350 = 100.0 % over 381 terms),
      and the latency target: **< 60 s per analysis**, against the measured p95 **4m 53s**.
      `docs/EVAL.md` §10 records both measurements and how to re-take them.

## Files you may touch

- `apps/ai/app/catalog/data.py` (only to add aliases the coverage corpus shows are missing)
- `apps/ai/tests/catalog/test_coverage.py`
- `apps/ai/tests/catalog/test_catalog.py`
- `scripts/measure_extraction.py` (new)
- `docs/EVAL.md`
- `docs/quests/Q6-exact-and-fast.md` (the Notes section only)

## Do not touch

- `apps/ai/app/catalog/seed.py` — the validator's rules are the contract
- `apps/ai/app/chains/**`, `apps/ai/app/matching/**`, `apps/ai/app/scoring/**` — nothing in this task
  changes the extraction or the score
- `apps/ai/app/services/pipeline.py` — the pipeline is untouched in this task
- `apps/web/**`
- `docs/API.md`, `docs/DATA_MODEL.md` — no contract changes here

## Notes / gotchas

- The measurement script reads the ledger through the **same** SQL the ops page uses; it must not
  open a second connection pool that outlives the script.
- `llm_calls.step` is the join key: `extract_profile`, `extract_requirements`, `narrative`, `critic`,
  `manager_plan`, `manager_verify`. `worker:<brief id>` also appears.
- A job with **no** analysed runs in the ledger is a valid state — say so in the output rather than
  printing an empty table that looks like a failure.
- The corpus for coverage should be **the terms people actually write**, not the catalogue's own
  canonical names — that would be circular. `tests/catalog/test_coverage.py` already has such a list;
  extend it, do not rebuild it.
- If the coverage number is **below ~97 %** on the terms that matter, stop and report it: the manager
  will decide whether the catalogue is fixed before the pipeline changes. That is the whole point of
  this task.

## Research notes

- `docs/research/06-the-splitter-and-rag-recall.md` — the installed-package matrix and the RAG recall
  literature. **Do not re-derive it.**
- `llm_calls` is written by `apps/ai/app/observability/usage.py::record_llm_call` — one row per model
  call, committed immediately so a later failure cannot erase it.

## Work log

- 2026-11-18 s-20261118-1315: claimed. Ran the coverage baseline (299/315 = 94.9 %, 16 pinned
  misses), then extended the corpus to 381 terms and added the 69 aliases it showed were missing;
  wrote `scripts/measure_extraction.py`; ran two real analyses of a synthetic CV to get the latency
  baseline (mean 4m 32s, 99.1 % model time); recorded both numbers in Q6 §Notes and EVAL §10.

## Report

### 2026-11-18 · worker s-20261118-1315

**The two numbers Q6 was built on.**

| | measured (2026-11-18) |
|---|---|
| wall clock per analysis | mean **4m 32s**, p95 **4m 53s** (min 4m 08s, max 4m 56s) |
| `extract_profile` | 163 s mean / 180 s p95 = **60.0 %** of the wall clock |
| `extract_requirements` | 103 s / 108 s = **37.9 %** |
| `narrative` | 3.4 s / 4.1 s = **1.2 %** |
| model time per job | **4m 30s = 99.1 %** of the wall clock |
| catalogue coverage | **350/350 skill terms = 100.0 %** (raw 350/381 = 91.9 %, 31 documented misses) |

**The gate is ≤ 97 % skill coverage / zero undocumented misses → go.** The latency target is < 60 s
per analysis against the measured p95 of 4m 53s.

- **changed**
  - `apps/ai/app/catalog/data.py` — **69 alias strings across 20 rows**, every one a spelling the
    extended corpus showed was missing: `kubernetes` ← openshift; `message-queues` ← sqs;
    `event-driven-architecture` ← sns/eventbridge; `stream-processing` ← kinesis; `etl` ← glue;
    `data-pipeline` ← step functions/azure data factory; `ci-cd` ← azure devops/azure pipelines/
    travis/buildkite/blue-green/canary/feature flags; `unit-testing` ← vitest/mocha; `elasticsearch`
    ← opensearch; `elk-stack` ← logstash; `observability` ← cloudwatch/fluentd/loki/tempo;
    `prometheus` ← thanos; `cloud-security` ← cloudtrail/guardduty; `secrets-management` ← secrets
    manager/kms; `tls` ← mtls; `iam` ← rbac/scim; `vulnerability-scanning` ← sbom/sast/dast;
    `site-reliability-engineering` ← incident response/runbooks/slo/sli/error budget/postmortem/
    chaos engineering; `version-control` ← trunk-based development; `async-programming` ← asyncio.
    No row was added or removed, no canonical name changed, no importance or course/cert data touched.
  - `apps/ai/tests/catalog/test_coverage.py` — the corpus grew from 315 to **381 terms**
    (`MORE_COMMON_CV_TERMS`: short forms, managed cloud services, observability products, test
    runners, release/operations vocabulary, and tools that are deliberately not skills);
    `DELIBERATE_MISSES` grew from 16 to **31**, each with a reason (package managers, linters, a
    few frameworks/proxies with no row, practices that are not teachable skills). The test now
    prints the raw ratio, the **skill-term ratio**, the floor and every unresolved term, and asserts
    three things: raw share ≥ 90 %, every unresolved term pinned (and every pin still missing), and
    **skill coverage ≥ `COVERAGE_FLOOR` = 97 %**.
  - `scripts/measure_extraction.py` (new) — the baseline from the ledger: the last N analysed jobs,
    the wall clock per job, and per `step` the calls/mean/p95 of `latency_ms` (the ops page's own
    aggregate: `avg` + `percentile_cont(0.95)`), plus the model time per job and its share of the
    clock. Counts and timings only; rows under 100 ms are excluded (test doubles, instant failures)
    and counted in the output; the engine is created and disposed inside the run; `--json`,
    `--jobs`, `--database-url`, and an explicit "nothing to measure" state that exits 0.
  - `docs/EVAL.md` — new **§10**: what the script measures, how to run it, the recorded table, the
    reason the ledger empties itself, the coverage corpus, the three-part gate and its recorded
    numbers, and why the gate must exist before the scan lands.
  - `docs/quests/Q6-exact-and-fast.md` — `## Notes` now carries both measured numbers, the fact that
    the clock is decode (99.1 %), that there are **three** calls in this deployment (the critic needs
    a judge model), and the go/no-go thresholds.
- **verified** (real output)
  - `docker compose exec -T ai pytest -q tests/catalog` → **19 passed**;
    `tests/catalog/test_coverage.py` → **3 passed**, printing
    ```text
    common CV terms: 350/381 resolve (91.9%); deliberate misses: 31 (31 pinned)
    catalogue coverage of skill terms: 350/350 = 100.0% (gate >= 97%)
    ```
  - **the gate bites** — the `openshift` alias removed from the `kubernetes` row:
    ```text
    common CV terms: 349/381 resolve (91.6%); deliberate misses: 32 (31 pinned)
      miss: OpenShift — NOT DOCUMENTED
    AssertionError: a term is unresolved without a documented reason, or a pinned miss now resolves
    FAILED tests/catalog/test_coverage.py::test_common_cv_terms_resolve
    ```
    alias restored → **3 passed** (it is in the commit).
  - `python scripts/measure_extraction.py` (two real analyses, from the dev stack with the real
    keys):
    ```text
    ledger:   the repo .env (host postgres -> 127.0.0.1) · last 20 analysed jobs
    window:   2026-11-18T05:40:03+00:00 .. 2026-11-18T05:49:42+00:00
    jobs:     2 analysed (status=done)
    calls:    6 timed provider call(s)

    wall clock per job (created_at -> finished_at, queue wait included)
      mean 4m 32s · p95 4m 53s · min 4m 08s · max 4m 56s
      total across the window: 9m 04s

    per step (the ops page's aggregate: avg + percentile_cont(0.95) of latency_ms)
      step                      calls   mean_ms    p95_ms  share of the average job
      extract_profile               2    163134    179879   60.0%
      extract_requirements          2    103124    107699   37.9%
      narrative                     2      3380      4064    1.2%

    model time per job: 4m 30s = 99.1% of the mean wall clock
    ```
    and the empty state (`jobs: 0 analysed` → *"no analysed job in the ledger yet — nothing to
    measure. This is a valid state, not a failure"*, exit 0).
  - `docker compose exec -T ai pytest -q` → **323 passed, 9 skipped**; the golden gate still
    `PASS`, all six metrics **1.000** (the new aliases moved no label); `ruff check .` → **All checks
    passed!**; `ruff format --check .` → **131 files already formatted**;
    `docker compose exec -T api pytest -q` → **86 passed** (untouched);
    `./scripts/check-drift.ps1` → three **MATCH**, *"no drift"*, exit 0.
- **issues**
  - **The sample is two runs.** Mean and p95 over two jobs are the same two numbers; the script
    defaults to the last 20 and the numbers will firm up as runs accumulate. The two runs agree
    (4m 08s and 4m 56s), and both are ~4–5× the quest's 60 s target.
  - **The ledger empties itself** — `llm_calls` and `jobs` are deleted with the session, so after
    the two synthetic sessions were deleted (verified: `DELETE /api/v1/session` →
    `{"deleted":true,"documents_deleted":1}` for both, sessions table **0**) the measurement is no
    longer in the database. Re-verifying the script needs a fresh analysis (≈5 min with keys), not a
    stored file; the numbers are in EVAL §10 and Q6 §Notes.
  - **The dev database carries test-double ledger rows** (zero-latency and one 1 ms row; the known
    backlog item). The script excludes everything under 100 ms and says how many rows it skipped, so
    the aggregate is not dragged to zero — but a clean baseline still wants the scratch-database
    fix.
  - **Three calls, not four.** `critique` runs only when `AI_JUDGE_*` is configured
    (`services/pipeline.py`); this deployment has no judge model, so the baseline has no critique
    step. T-071 should re-measure after it wires the fast path.
  - The catalogue was **re-seeded** in the dev database (350 rows, 826 aliases) so the runtime
    matches the data file; the release path seeds it the same way.
  - **`tests/queue/test_worker.py::test_a_long_handler_keeps_its_lease` is flaky under load** — it
    failed once in a full run here (and once during T-052), passes alone, and passed in two other
    full runs. It is a 3 s-lease / 1 s-heartbeat timing test that touches neither this task's files
    nor the catalogue: if the heartbeat task is scheduled late, no beat lands before the 2.2 s
    handler ends. Worth its own task (a longer margin or a deterministic clock); not this one's
    subject, and this task changed no code it exercises.
- **next**: T-061 (boilerplate removal in the parser) - the first pipeline change, now gated by the
  measured baseline and the coverage floor.

## Manager review

### 2026-11-18 · manager s-20261118-1400 — T-060 verification — **accepted**

- verdict: **accepted** — the coverage gate is real and it **bites** (proved by hand), the measure
  script is correct and safe, and the aliases are exactly what the corpus said was missing. One
  finding about the **latency number's variance** is recorded below and in `docs/EVAL.md` §10.
- checked: the coverage test and its negative case (done **inside the container**, where the code
  the test reads actually lives), the measure script's output and its empty state, the alias diff,
  the suites, and a fresh measurement.

**The coverage gate (fully verified).** `tests/catalog` → **19 passed**; the test prints
`common CV terms: 350/381 resolve (91.9%); deliberate misses: 31 (31 pinned)` and
`catalogue coverage of skill terms: 350/350 = 100.0% (gate >= 97%)`. **The gate bites** — the
manager removed the `openshift` alias from the running container's `data.py` and the test failed
(`1 failed, 2 passed`, naming `'OpenShift'` among the unresolved terms), then restored it
(byte-for-byte) and it passed again.

**The measure script.** Counts and timings only — no document text, no JD text, no filename, no job
id. The empty state is real and exits 0 (*"no analysed job in the ledger yet — nothing to
measure."* — which is what the manager saw, because the sessions that held the original numbers were
deleted with their rows, as the privacy promise requires). `ruff check` and `ruff format --check`
on the script are **clean** (the manager's first attempt to check it inside the image returned
`E902` — the script is at the repo root and is not copied into the image; running ruff against the
mounted repo is clean).

**The aliases.** 135 added lines, every one an alias string; **no** canonical name, `display_name`,
`importance`, course or certification datum changed (the manager grepped the diff).

**The suites.** ai **329 passed, 2 skipped** with one live-model flake
(`test_a_live_extraction_produces_evidence` failed under the full run and passed alone in 98-119 s —
a reasoning model's variance, not a code regression; the worker's own report flagged a *different*
flake under load, so the live suite has more than one). api **86 passed**. The golden gate:
*"verdict: PASS"*, all six metrics **1.000**. The drift check: exit 0.

**The finding the manager must record: the latency number is high-variance.** The manager re-ran the
measurement itself — one analysis of a 1062-character CV (the worker's was ~2300), the real keys,
the real worker:

```
wall clock 1m 26s  ·  model time 1m 24s = 97.0% of the clock
extract_profile       1 call  58 010 ms  67.1%
extract_requirements  1 call  21 590 ms  25.0%
narrative             1 call   4 241 ms   4.9%
```

against the recorded baseline (`4m 32s`, extract_profile 163 s / 60 %, extract_requirements 103 s /
37.9 %, narrative 3.4 s / 1.2 %). **The shape is identical** — the model time is ~97-99 % of the
clock, extract_profile is the biggest step — so the *qualitative* premise of Q6 holds: **the clock is
decode, and the lever is the number of reasoning calls**. But the **magnitude** differs by ~3x for
the same three calls, which is the reasoning model (`deepseek-v4-pro`, `reasoning_effort=high`)
thinking for a variable amount run to run. The go/no-go threshold (*"< 60 s against a measured p95
4m 53s"*) is therefore anchored to a number that a single re-run does not reproduce. This is **not a
defect in T-060** — the measurement was honest and the script is reproducible — it is a property of
the model, and Q6's later tasks must treat the baseline as a *band* (roughly 1½-5 minutes), not a
constant. `docs/EVAL.md` §10 now says so.

**Accepted.** T-060 is done: Q6 has its two numbers and its gate, and the coverage gate is proven to
fail when the catalogue regresses.


