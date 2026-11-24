# T-079 · An input we do not have may not raise the score

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-24
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/analysis/seniority.py, apps/ai/app/scoring/scorer.py, apps/ai/tests/analysis/test_plan.py, apps/ai/tests/scoring/test_scoring.py

## Goal

The scan leaves the profile's **roles** empty on purpose (a rule cannot tell an employer from a
technology). But an empty input must not make the score **better**. Today it does: the seniority
read has nothing to compare, so the penalty vanishes and the score **rises**.

## Context you need

- **The pair**: **10** — the score moves **61.7 → 71.7** under the scan, because
  `seniority_delta` goes **1 → 0** and `experience_fit` **0.0 → 0.5**. The formula and the bands
  are unchanged (`AD-006`); the **input** is.
- **Why it matters**: the same false "you're ready" as T-077's certification, in the other factor.
  A candidate the analysis could not judge (no role, no level) gets **credit** for it.
- `apps/ai/app/analysis/seniority.py` has `level_for()` (the ladder) and the new `level_span()`
  (T-064); the **scan** found the level but the *profile* carries no role, so the scorer sees
  nothing.
- The scorer's factors are computed from what it is given (`apps/ai/app/scoring/scorer.py`); the
  `experience_fit` factor already has a documented degradation for "years unknown"
  (`years_required is None or years_evidence is None → experience_delta = 0.0`), which is the
  pattern to follow: **an absent input degrades to the conservative value, not to a free pass.**

## Done when

- [ ] a profile with **no roles** does not score **better** than one with roles that would have
      penalised it — the seniority input's absence degrades to the **conservative** value →
      `docker compose exec -T ai pytest -q tests/scoring tests/analysis` → the new test passes
- [ ] the degradation is **deterministic** and **documented** in the scorer (the same shape as the
      "years unknown" rule) → same command
- [ ] the score's formula, the weights and the three bands **do not change** (`AD-006`) — the
      golden gate's `score_stability` stays **1.000** →
      `docker compose exec -T ai pytest -Q tests/golden` → the metric holds
- [ ] a profile **with** roles scores exactly as it does today → same command
- [ ] the **pair-10** fixture's score under the scan is **not higher** than the recorded one →
      `docker compose exec -T ai pytest -Q tests/golden` → the pair stops moving up
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/scoring/scorer.py` (the degradation), `apps/ai/app/analysis/seniority.py`
- `apps/ai/app/matching/canonicalise.py` (if the scan can carry the level without inventing a role)
- `apps/ai/tests/scoring/test_scoring.py`, `apps/ai/tests/analysis/test_plan.py`

## Do not touch

- `apps/ai/app/scoring/weights.py` (or wherever the weights live) — the weights do not change.
- `apps/ai/app/evaluation/**` — the checks do not change.
- `apps/ai/tests/golden/**` — T-069's; no label or baseline moves here.
- The pinned dependency versions.

## Notes / gotchas

- **Follow the "years unknown" pattern**: `experience_delta = 0.0` when the years are unknown is
  already the documented conservative degradation. The seniority input needs the same treatment —
  and the *reason* must be recorded, because a silent zero is indistinguishable from "the candidate
  is at the same level".
- **Two ways out, and the manager has not chosen**: (a) the scan carries the **level** (it already
  finds it) so the scorer has an input; (b) the scorer degrades conservatively when the roles are
  empty. Either is acceptable; **(a) alone leaves a candidate unscored as "no penalty"** and (b)
  alone punishes a candidate the analysis could not judge — the honest answer is likely **both**:
  carry the level when the scan found one, and degrade conservatively when it did not.
- **The score must not move for the existing golden pairs** — `score_stability` is the gate's
  promise and it must hold.

## Research notes

- **Found by the worker and confirmed by the manager, 2026-11-24** (T-069's blocker): *"the score
  moves where the extraction moves it: pair-10 61.7 -> 71.7 (`seniority_delta` 1 -> 0 and
  `experience_fit` 0.0 -> 0.5) because the scan leaves `roles` empty — by T-064's deliberate rule —
  so a two-year candidate stops being penalised against a six-year JD. The formula and the bands are
  unchanged (`AD-006`); the input is not."*

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.

## Report

## Blocker

## Manager diagnosis

## Manager review
