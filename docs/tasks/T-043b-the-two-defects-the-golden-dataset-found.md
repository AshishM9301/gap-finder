# T-043b · The two defects the golden dataset found

- status: ready
- quest: Q4
- depends: T-043
- owner: -
- updated: 2026-11-16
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

- [ ] `docker compose exec -T ai pytest -q tests/golden` → all pass, and the six metrics are still
      **1.000** with `verdict: PASS` — **the baseline does not move** (a metric that drops is a
      regression, not a fix)
- [ ] `docker compose exec -T ai pytest -q` → all pass **with no API key** (the live provider tests
      skip), and the count is printed in the report
- [ ] `docker compose exec -T ai ruff check . && docker compose exec -T ai ruff format --check .` →
      clean
- [ ] **the coverage check no longer fails on a repeated requirement** — a test builds a match table
      with the same required skill twice and asserts the `coverage` check **passes**, while the
      scorer still counts it twice
- [ ] the coverage check **still fails** when a requirement is genuinely dropped — a test corrupts a
      table (a row removed) and asserts the check fails
- [ ] **"OWASP Top 10" resolves** to `owasp-top-10` — and so do `"OWASP Top 10"`, `"OWASP top-10"`
      and `"owasp top 10"`; the test asserts each spelling
- [ ] **the narrow fold is untouched**: `c++` → `cpp`, `s3` → `s3`, `ec2` → `ec2`, `k8s` →
      `kubernetes`, `oauth2` → `oauth2`, `python 3.11` → `python`, `postgresql 16` → `postgresql`
- [ ] **a canonical name and its spaced spelling fold to the same key** — a test asserts it for
      `owasp-top-10` and for at least three other hyphenated names the catalogue has
- [ ] the dataset's labels are **updated**: `pair-04-duplicate-requirement` no longer expects
      `["coverage"]`, and a new pair (or an existing one) covers the repeated requirement with the
      score the scorer produces
- [ ] `docs/EVAL.md`'s **"Known product defects"** section is updated — the two entries are gone
      (or say they are fixed), and the **limits** section still says the fixtures are hand-authored
- [ ] the end-to-end check: `docker compose exec -T ai pytest -q tests/golden` prints the six
      `1.000` lines and `verdict: PASS`, with no key in the environment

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

## Report

## Blocker

## Manager diagnosis

## Manager review
