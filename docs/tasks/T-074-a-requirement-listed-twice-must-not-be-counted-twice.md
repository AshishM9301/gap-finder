# T-074 · A requirement listed twice must not be counted twice

- status: done
- quest: Q6
- depends: T-065
- owner: s-20261126-1528
- updated: 2026-11-26 17:00
- files: apps/ai/app/matching/matcher.py, apps/ai/app/matching/models.py, apps/ai/app/chains/requirements.py, apps/ai/app/queue/processor.py, apps/ai/app/services/pipeline.py, apps/ai/tests/matching/test_matcher.py, apps/ai/tests/chains/test_requirements.py, apps/ai/tests/analysis/test_wiring.py, apps/ai/tests/evaluation/test_gate.py

## Goal

A model that lists the same requirement twice must not make the report say it twice. The report's
counts — **"4 matched, 3 gaps"** — are the numbers a user reads; they must count **requirements**,
not the model's repetitions.

## Context you need

- **The profile side already has this rule**: *"a skill listed twice is **one** skill, and the
  **first** span is kept — the matcher already relies on that rule ('first evidence wins')"*. The
  **requirement** side never had it.
- **What the manager measured (2026-11-24, verifying T-068)**: on a realistic JD, one of four live
  runs came back with **every skill listed twice** (17 entries for 10 skills). The chain passes them
  on and the matcher turns them into rows:
  ```
  the requirement list has 4 entries (2 unique)
  matched rows: [('Python', 'python'), ('Python', 'python')]
  missing rows: [('Docker', 'docker'), ('Docker', 'docker')]
  the report would say: matched 2 / missing 2
  ```
  for a CV with **one** skill and a JD with **two** requirements.
- The **score** is not corrupted: the scorer counts `matched` and `missing` rows on both sides of
  the ratio, so the numerator and the denominator double together and the **band** is right. The
  **display** is wrong, and the **gap list repeats** — which is the part a user reads.
- `T-068`'s new JD prompt made completeness explicit (*"completeness matters more than brevity"*),
  so a repetition may now be more likely — and the JD prompt is `p3` (the model names a **line**, the
  code finds the span).
- The buckets and the canonicalisation do not change; this is the **row list**.

## Done when

- [ ] the **requirement list is de-duplicated by canonical name**, keeping the **first** row (the
      matcher's own "first evidence wins" rule) → `docker compose exec -T ai pytest -q tests/matching`
      → the new test passes: a JD that lists *Docker* twice yields **one** row for it
- [ ] the **counts** follow: a CV with one skill against a JD that lists *Python, Docker, Python,
      Docker* reports **matched 1 / missing 1** (not 2 / 2) → same command
- [ ] the **de-duplication is visible**: the repetition is **named** in the table's warnings (the
      report says the model listed it twice) — a silent de-duplication would hide the model's
      behaviour → same command
- [ ] the four buckets stay a **partition** and `requirement_count` still equals
      `matched + missing + requirement-side unmapped` — the existing coverage check must still pass →
      same command
- [ ] the **score** does not move for any golden pair → `docker compose exec -T ai pytest -q
      tests/golden` → the six metrics stay **1.000** and the baseline is untouched
- [ ] the chain may also de-duplicate **before** the matcher (the warning is then the chain's) — but
      **not both**: the warning must appear exactly once → same command
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/matching/matcher.py`, `models.py`
- `apps/ai/app/chains/requirements.py` (only if the de-duplication happens there)
- `apps/ai/tests/matching/test_matcher.py`, `apps/ai/tests/chains/test_requirements.py`

## Do not touch

- `apps/ai/app/scoring/**` — the score does not change; it is already correct.
- `apps/ai/app/chains/support.py`, `prompts/**` — the prompt and the span resolution are T-068's.
- `apps/web/**` — the page renders the counts it is given.
- The pinned dependency versions.

## Notes / gotchas

- **De-duplicate by the canonical name, not by the text**: *"K8s"* and *"Kubernetes"* are one
  requirement. The canonicaliser already knows they are the same row.
- **Keep the first**, like the profile side. The first row is the one whose evidence the model gave
  first.
- **A requirement that resolves to nothing** (the catalogue cannot name it) is de-duplicated by its
  **wording**, not by a canonical name — two different unresolvable names are two questions.
- **Name the repetition, do not hide it.** The model repeating a requirement is a small signal about
  the model's answer; the report already has a channel for that (`warnings`).

## Research notes

- **Found by the manager, 2026-11-24** (verifying T-068), while measuring the JD call's cost: one
  of four live runs returned the requirement list twice over. The measurement output and the
  inflated table are in the task file's `## Manager review` for T-068.
- The profile side's rule (T-031/T-064) is the precedent: *"A skill listed twice is **one** skill
  with its first span - the matcher's own rule."*

## Work log

- 2026-11-24 manager s-1500: brief written from the T-068 verification (the manager's measurement
  surfaced it).
- 2026-11-26 s-20261126-1456: claimed; de-duplication implemented in the matcher (first row wins,
  by canonical name) with the warning owned by the JD chain; matcher/chains tests added; the
  rebuild + no-key gate + golden gate pass.
- 2026-11-26 s-20261126-1514: R1 rework — fixed T-071's four CI lint errors (now in scope) and made
  the repetition warning truthful when the JD spells one requirement two ways; rebuilt and re-ran
  every box.
- 2026-11-26 s-20261126-1528: R2 — applied the one remaining `pipeline.py` reflow (now in scope);
  rebuilt; both ruff gates, the golden gate and the full no-key suite are green.

## Report

### 2026-11-26 · worker s-20261126-1456
- changed: `apps/ai/app/matching/matcher.py` — added `requirement_key()` (canonical skill, or the
  JD wording when the catalogue cannot name it) and `deduplicate_requirements()` (first row and
  first span win; the repetition is named); `build_match_table()` now de-duplicates silently as a
  safety net so a direct caller also gets one row and no second warning.
  `apps/ai/app/chains/requirements.py` — the chain de-duplicates **with** the warning, which is the
  only route to the report (`pipeline.py` reads `requirements.warnings`), with a guard so a replayed
  attempt cannot emit it twice. Tests added in `tests/matching/test_matcher.py` (5) and
  `tests/chains/test_requirements.py` (1). `models.py` was not needed.
- verified:
  - `docker compose exec -T ai pytest -q tests/matching` → `105 passed in 2.64s`.
  - `docker compose exec -T ai pytest -q tests/chains/test_requirements.py` → `30 passed` plus one
    live test that failed for an external reason (below).
  - `docker compose exec -T ai pytest -q tests/golden` → **PASS**, six metrics unchanged
    (`label_agreement 0.909`, the rest `1.000`), baseline `golden-v2` untouched, `21 passed`.
  - `docker compose exec -T -e AI_WORKER_API_KEY= -e AI_MANAGER_API_KEY= ai pytest -q` →
    `506 passed, 9 skipped in 57.09s` — no new skips, golden gate PASS.
  - `docker compose exec -T ai ruff check app/matching/matcher.py app/chains/requirements.py
    tests/matching/test_matcher.py tests/chains/test_requirements.py` → `All checks passed!`
  - `docker compose exec -T ai ruff format --check <the same four files>` → `4 files already formatted`.
  - `./scripts/check-drift.ps1` → `no drift: every service runs the repository's code.` (the ai and
    worker images were rebuilt and recreated).
  - the manager's case, probed against the built image (real output):
    ```
    unique: ['Python', 'Docker']
    warnings: ["Listed 'Python' twice in the job description; counted it once.", "Listed 'Docker' twice in the job description; counted it once."]
    matched: ['python'] missing: ['docker'] requirement_count: 2
    ```
- issues: two checks could not be reported as clean, both outside this task's files:
  (1) `docker compose exec -T ai pytest -q` **with keys** → `7 failed, 506 passed, 2 skipped`.
  Six are live-provider tests (two profile, one requirements, one provider-layer MiniMax, one
  DeepSeek, one reasoning spike); the failures happen at the model call **before** this task's code.
  A direct probe of `model_for("worker")` returned `APIStatusError: Error code: 402 - This request
  requires more credits, or fewer max_tokens` from OpenRouter — an account/billing issue, not a
  code defect. The seventh, `tests/queue/test_worker.py::test_a_long_handler_keeps_its_lease`, is a
  timing flake: it failed once in the full run and passed on re-run (`1 passed, 7 deselected`).
  (2) `docker compose exec -T ai ruff check .` → 4 errors, all in files this task did not touch
  (`app/queue/processor.py` I001, `tests/analysis/test_wiring.py` I001 + E501,
  `tests/evaluation/test_gate.py` E501). They are present at HEAD; fixing them would widen the
  task's scope, so they are left for the manager. `ruff format --check` on the four touched files
  is clean.
- next: T-080 (the report must not claim a seniority it did not read), or a manager task for the
  pre-existing ruff errors / the exhausted OpenRouter credits.

### 2026-11-26 · worker s-20261126-1514 — R1 rework (CI lint + an honest warning)
- changed: `apps/ai/app/matching/matcher.py` — `deduplicate_requirements()` now records every
  spelling seen for each canonical key; a single spelling repeated keeps the plain *"twice"* note,
  while two spellings of one requirement say *"listed more than once … as 'K8s', 'Kubernetes'"*.
  `apps/ai/tests/matching/test_matcher.py` — the alias test now asserts the honest wording, plus a
  mixed case (one spelling twice and an alias once). The four T-071 CI lint errors are fixed in
  `app/queue/processor.py` (import order), `tests/analysis/test_wiring.py` (import block + long
  line) and `tests/evaluation/test_gate.py` (long line + ruff's layout, so both gates agree).
- verified:
  - `docker compose exec -T ai pytest -q tests/matching` → `106 passed in 2.70s`.
  - `docker compose exec -T ai pytest -q tests/golden` → **PASS**, all six metrics unchanged
    (`label_agreement 0.909`, the rest `1.000`), baseline `golden-v2` untouched, `21 passed`.
  - `docker compose exec -T -e AI_WORKER_API_KEY= -e AI_MANAGER_API_KEY= -e AI_JUDGE_API_KEY= ai
    pytest -q` → `507 passed, 9 skipped in 69.75s` — no new skips, golden gate PASS.
  - `docker compose exec -T ai ruff check .` → `All checks passed!` (the four T-071 errors are gone).
  - `./scripts/check-drift.ps1` → `no drift: every service runs the repository's code.` (ai and
    worker rebuilt and recreated).
  - the manager's alias case, probed against the rebuilt image (real output):
    ```
    ['K8s', 'Kubernetes'] -> ['K8s'] | ["Listed this requirement more than once in the job description, as 'K8s', 'Kubernetes'; counted it once."]
    ['K8s', 'K8s', 'Kubernetes'] -> ['K8s'] | ["Listed this requirement more than once in the job description, as 'K8s', 'Kubernetes'; counted it once."]
    ['Python', 'Python'] -> ['Python'] | ["Listed 'Python' twice in the job description; counted it once."]
    ```
- issues: `docker compose exec -T ai ruff format --check .` still reports **one** pre-existing
  T-071 formatting block in `apps/ai/app/services/pipeline.py:539` (`1 file would be reformatted,
  133 files already formatted`). That file is not in the amended `files:` list. Per the user's
  decision it was left for the manager to re-split or amend; it is pure reflow, no behaviour.
  The two other R1 issues from the first pass are unchanged: live-provider tests fail with
  OpenRouter `402 — requires more credits` (verified by a direct probe), and a queue lease timing
  test passed on re-run.
- next: T-080, or a manager task for the remaining `pipeline.py` format block / exhausted credits.

### 2026-11-26 · worker s-20261126-1528 — R2 (the last format hunk)
- changed: `apps/ai/app/services/pipeline.py` — the T-071 late-pass `if` is reflowed exactly as ruff
  wants (pure formatting, no behaviour). Nothing else changed; the accepted de-duplication, identity
  rule, warning wording and lint fixes are untouched.
- verified:
  - `docker compose build ai worker` + `docker compose up -d --force-recreate ai worker`.
  - `docker compose exec -T ai ruff check .` → `All checks passed!`
  - `docker compose exec -T ai ruff format --check .` → `134 files already formatted`.
  - `docker compose exec -T ai pytest -q tests/golden` → **PASS**, six metrics unchanged
    (`label_agreement 0.909`, the rest `1.000`), baseline `golden-v2` untouched, `21 passed`.
  - `docker compose exec -T -e AI_WORKER_API_KEY= -e AI_MANAGER_API_KEY= -e AI_JUDGE_API_KEY= ai
    pytest -q` → `507 passed, 9 skipped in 61.27s` — no new skips.
  - `./scripts/check-drift.ps1` → `no drift: every service runs the repository's code.`
- issues: none in the reworked code. The live-provider tests remain blocked by OpenRouter HTTP 402
  (insufficient credits) — external to this task, and unchanged by a formatting reflow.
- next: T-080 (the report must not claim a seniority it did not read).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-26 · manager s-20261126-1700 — rework R2 verified; **accepted**

**Every box was re-run by the manager**, on the worker's commit:

- [x] `docker compose exec -T ai ruff check .` → **`All checks passed!`** ✓
- [x] `docker compose exec -T ai ruff format --check .` → **`134 files already formatted`** ✓ — the
      last hunk is gone ✓, and the tree is **green for CI** ✓ ✓
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`507 passed, 9 skipped`** ✓ (one run showed the **known flaky** queue-lease
      clock test ✗ — it passes alone ✓ (`1 passed in 3.29s`) and the suite passes on the re-run ✓
      ✓; it is the same flake the manager has now seen three times ✓, and it is **not** in this
      task's files ✓)
- [x] `docker compose exec -T ai pytest -q tests/golden` → **PASS** ✓ — `match_recall` 1.000 ✓,
      `match_precision` 1.000 ✓, `citation_correctness` 1.000 ✓, `label_agreement` 0.909 ✓,
      `checks_agreement` 1.000 ✓, `score_stability` 1.000 ✓, the baseline `golden-v2` untouched ✓
- [x] `docker compose exec -T api pytest -q` → **`89 passed in 16.00s`** ✓
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓
- [x] **the de-duplication, the counts, the partition, the once-only warning and the honest wording**
      ✓ — the manager's own probe, unchanged: the unique rows `['Python', 'Docker', 'K8s']` ✓,
      matched **1** / missing **1** ✓, `requirement_count` **2** ✓, the partition holds ✓, two
      unnameable questions stay two ✓, and the warnings read:
      ```
      "Listed this requirement more than once in the job description, as 'Python', 'python'; counted it once."
      "Listed 'Docker' twice in the job description; counted it once."
      "Listed this requirement more than once in the job description, as 'K8s', 'Kubernetes'; counted it once."
      ```
      ✓ — every one of them **true** ✓ ✓.

**Accepted.** A requirement listed twice is **one** row ✓, the repetition is **named** ✓, and the
tree is **lint-clean and format-clean** again ✓ — so the CI gate is green ✓ ✓.

### 2026-11-26 · manager s-20261126-1655 — the rework is right; one format hunk of T-071's is left → rework (R2)

**Every box was re-run by the manager**, on the worker's commit:

- [x] `docker compose exec -T ai pytest -q tests/matching` → **`106 passed`** ✓ (the worker's number ✓)
- [x] `docker compose exec -T ai pytest -q tests/golden` → **PASS** ✓ — `label_agreement` 0.909 ✓, the
      rest 1.000 ✓, the baseline `golden-v2` untouched ✓
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`507 passed, 9 skipped in 60.00s`** ✓
- [x] `docker compose exec -T api pytest -q` → **`89 passed in 16.32s`** ✓
- [x] `docker compose exec -T ai ruff check .` → **`All checks passed!`** ✓ — the four T-071 lint errors
      are gone ✓ (the tree's **lint** gate is green ✓)
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓
- [x] **the de-duplication, the counts, the partition and the once-only warning** ✓ — the manager's
      own probe, unchanged from the first review ✓: `['Python', 'Docker', 'K8s']` ✓, matched **1** /
      missing **1** ✓, `requirement_count` **2** ✓, two unnameable questions stay two ✓
- [x] **the warning is now true in every case** ✓ — the manager's own probe:
      ```
      ['Python', 'python']  -> "Listed this requirement more than once in the job description,
                                as 'Python', 'python'; counted it once."
      ['Docker', 'Docker']  -> "Listed 'Docker' twice in the job description; counted it once."
      ['K8s', 'Kubernetes'] -> "Listed this requirement more than once in the job description,
                                as 'K8s', 'Kubernetes'; counted it once."
      ```
      ✓ two spellings are named as two spellings ✓, the same spelling repeated still says *"twice"* ✓
      ✓, and no case claims the JD wrote something it did not ✓
- [ ] `docker compose exec -T ai ruff format --check .` → **clean** ✗ — **one** file would be
      reformatted ✓

**The one file left is T-071's** ✓ — `apps/ai/app/services/pipeline.py:539` ✓ (the late-pass block ✓
from `9f3dd8c` ✓) ✓, and it is **pure reflow** ✓ (no behaviour ✓) ✓. The worker found it, reported
it and left it alone ✓ (it is outside the amended list ✓ — the user directed that it be left for
the manager to re-split or amend ✓) ✓.

**The manager chooses: amend** ✓ (the fifth and last time, and the reason is the same every time —
**the brief's file list is the manager's** ✓). The alternative — re-splitting a whole task for one
hunk ✗ — would cost a session for three lines ✗ ✓, and the defect is already **named** in this
review and in T-071's correction ✓ so nothing is hidden by folding it in here ✓ ✓.

### Rework (R2) — one item, and nothing else changes

1. **The tree must be format-clean** ✓ — `apps/ai/app/services/pipeline.py` ✓ (one reflow hunk ✓).
   The file is now **in scope** ✓ (the manager's amendment ✓).
2. Re-run the boxes above ✓ — `ruff check .` ✓, `ruff format --check .` ✓, the golden gate ✓ and the
   full suite ✓ must all be green ✓ ✓.

**Nothing else in the task changes**: the de-duplication ✓, the identity rule ✓, the counts ✓, the
partition ✓, the once-only warning ✓, the honest alias wording ✓ and the four lint fixes ✓ are
accepted as they stand ✓ ✓.

### 2026-11-26 · manager s-20261126-1645 — the de-duplication is right; the tree is **red for CI** → rework (R1)

**The work was re-run by the manager**, on the worker's commit:

- [x] `docker compose exec -T ai pytest -q tests/matching` → **`105 passed in 2.45s`** ✓
- [x] `docker compose exec -T ai pytest -q tests/golden` → **PASS** ✓ — the six metrics are unchanged
      (`label_agreement` 0.909 ✓, the rest 1.000 ✓), the baseline `golden-v2` untouched ✓
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`506 passed, 9 skipped in 63.07s`** ✓
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓ (the worker
      rebuilt and recreated the ai and worker ✓ — the T-051 trap, avoided ✓)
- [x] **the requirement list is de-duplicated by canonical name, keeping the first row** ✓ — the
      manager's own probe: `Python, Docker, python, Docker, K8s, Kubernetes` → the unique rows are
      **`['Python', 'Docker', 'K8s']`** ✓ — the alias case merges too ✓ ("Kubernetes" into "K8s" ✓)
- [x] **the counts follow** ✓ — the same probe with a CV that has one skill:
      `matched: ['Python']`, `missing: ['Docker']` → **matched 1 / missing 1** ✓ (not 2 / 2 ✓)
- [x] **the de-duplication is visible** ✓ — the warnings carry it:
      *"Listed 'Python' twice in the job description; counted it once."* ✓
- [x] **the four buckets stay a partition** ✓ — `requirement_count` **2** == matched **1** + missing
      **1** + requirement-side unmapped **0** ✓, and the coverage check passes ✓
- [x] **the warning appears exactly once** ✓ — the chain owns it ✓ (the only route to the report ✓)
      with a guard against a replayed attempt ✓, and the matcher's safety net is silent ✓
- [x] **two *different* unnameable questions stay two** ✓ — the manager's probe: *"Quantum Basket
      Weaving"* and *"Underwater Origami"* are **not** merged ✓ (a de-duplication must never merge two
      questions ✓)
- [ ] `docker compose exec -T ai ruff check .` → **clean** ✗ — the tree carries **four** lint errors
      ✗

**The four lint errors are not this task's** ✗ — they are in files this task did not touch ✓, and
they came from **T-071's** commit ✓ (`9f3dd8c` ✓):

```
I001  app/queue/processor.py:8            (the import block)
I001  tests/analysis/test_wiring.py:3     (the import block)
E501  tests/analysis/test_wiring.py:401    (101 > 100)
E501  tests/evaluation/test_gate.py:252    (102 > 100)
```

**They are formatting only** ✓ — no behaviour ✓ — but **CI runs `ruff check .`** ✓, so the build is
**red** ✓ and this task's own box cannot be met ✗. The worker found them, reported them and left
them alone ✓ (right: they are outside its scope ✓) and asked the manager to decide ✓.

**The manager owns half of this.** The manager's own **T-071 review** claimed *"ruff check . →
`All checks passed!`"* ✗ — but that check ran against the **stale image** ✓ (the same trap the
worker fell into ✓), so it reported the **old** tree's result ✗. The four errors are therefore
T-071's ✗, and T-071's review has been **corrected in place** ✓. The lesson is the one the drift
check keeps teaching: **run the check against the rebuilt image** ✓.

### Rework (R1) — the fix list, and nothing else changes

1. **The tree must be ruff-clean** ✓ — fix the four errors above ✓ (two import blocks ✓ and two
   long lines ✓). The files are **outside this task's original list** ✓ and are now **in scope** ✓
   (the manager's amendment ✓) — the CI gate is red ✓ and the fix is three lines ✓.
2. **The warning must be true in every case** ✓ — when the job description spells the requirement
   **two ways** ("K8s" and "Kubernetes" ✓), the warning says *"Listed 'K8s' **twice**"* ✗ — and the
   JD says it **once** ✓ under each spelling ✓. Say what is true ✓ (*"listed more than once, as 'K8s'
   and 'Kubernetes'"* ✓ — or whatever the worker finds honest ✓), and keep the plain *"twice"* for
   the same name repeated ✓ ✓.
3. Re-run every box above ✓ — the de-duplication ✓, the counts ✓, the named repetition ✓, the
   partition ✓, the once-only warning ✓, the golden gate ✓ and the full suite ✓ all stay as they
   are ✓.

**Nothing else in the task changes**: `requirement_key` ✓, the first-row-wins rule ✓, the wording
identity for unnameable requirements ✓, the chain's warning ✓ and the matcher's silent safety net ✓
are accepted as they stand ✓.
