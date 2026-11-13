# T-032 · The score: the formula, the factors, the bands

- status: ready
- quest: Q3
- depends: T-031
- owner: -
- updated: 2026-11-12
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

- [ ] `docker compose exec ai pytest -q tests/scoring` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] the score is computed from the **factors** by code, and a test recomputes it from the stored
      factors and asserts they agree (this is the gate's *arithmetic* check — write it once, here)
- [ ] the **same input produces the same score five times in a row** — byte for byte, not "nearly"
- [ ] the bands are exactly the documented thresholds: `strong` at ≥ 75 **and** no required gap
      **and** `cert_gate == 1`; `moderate` at ≥ 45; `weak` otherwise — each boundary tested
- [ ] the weights live in **one config file** and the file carries a **version**; the test asserts the
      weights match `docs/PLAN.md` §5 (so a drift between the doc and the code fails the build)
- [ ] the factors are **all** stored: `required_coverage`, `nice_to_have`, `experience_fit`,
      `cert_gate`, plus the two raw deltas (`experience_delta`, `seniority_delta`)
- [ ] **the edge cases do not crash and do not lie**: a JD with **no** required skills (coverage is
      1.0, not a division by zero), a JD with no nice-to-haves, no experience stated (the deltas are
      0), a candidate with **more** experience than required (the deltas are negative and the score
      is **not** penalised)
- [ ] `cert_gate` is a **hard gate**: one missing required certification takes it to 0.0 and therefore
      the band to `weak` — the test asserts it
- [ ] the score is **rounded once**, at the end, to 1 decimal — and the factors keep their full
      precision (a rounded factor would break the arithmetic check)
- [ ] **no model call happens** while scoring — a test asserts the `llm_calls` count does not change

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
