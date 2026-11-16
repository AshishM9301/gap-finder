# T-043b · The two defects the golden dataset found

- status: done
- quest: Q4
- depends: T-043
- owner: s-20261116-1001
- updated: 2026-11-16 18:00
- files: apps/ai/app/evaluation/checks.py, apps/ai/app/matching/canonicalise.py, apps/ai/tests/golden/**, apps/ai/tests/evaluation/**, apps/ai/tests/matching/**, docs/EVAL.md

## Goal

The golden dataset found two real defects in the deterministic surface on the day it landed. This
task fixes both, so the dataset's **recorded** failures become **passes** — and the false
`low_confidence` badge on a good report goes away.

## Context you need

- **The dataset is the spec.** `apps/ai/tests/golden/` replays 22 hand-labelled pairs through the
  deterministic pipeline and compares the result with the baseline. The two defects below are
  **recorded in the dataset** (`pair-04-duplicate-requirement` expects `["coverage"]`), so today the
  gate is green *and* the defects are visible. **Fixing a defect means the label changes** — the
  dataset is the record, so it is updated in the same change.
- **Defect 1 — the coverage check vs a repeated requirement.** The **scorer** counts a repeated
  requirement twice **on purpose**: `docs/PLAN.md` §5's denominator is the JD's own requirements, and
  a JD that says "Python" twice asked twice (T-032's brief says so explicitly). The **gate's**
  `coverage` check compares the **de-duplicated** canonical sets against the row count
  `requirement_count` — so a repeated requirement fails the check. The manager reproduced it:
  `requirement_count = 2`, and the check reports **`coverage`**.
  **The fix belongs in the check** (`app/evaluation/checks.py`), not in the scorer: the check must
  compare the **rows** it was given, not a de-duplicated set.
- **Defect 2 — `OWASP Top 10` does not resolve.** The catalogue's canonical is `owasp-top-10`; the
  free text "OWASP Top 10" is **unmapped** (the manager verified: `"OWASP Top 10"` → nothing,
  while `"OWASP"` and `"OWASP Top Ten"` both resolve). The cause: the version fold runs on the
  **raw** text (T-031's rework), so the *spaced* spelling folds (`owasp top 10` → `owasp top`)
  while the *hyphenated* canonical does not (`owasp-top-10` has no space before the `10`, so it
  stays `owasp top 10`) — **the two forms land on different keys**.
  **The fix belongs in the canonicaliser** (`app/matching/canonicalise.py`): a canonical name and
  its spaced spelling must fold to the **same key**.
- **The narrow fold stays narrow.** `c++`, `s3`, `ec2`, `k8s`, `oauth2` must not fold; `python 3.11`
  must fold to `python`; `postgresql 16` must fold to `postgresql`.

## Done when

- [x] `docker compose exec -T ai pytest -q tests/golden` → all pass, and the six metrics are still
      **1.000** with `verdict: PASS` — **the baseline does not move** → **`15 passed`**; the six
      lines read `= 1.000 (baseline 1.000)` and `verdict: PASS`; `baseline.json` is **not in the
      diff**
- [x] `docker compose exec -T ai pytest -q` → all pass **with no API key** (the live provider tests
      skip), and the count is printed in the report → **`281 passed, 8 skipped`** (keys blanked; the
      8 skips are the live provider tests)
- [x] `docker compose exec -T ai ruff check . && docker compose exec -T ai ruff format --check .` →
      clean → `All checks passed!` / `128 files already formatted`
- [x] **the coverage check no longer fails on a repeated requirement** — a test builds a match table
      with the same required skill twice and asserts the `coverage` check **passes**, while the
      scorer still counts it twice →
      `test_the_coverage_check_counts_a_repeated_requirement_as_two_rows` (`requirement_count == 3`,
      `required_total == 3`, `required_matched == 2`, `required_coverage == 2/3`, `evaluate == []`);
      the golden pair-04 line now reads `checks pass`
- [x] the coverage check **still fails** when a requirement is genuinely dropped — a test corrupts a
      table (a row removed) and asserts the check fails →
      `test_the_coverage_check_still_fails_when_a_row_is_dropped` → `["coverage"]`
- [x] **"OWASP Top 10" resolves** to `owasp-top-10` — and so do `"OWASP Top 10"`, `"OWASP top-10"`
      and `"owasp top 10"`; the test asserts each spelling →
      `test_owasp_top_10_resolves_in_every_spelling`; the container probe printed
      `'OWASP Top 10' -> owasp-top-10 (normalised)` for all four (plus the `OWASP` / `OWASP Top Ten`
      aliases)
- [x] **the narrow fold is untouched**: `c++` → `cpp`, `s3` → `s3`, `ec2` → `ec2`, `k8s` →
      `kubernetes`, `oauth2` → `oauth2`, `python 3.11` → `python`, `postgresql 16` → `postgresql` →
      `test_the_version_fold_stays_narrow`, `test_the_dotted_version_folds` and the manager's
      name-plus-version sweep all still pass; the probe printed the same seven
- [x] **a canonical name and its spaced spelling fold to the same key** — a test asserts it for
      `owasp-top-10` and for at least three other hyphenated names the catalogue has →
      `test_a_hyphenated_canonical_and_its_spaced_spelling_share_one_key`:
      `owasp-top-10`, `route-53`, `sql-server`, `amazon-web-services`, `ci-cd` (key equality, and
      each spaced/upper spelling canonicalises to its skill)
- [x] the dataset's labels are **updated**: `pair-04-duplicate-requirement` no longer expects
      `["coverage"]`, and a new pair (or an existing one) covers the repeated requirement with the
      score the scorer produces → pair-04's `expected_failed_checks` is `[]` (the existing pair the
      brief allows, so `baseline.json` stays untouched); its score 100.0 is the scorer's, and the
      denominator's effect on the score is pinned by the unit test above (2/3 coverage)
- [x] `docs/EVAL.md`'s **"Known product defects"** section is updated — the two entries are gone
      (or say they are fixed), and the **limits** section still says the fixtures are hand-authored
      → §6 is now "Defects the dataset found (fixed in T-043b)", describing both fixes and the cost
      of the wider fold; §9 still says the fixtures are written by hand
- [x] the end-to-end check: `docker compose exec -T ai pytest -q tests/golden` prints the six
      `1.000` lines and `verdict: PASS`, with no key in the environment → run in the ai container;
      the local `.env` carries a key, so the count run was made with every provider key blanked

## Files you may touch

- `apps/ai/app/evaluation/checks.py` (the coverage check)
- `apps/ai/app/matching/canonicalise.py` (the fold)
- `apps/ai/tests/golden/**` (the labels, and a pair for the repeated requirement)
- `apps/ai/tests/evaluation/**`, `apps/ai/tests/matching/**` (the tests)
- `docs/EVAL.md` (the known defects and the limits)

## Do not touch

- `apps/ai/app/scoring/**` — **the scorer is right**: the denominator counts the JD's own
  repetition. The check is what is wrong.
- `apps/ai/app/catalog/data.py` — **the catalogue is right**: `owasp-top-10` is a real skill with a
  real alias. The canonicaliser is what cannot see the spaced spelling.
- `apps/ai/tests/golden/baseline.json` — **the baseline does not move**. If a metric drops, the fix
  is wrong.
- `apps/ai/app/chains/**` — the chains need a key; the gate replays their outputs.
- The pinned dependency versions.

## Notes / gotchas

- **The badge is the product.** A `low_confidence` badge on a good report is worse than no badge:
  it teaches the user to ignore it. That is the whole argument for fixing the coverage check.
- **The dataset is the spec, and it changes with the fix.** A defect that is recorded as a
  "known failure" and then fixed would make the gate **red** until the label is updated. Update the
  label in the same change.
- **Fix the fold, not the catalogue.** Adding an alias for "OWASP Top 10" would paper over the
  general problem: any hyphenated canonical with a number in it (`s3` is fine, `owasp-top-10` is
  not) can be spelled with spaces and would not resolve. The general fix is the fold agreeing with
  itself.
- **The narrow fold is a promise.** `c++`, `s3`, `ec2`, `k8s`, `oauth2` are not "name + version".
  T-031's rework moved the fold onto the raw text to make `python 3.11` work; the fix here must
  not undo that.
- **Do not lower the baseline.** The gate compares `measured < floor`; lowering the floor is the
  failure mode `docs/EVAL.md` warns about. The metrics must stay at 1.000 because the *labels*
  move, not the numbers.

## Research notes

- **Found by the golden dataset on 2026-11-16**, during T-043. The worker recorded both defects in
  the dataset and reported them rather than fixing them (the gate measures the product; it does not
  change it).
- **The manager verified both by hand**: the repeated requirement → `requirement_count = 2` and the
  check says `coverage`; and `"OWASP Top 10"` → **unmapped**, while `"OWASP"` and `"OWASP Top Ten"`
  resolve to `owasp-top-10`.
- **The fold's history:** T-031's rework changed `_key()` from `fold_version(normalise(text))` to
  `normalise(fold_version(text))` so that `python 3.11` folds to `python` — the version must be
  removed **before** the punctuation is flattened. The side effect is that a hyphenated canonical
  never folds (no space before its number) while the same thing spelled with spaces does.

## Work log

- 2026-11-16 s-20261116-1001: claimed. Fixed the coverage check (rows, not sets) and the version
  fold (a hyphen is a separator), updated the pair-04 label, added four tests and rewrote EVAL §6.
  Verified: 32 targeted tests, 15 golden tests, 281 ai tests, ruff clean; baseline untouched.

## Report

### 2026-11-16 · worker s-20261116-1001

- **changed**
  - `apps/ai/app/evaluation/checks.py` — `_coverage` now compares **rows**: the bucket sets against
    the table *and* the per-bucket row counts, then the partition against `requirement_count`. A
    repeated requirement is one entry per mention, as the scorer's denominator already assumes.
  - `apps/ai/app/matching/canonicalise.py` — `_TRAILING_VERSION` is `r"[\s-]+v?\d+(?:\.\d+)*$"`, so a
    hyphen before the trailing number is a separator too; a canonical and its spaced spelling fold
    to one key. Docstrings for `fold_version` / `_key` explain why and what it costs.
  - `apps/ai/tests/evaluation/test_checks.py` — two tests: a repeated requirement passes `coverage`
    with the scorer still counting three required rows (2 matched), and a dropped row still fails.
  - `apps/ai/tests/matching/test_canonicalise.py` — two tests: the four `OWASP Top 10` spellings
    resolve (plus the two alias spellings), and five hyphenated canonicals fold to the same key as
    their spaced spelling.
  - `apps/ai/tests/golden/dataset/pair-04-duplicate-requirement.json` —
    `expected_failed_checks: ["coverage"]` → `[]`. The dataset is the record; the label moved with
    the fix.
  - `docs/EVAL.md` §6 — "Defects the dataset found (fixed in T-043b)", both entries, what changed,
    and the cost of the wider fold. §9 still says the fixtures are hand-authored.
  - `docs/tasks/README.md` + this file — the row, the work log, this report.
  - **`apps/ai/tests/golden/baseline.json` is untouched** (not in the diff): the labels moved, the
    six metrics did not.

- **verified** (real output, in order)
  - `docker compose exec -T ai pytest -q tests/evaluation/test_checks.py tests/matching/test_canonicalise.py`
    → **`32 passed in 1.07s`**.
  - `docker compose exec -T ai pytest -q tests/golden` → **`15 passed`**, and the summary prints:
    ```
    dataset: 22 pair(s), reference year 2026, baseline golden-v1
    match_recall          = 1.000  (baseline 1.000)
    match_precision       = 1.000  (baseline 1.000)
    citation_correctness  = 1.000  (baseline 1.000)
    label_agreement       = 1.000  (baseline 1.000)
    checks_agreement      = 1.000  (baseline 1.000)
    score_stability       = 1.000  (baseline 1.000)
    verdict: PASS (no metric below its baseline)
    ```
    and the pair-04 line changed from `checks ['coverage']` to **`checks pass`**.
  - `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai pytest -q`
    → **`281 passed, 8 skipped in 36.31s`** (277 before, +4 new tests; the 8 skips are the live
    provider tests).
  - `docker compose exec -T ai ruff check .` → `All checks passed!` ·
    `ruff format --check .` → `128 files already formatted`.
  - **an independent probe inside the container** (not the tests), for the report's own evidence:
    ```
    'OWASP Top 10'         -> owasp-top-10 (normalised)
    'OWASP top-10'         -> owasp-top-10 (normalised)
    'owasp top 10'         -> owasp-top-10 (normalised)
    'owasp-top-10'         -> owasp-top-10 (exact)
    'OWASP'                -> owasp-top-10 (alias)
    'OWASP Top Ten'        -> owasp-top-10 (alias)
    keys: owasp top == owasp top True
    'c++' -> cpp   's3' -> s3   'ec2' -> ec2   'k8s' -> kubernetes   'oauth2' -> oauth2
    'python 3.11' -> python   'postgresql 16' -> postgresql
    requirement_count: 2 matched rows: 2
    ```
  - the whole ai suite also ran with the **provider keys blanked** (the local `.env` carries a
    key), which is the "no API key" proof above.

- **issues**
  - **The fix's one real cost, recorded rather than hidden:** the wider fold also strips a trailing
    `-<number>` from a canonical whose number is *part of the name*. Only two catalogue rows change
    key — `owasp-top-10` → `owasp top` and `route-53` → `route` — and both still resolve (their keys
    and their own aliases meet). A future catalogue that gave two skills the same folded key is
    refused loudly by `CatalogueError` at build time, not silently mismatched. `EVAL.md` §6 says so.
  - **The dataset kept its 22 pairs.** The brief allowed "a new pair **or an existing one**";
    pair-04 already is the repeated-requirement pair (Python twice), and reusing it is what keeps
    `baseline.json` — which the brief puts out of bounds — untouched. The doubled denominator's
    effect on the **score** (rather than just on the check) is pinned by the new unit test: three
    required rows, two matched, `required_coverage == 2/3`, `evaluate == []`.
  - **`checks_failing` is still on the gate's surface flags** — pair-19 (`freshness`, a stale cert)
    and pair-20 (`catalogue`, a cert the catalogue does not carry) are *labelled* real failures, not
    defects. Both are correct behaviour and unchanged.
  - Nothing in `apps/ai/app/scoring/**` or `apps/ai/app/catalog/data.py` was touched, as the brief
    requires.

- **next:** **T-045** (prod overlay + migration release step + backup runbook) is the other task
  AGENTS.md §11 names; **T-044** (live search) is optional and needs a key; **T-046** ("New JD")
  remains for the report page.


## Blocker

## Manager diagnosis

## Manager review

### 2026-11-16 · manager s-20261116-1800 — T-043b verification (the two defects) — **accepted**

- verdict: **accepted** — both defects are fixed, the fix's cost is **exactly** what the worker said
  it was, and the baseline did not move.
- checked: both fixes reproduced by hand (before and after), the **regression risk the wider fold
  creates**, the gate, the baseline, the dataset's label, and the suites.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/golden` (no key) | **15 passed**, the six metrics still **1.000**, **verdict: PASS** |
| **the baseline did not move** | still `golden-v1`, 22 pairs, every metric 1.000 — **not in the diff** ✓ |
| **the dataset's label moved with the fix** | `pair-04-duplicate-requirement`: `expected_failed_checks` **["coverage"] → []** ✓ |
| **the ai suite (no key)** | **281 passed, 8 skipped** (277 before, +4 tests) |
| the api suite / ruff | **80 passed** · clean, 128 files |
| **defect 1, reproduced** | a repeated requirement: `requirement_count = 2` and the check now reports **no `coverage`** — the false badge is gone ✓ |
| **defect 1, still catches a real loss** | a row dropped from the report → the check **still fails** with `coverage` ✓ |
| **defect 2, reproduced** | `"OWASP Top 10"` → **`owasp-top-10`** ✓, and every spelling lands on the same key (`owasp top`) |
| **the narrow promises** | `c++ → cpp`, `s3 → s3`, `ec2 → ec2`, `k8s → kubernetes`, `oauth2 → oauth2`, `python 3.11 → python`, `postgresql 16 → postgresql`, `node 18 → nodejs` ✓ |
| **the fix's cost, measured** | **exactly two** canonicals change key — `owasp-top-10` ('owasp top 10' → 'owasp top') and `route-53` ('route 53' → 'route') — and **every canonical still resolves to itself** and **every alias still resolves to its own skill** ✓ |
| the catalogue still builds | the canonicaliser constructs over all **350 rows** with no collision — and a future collision is refused loudly by `CatalogueError` at build time, not silently mismatched ✓ |
| `docs/EVAL.md` | §6 is now **"Defects the dataset found (fixed in T-043b)"** — the record is kept, with the cost of the wider fold, and §9 still says the fixtures are hand-authored ✓ |
| **nothing out of scope was touched** | `apps/ai/app/scoring/**` and `apps/ai/app/catalog/data.py` are **not in the diff** ✓ |

**The manager's note on the dataset's size.** The brief allowed "a new pair **or an existing one**";
the worker reused **pair-04** (which already *is* the repeated-requirement pair) rather than adding a
twenty-third. That is the better choice: it keeps `baseline.json` — which the brief puts out of
bounds — untouched, and the doubled denominator's effect on the **score** (not just on the check) is
pinned by a new unit test: three required rows, two matched, `required_coverage == 2/3`,
`evaluate == []`.

**One thing worth keeping in view:** the gate's `checks_failing` surface flag still carries
**pair-19** (a stale cert) and **pair-20** (a cert the catalogue does not carry) — those are
*labelled real failures*, not defects. The gate is right to fail them, and the dataset says so.

**Accepted.** The two defects the dataset found are fixed, and the dataset's record of them is kept
as the argument for the gate.

