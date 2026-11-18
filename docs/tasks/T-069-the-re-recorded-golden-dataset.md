# T-069 · The re-recorded golden dataset and the baseline

- status: ready
- quest: Q6
- depends: T-064, T-065, T-066, T-067, T-068
- owner: -
- updated: 2026-11-18
- files: apps/ai/tests/golden/dataset/, apps/ai/tests/golden/golden_gate.py, apps/ai/tests/golden/baseline.json, apps/ai/tests/golden/test_golden_gate.py, apps/ai/tests/golden/conftest.py, scripts/eval_runner.py, docs/EVAL.md

## Goal

The golden gate is the only automated defence this product has, and it is **blind** to everything
this quest changes: it replays the chains' **recorded output** as fixtures and never re-runs a chain.
A change to what the chains are fed — or to the extraction itself — is invisible to it.

The fix is **not** a rebuild. It is a **re-record**: the same 22 pairs, the same hand labels, the
same six metrics, the same CI job — with the extraction input replaced by the scan's output. The
baseline moves, and it moves as a **documented decision**.

"Good" means: the gate measures the new extraction, the baseline records why the numbers moved, and
the old fixtures remain as the contract test for the deterministic surface.

## Context you need

- `docs/EVAL.md` — **read all of it.** §5 is the rule this task exists to satisfy.
- `apps/ai/tests/golden/golden_gate.py` — `load_pair`, `run_pair`, `METRIC_NAMES`, the baseline floor.
- `apps/ai/tests/golden/test_golden_gate.py` — the dataset's own invariants, including `SAFE_PHRASES`
  and the "no personal data" scan.
- `apps/ai/tests/golden/baseline.json` — `golden-v1`, 22 pairs, all six metrics at 1.000.
- `scripts/eval_runner.py` — the human-readable runner.

## Done when

- [ ] `docker compose exec ai pytest -q tests/golden` → passes, and **the six metrics are printed** in
      the terminal summary
- [ ] Each of the 22 pairs has **two** fixture sets: the recorded chain output (kept, as the
      deterministic-surface contract) **and** the scan's output (new) — and the metrics are measured
      over the new one
- [ ] The hand labels are **unchanged** — the labels are the truth; the fixture is the extraction. A
      test asserts the labels did not move (diff them against the committed files)
- [ ] Every fixture still **resolves**: the loader validates each quote through
      `resolve_evidence`, `require_in_quote` and `require_number`, and refuses a fixture that could
      not have come out of the pipeline
- [ ] The baseline records the **new** numbers **and the reason** they moved — which metric, by how
      much, which pairs, and why the new behaviour is correct — and `docs/EVAL.md` says so in prose
- [ ] The gate still **fails** when a metric drops, when the dataset shrinks, and when the extraction
      is deliberately broken — all three proven by a deliberate break and a restore
- [ ] `python scripts/eval_runner.py --json` → the same numbers as the gate, exit 0
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/tests/golden/dataset/` (the pair files)
- `apps/ai/tests/golden/golden_gate.py`, `baseline.json`, `test_golden_gate.py`, `conftest.py`
- `scripts/eval_runner.py`
- `docs/EVAL.md`

## Do not touch

- `apps/ai/app/**` — **no product code changes in this task.** If the gate cannot pass without one,
  that is a blocker, not a licence to change the pipeline.
- `docs/PLAN.md` §5 — the formula is the contract; the gate reads it
- `apps/ai/tests/catalog/**`

## Notes / gotchas

- **Never lower a baseline to make a build green.** That is the failure mode this whole document
  exists to prevent. If a metric drops, find out which side is wrong and fix that side.
- **The labels are the truth; the fixture is the extraction.** The labels were written by hand from
  the two documents, independently of the fixture. If the new extraction disagrees with a label, one
  of them is wrong — decide which, and write down why.
- **The dataset holds no personal data**, and the tests enforce it: every capitalised two-word phrase
  must be on the `SAFE_PHRASES` allow-list, and there must be no `@` and no phone-like digit run. A new
  fixture with a new phrase needs a human check.
- **`expected_failed_checks` may legitimately move** when a defect is fixed — and that is a
  *deliberate* label change, in the same change, with the reason. `checks_agreement` fails until you
  do it; that is on purpose.
- **The reference year is pinned** in the baseline (`reference_year: 2026`) because the freshness
  check reads a year. Moving it is a deliberate baseline decision.
- If the pair count changes, `dataset_pairs` in `baseline.json` changes with it.

## Research notes

- `docs/EVAL.md` §2–§8 — the dataset's shape, the metrics, the baseline rules, and how to add a
  pair. **Do not re-derive any of it.**
- `docs/tasks/T-043-the-golden-dataset-and-ci.md` and `T-043b-…` — the two defects the gate found,
  and the shape of a baseline change that was accepted.

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
