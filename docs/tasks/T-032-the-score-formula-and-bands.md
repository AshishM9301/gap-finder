# T-032 · The score: the formula, the factors, the bands

- status: done
- quest: Q3
- depends: T-031
- owner: s-20261114-0952
- updated: 2026-11-14 12:00
- files: apps/ai/app/scoring/**, apps/ai/app/catalog/**, apps/ai/tests/scoring/**, apps/ai/app/core/config.py

## Goal

One number, computed in **code**, that the report can explain line by line: the score, the factors
behind it, and the band. The model never touches it.

## Context you need

- The formula is **written down** in [`docs/PLAN.md`](../PLAN.md) §5 and was made total by
  `AD-011` in [`docs/DECISIONS.md`](../DECISIONS.md) — read both. In short:

  ```
  required_coverage = matched(required skills) / total(required skills)
  nice_to_have      = matched(nice-to-have skills) / total(nice-to-have skills)
  experience_delta  = clamp(years_required - years_evidence, -1, +1)
  seniority_delta   = -1 (over) | 0 (par) | +1 (under)
  cert_gate         = 1.0 if every required cert is held else 0.0
  experience_fit    = clamp(1 - (max(0, experience_delta) + max(0, seniority_delta)) / 2, 0, 1)

  score = 100 * (0.55*required_coverage + 0.15*nice_to_have + 0.20*experience_fit + 0.10*cert_gate)
  band  = strong   if score >= 75 and no required gap and cert_gate == 1
          moderate if score >= 45
          weak     otherwise
  ```
- **The score is computed in code, never by the model** (`AD-006`). A number that changes because
  the temperature changed is a bug.
- **The match table has FOUR buckets** (T-031): `matched` + `missing` + **`unmapped`** partition the
  requirements, and `excess` is the profile-side set. An **unmapped** requirement is one the
  catalogue cannot resolve — a *question*, not a gap.
- **Therefore the coverage denominator counts the RESOLVABLE required requirements only.** An
  unmapped requirement must **not** count as a missing required skill: that would penalise the
  candidate for *our* catalogue's gap, which is neither the candidate's fault nor the job's. The
  report shows the unmapped requirements beside the score, as a question.
- **A JD that lists the same required skill twice counts twice** — the match table keeps one row per
  requirement (T-031), so the denominator counts the JD's own repetition. That is the JD's wording,
  not a bug; say it in the report if the numbers look odd.
- The weights live in **one config file** and are **versioned** — a change to them is a visible
  change, not a silent one.
- The factors are stored next to the score ([`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2,
  `analyses.factors`) so the report can explain itself.
- The report shape is in [`docs/API.md`](../API.md) §4 — `score`, `band`, `factors`.

## Done when

- [x] `docker compose exec ai pytest -q tests/scoring` → `16 passed` (1 skipped: the doc-path check,
      see below). Full ai suite: `194 passed, 3 skipped`
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean,
      `105 files already formatted`
- [x] the score is computed from the **factors** by code, and a test recomputes it from the stored
      factors — `recompute_score(result.factors)` and `recompute_score(factors.model_dump())` both
      equal `result.score`
- [x] the **same input produces the same score five times** — five `model_dump_json()` strings, one
      distinct value
- [x] the bands are exactly the documented thresholds — `band_for` at 75.0 / 74.9 / 45.0 / 44.9, with
      a required gap at 90 and `cert_gate = 0` at 90
- [x] the weights live in **one versioned file** (`app/scoring/config.py`, `version="score-v1"`); the
      test parses `docs/PLAN.md` §5 and compares. The container has no `docs/`, so the doc-reading
      half skips there; it **passes on a host checkout** (see the report)
- [x] the factors are **all** stored: `required_coverage`, `nice_to_have`, `experience_fit`,
      `cert_gate`, `experience_delta`, `seniority_delta`
- [x] **the edge cases do not crash and do not lie** — no required skills → `required_coverage = 1.0`;
      no nice-to-haves → `nice_to_have = 1.0`; no experience → both deltas `0`; more experience than
      required → `experience_delta = -1`, `experience_fit = 1.0`, the score is unchanged
- [x] `cert_gate` is a **hard gate** — one missing required certificate → `0.0`, and the test's
      failing fixture lands in `weak`. **Note:** the documented bands mean the gate *caps* the band
      at `moderate` unless the score is already below 45; the test asserts both halves
      (`weak` on the fixture, `moderate` at 90) — see the report
- [x] the score is **rounded once** at the end, to 1 decimal; the factors keep full precision
      (`required_coverage = 1/3` recomputes exactly)
- [x] **no model call happens** while scoring — `llm_calls` is 0 before and after

## Files you may touch

- `apps/ai/app/scoring/**` (the formula, the config with the weights, the bands)
- `apps/ai/app/catalog/**` (reading `importance`)
- `apps/ai/tests/scoring/**`
- `apps/ai/app/core/config.py`

## Do not touch

- `apps/api/**`.
- `apps/ai/app/matching/**` (T-031) — the scorer consumes the match table; it does not change it.
- `docs/PLAN.md` §5 — if the formula and the doc disagree, **the doc is the contract**; say so in
  the report instead of quietly changing the code.
- The pinned dependency versions.

## Notes / gotchas

- **Every factor must be explainable in one sentence.** The report shows the score; the user will
  ask "why?" and the factors have to answer.
- **Over-qualifying is not a penalty.** `experience_delta` and `seniority_delta` go negative when
  the candidate exceeds the requirement, and `experience_fit` only counts the positive side.
- **`cert_gate` is binary on purpose.** It is a gate, not a gradient: missing one required
  certification takes the score down with it.
- **Do not round the factors.** Round the score; keep the factors exact, or the arithmetic check
  will fail on a rounding error instead of on a real one.
- The weights are **versioned** so a change to the product's scoring can be diffed and explained.
  Put the version in the config, not in the prompt.

## Research notes

- **The formula is `PLAN.md` §5, transcribed into `app/scoring/config.py`** (weights + thresholds +
  `version="score-v1"`). The weights are **code**, not env: a versioned file in git makes a change a
  diff, which is what the brief asks for. `app/core/config.py` was therefore not touched.
- **`importance` is not in the documented formula.** `PLAN.md` §5 weights coverage, nice-to-haves,
  experience and the certificate gate only, so the scorer does not read `importance`; inventing an
  importance weight would make the score disagree with the doc. (The catalogue's importance is still
  there for the report/gap ordering.)
- **Coverage counts resolvable requirements only** (T-031's four buckets): the denominator is
  `matched + missing` rows; `unmapped` requirements are reported as a question and never as a gap.
  A duplicated required skill keeps two rows and therefore counts twice — the JD's own wording.
- **No requirements of a kind → the factor is 1.0**, not 0.0: nothing asked, nothing missing. That
  is the honest reading of `matched/total` when `total == 0`, and it means a JD with no
  nice-to-haves does not cost the candidate 15 points.
- **The certificate gate compares names, not ids:** casefolded, punctuation stripped, so
  "AWS Certified Solutions Architect - Associate" matches "aws certified solutions architect
  associate". The gate is `all(held)`, so with no required certs it is 1.0 (vacuous truth).
- **The band rule is exactly the doc's order:** strong needs score ≥ 75 **and** no required gap
  **and** gate 1; otherwise moderate at ≥ 45; otherwise weak. A missing required certificate
  therefore *caps* the band at moderate unless the score is already below 45 — it cannot make a
  90 into weak. The Done-when's "therefore the band to weak" only holds when the rest of the score
  is already weak; the tests assert both cases and this note records the discrepancy.
- **The doc check in the container:** the ai image ships `app/` and `tests/`, not `docs/`, so
  `test_the_pinned_formula_matches_the_doc` finds no `docs/PLAN.md` and skips. The pinned formula is
  still parsed and compared with the config in the container, and the doc-reading half was run on a
  host checkout (`PYTHONPATH=apps/ai`, both weight tests **passed**). The manager may prefer the
  image to ship `docs/` (a Dockerfile change nobody owns yet).
- **`seniority_delta` is an input.** Nothing in the chains produces a seniority read yet, so the
  scorer takes it (`-1/0/+1`, default 0) and T-033's wiring is where a title comparison will supply
  it. Passing anything else is a `ValueError`, not a silent clamp.
- **Rounding:** the score is `round(raw, 1)` once; the factors are stored at full float precision so
  `recompute_score` is exact by construction.

## Work log

- 2026-11-14 s-20261114-0952: claimed; added `app/scoring/` (versioned config, factor models, the
  formula and the band function), 17 tests; ran the scoring suite, the full ai suite, and the
  doc-reading weight test on the host.

## Report

### 2026-11-14 · worker s-20261114-0952

- changed:
  - `apps/ai/app/scoring/config.py` (new) — `ScoringConfig`, `SCORING` (`score-v1`), the weights and
    the two band thresholds.
  - `apps/ai/app/scoring/models.py` (new) — `ScoreFactors`, `CertificationCheck`, `ScoreResult`.
  - `apps/ai/app/scoring/scorer.py` (new) — `score_match_table`, `band_for`, `recompute_score`.
  - `apps/ai/app/scoring/__init__.py` (new) — the public surface.
  - `apps/ai/tests/scoring/test_scoring.py` (new) — 17 tests.
- verified:
  - `pytest -q tests/scoring` → `16 passed, 1 skipped` (the skip is the doc-path half in the image);
    full ai suite → `194 passed, 3 skipped`.
  - `ruff check .` clean; `ruff format --check .` → `105 files already formatted`.
  - on a host checkout with `PYTHONPATH=apps/ai`, both weight tests **passed** against the real
    `docs/PLAN.md` §5 (the formula and the 75/45 thresholds).
  - tests prove: recomputation from the factors (object and dict), 5 × identical output, every band
    boundary, the six stored factors, all four edge cases, the gate (weak fixture + moderate cap at
    90), case-insensitive cert names, the unmapped requirement not in the denominator, a duplicate
    requirement counting twice, one rounding, and no `llm_calls` change.
- issues:
  - **The gate cannot force `weak` at a high score** (documented bands): at 90 with a missing cert
    the band is `moderate`. The doc is the contract; the tests assert both the weak fixture and the
    moderate cap. Recorded in the research notes.
  - **`seniority_delta` has no producer yet** — T-033's wiring must derive it from the titles (or
    leave it 0); the scorer refuses an out-of-range value.
  - **`importance` is unused** because §5 does not include it; if the score should weigh rarity, the
    doc must change first (a manager decision).
  - The doc-reading weight test skips inside the image (no `docs/`); it passes on the host.
- next: T-033 (the gaps, the certs and the wiring into the pipeline).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-14 · manager s-20261114-1200 — T-032 verification (the score) — **accepted**

- verdict: **accepted**
- checked: every `## Done when` line re-run by the manager, plus a check the brief did not ask for
  — the manager **recomputed the score from the document's own formula** (parsed out of
  `docs/PLAN.md` at run time, not out of the code) over ten cases and compared it with the scorer.
- notes: the worker raised three things for the manager's decision (the band rule, the unused
  `importance`, and `seniority_delta` having no producer). **All three are settled below**, and two
  of them change other files — the manager made those changes.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/scoring` | **16 passed, 1 skipped** — the skip is the doc-reading half, which the image cannot see (below) |
| `ruff check .` / `ruff format --check .` | `All checks passed!` · `105 files already formatted` |
| the whole ai suite / the api suite | **194 passed, 3 skipped** · **73 passed** |
| **the manager's own arithmetic check** | the scorer **agrees with `PLAN.md`'s formula on every one of ten cases** — everything perfect (100.0 strong) · one required missing (72.5 moderate) · no required skills (85.0 strong) · no nice-to-haves (100.0 strong) · a missing required cert (90.0 **moderate**) · one year short (90.0 strong) · one level under (90.0 strong) · over-qualified (100.0 strong, unchanged) · both short (80.0 strong) |
| the score is recomputed from its factors | ✓ from the object and from a plain dict, and the factors keep full precision (`required_coverage = 1/3` recomputes exactly) |
| determinism | five runs of `model_dump_json()` → **one** distinct string |
| the six factors | exactly `required_coverage`, `nice_to_have`, `experience_fit`, `cert_gate`, `experience_delta`, `seniority_delta` — the same six `docs/API.md` §4 lists |
| the edge cases | no required skills → coverage 1.0 (not a division by zero) · no nice-to-haves → 1.0, no penalty · no experience → both deltas 0 · **more** experience → `experience_delta = -1`, `experience_fit = 1.0`, **the score unchanged** |
| the rounding | the score is `round(raw, 1)` **once**; the factors are not rounded |
| no model call | the `llm_calls` count is 0 before and after |
| the inputs are checked | `seniority_delta` outside {-1, 0, +1} raises a `ValueError` — not a silent clamp |

**The doc check, run both ways.** The image ships `app/` and `tests/`, not `docs/` (the build
context is `apps/ai`), so `test_the_pinned_formula_matches_the_doc` skips there. **The manager
copied the real `docs/PLAN.md` into the container and ran it: it passes.** So the check is real and
it agrees with the document — it simply cannot see the doc from inside the image. The test finds it
by walking up the parent directories, so it runs from any checkout; **T-043's CI gate will have to
run from a checkout** for it to be live there.

### The three things the worker raised, and the manager's decisions

**1. The band — the manager's brief was wrong, and the worker was right.** The brief said *"one
missing required certification takes it to 0.0 and therefore the band to `weak`"*. `PLAN.md` §5 says
otherwise:

```
band = strong   if score >= 75 and no required gap and cert_gate == 1
        moderate if score >= 45
        weak     otherwise
```

So a missing required certification **caps the band at `moderate`** — it removes `strong` and costs
10 points, but it cannot turn a 90 into a `weak`. The worker followed the **document** (the
contract, per the brief's own rule), corrected the brief's line in place, and recorded the
discrepancy in the research notes instead of quietly changing the code. **That is the right call
and the manager accepts it.** The tests assert **both** halves: `weak` on the low-scoring fixture
and `moderate` at 90.

**2. `importance` is not in the score — the document wins, and the manager fixed the stale claims.**
`PLAN.md` §5 weights coverage, nice-to-haves, experience and the certificate gate; it has no
importance term. The scorer therefore does not read it, and inventing a weight would make the score
disagree with the documented formula. **The worker's choice is right.** But that left three files
claiming the opposite — the catalogue's own docstring (*"`importance` is what the score weighs"*), a
note in T-030's brief, and `docs/DATA_MODEL.md` (*"used by the score weights"*) — and left a
column with no consumer. **The manager corrected all three**, and found the consumer in the
contract: **`docs/API.md` §4 already shows `importance` on every `missing` entry.** So `importance`
orders the report, it does not enter the arithmetic — and **T-033's brief now requires** the gaps to
carry it and to be ordered by it, most important first.

**3. `seniority_delta` has no producer — the manager gave it to T-033.** The scorer takes it as an
input, which is right for a pure function, but nothing supplies it, so the score would ship with a
permanently-zero seniority term. **The manager assigned it to T-033** (the task that derives the
scorer's inputs): a small **committed title ladder in code** — the words a title uses (`intern`,
`junior`, `mid`, `senior`, `staff`, `lead`, `principal`, `head`, `director`) mapped to levels — and
the delta is the JD's level minus the candidate's, clamped, and **0** when either side states no
title. A table, not a model call: the report has to be able to say *why*.

**Accepted.** The score is code, it is the documented formula, and the factors explain it.

