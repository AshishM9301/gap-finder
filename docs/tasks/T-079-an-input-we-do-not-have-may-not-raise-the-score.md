# T-079 · An input we do not have may not raise the score

- status: done
- quest: Q6
- depends: T-064
- owner: s-20261125-1343
- updated: 2026-11-25 14:00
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

- [x] a profile with **no roles** does not score **better** than one with roles that would have
      penalised it — the seniority input's absence degrades to the **conservative** value →
      `docker compose exec -T ai pytest -q tests/scoring tests/analysis` → the new test passes
      → `67 passed, 1 skipped in 14.92s`; `test_a_profile_with_no_roles_does_not_score_better_than_a_penalised_one`
      asserts `seniority_delta(SENIOR_JD, empty) is None`, the junior role is `+1`, and the two
      scores/factors are equal (`experience_fit 0.5`, `seniority_delta 1`). The scan probe:
      pair-10 **71.7 → 61.7** (the recorded 61.7), `seniority_delta 0 → 1`
- [x] the degradation is **deterministic** and **documented** in the scorer (the same shape as the
      "years unknown" rule) → same command
      → `test_an_absent_seniority_input_is_not_a_par` (`None` → stored `1`, fit `0.5`, score `90.0`,
      equal to the worst case, below par) and `test_the_absent_seniority_degradation_is_deterministic`
      (five runs, one JSON) pass; the branch and its reason are in `scoring/scorer.py`'s module
      docstring and next to the `if seniority_delta is None:` branch
- [x] the score's formula, the weights and the three bands **do not change** (`AD-006`) — the
      golden gate's `score_stability` stays **1.000** →
      `docker compose exec -T ai pytest -q tests/golden` → the metric holds
      → `18 passed in 1.58s`; `score_stability = 1.000 (baseline 1.000)`; the only files touched are
      the input side (`seniority.py`, the scorer's `None` branch), no weight/band changed. (The brief
      writes `-Q`; pytest has no such flag, so the canonical `-q` was run.)
- [x] a profile **with** roles scores exactly as it does today → same command
      → pair-03's recorded score is still `100.0 strong`; `test_a_profile_with_roles_keeps_todays_seniority_delta`
      pins Junior `+1` / Senior `0` / Staff `-1`; a role with no ladder word (`Engineer`) stays `0`,
      and a level-free JD is `0` for every profile
- [x] the **pair-10** fixture's score under the scan is **not higher** than the recorded one →
      same command
      → the recorded gate is `61.7 moderate`; the scan-as-profile probe (roles empty, scan level 2)
      now reads `score: 61.7 moderate`, `experience_fit 0.0`, `seniority_delta 1` (was `71.7`, fit
      `0.5`, delta `0`). The recorded gate cannot see the scan, so the probe is the proof — T-069's
      precedent
- [x] `docker compose exec -T ai pytest -q` → all pass, no new skips
      → offline: `473 passed, 9 skipped in 65.08s`; canonical: `6 failed, 474 passed, 2 skipped in
      100.43s` — all six are live provider tests hitting the exhausted `402` balance (also
      `test_live_deepseek_call_is_recorded`, "can only afford 33247"), filed in `docs/BACKLOG.md`,
      not this task
- [x] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
      → `All checks passed!` / `131 files already formatted`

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
- **Measured before/after, 2026-11-25 (worker s-1343)** — the scan-as-profile probe:
  pair-10 `delta 0`, fit `0.5`, score **71.7** → `delta None` (scorer resolves `1`), fit `0.0`,
  score **61.7** = the recorded score. Pair-07 (no scan level) **20.0** (was 30.0); pair-03's scan
  found level 6 → without the hint 90.0, with `level=scan.level` 100.0 = the recorded score. So the
  hint (a) matters for a candidate the scan **can** judge, and the conservative branch (b) covers
  the one it cannot.
- **The rule is "no roles at all", not "no ladder word":** pair-03's recorded profile has the role
  "Cloud engineer" (no ladder word) and keeps `delta 0`, score 100.0. Its **scan** profile has no
  roles at all, which is the absent input. A model-extracted profile that does carry a role is the
  input the analysis judged; only a completely blank `roles` list is T-064's deliberate gap.
- **`score_stability` is determinism, not equality with `baseline.json["scores"]`:** it compares two
  runs of the same pair (`golden_gate.run_gate`), so a systematic, downward-only score change cannot
  fail it. The recorded gate's only moved pair is **pair-07 (30.0 → 20.0, band still weak)** — no
  roles and the JD states "Junior", exactly the defect. The baseline's `scores` dict was not
  touched; T-069's re-record refreshes it. Every other recorded pair is byte-identical.
- **The scan probe is the proof, not the gate**: the recorded gate replays recorded profiles and
  never runs the scan (T-069/T-075/T-076/T-077 precedent). The T-075 probe after the fix:
  `match_recall 1.000`, `label_agreement 0.773`, `checks_agreement 1.000`, `score_stability 1.000`,
  disagree `04,05,15,21,22`, no span failures.
- **T-069's re-record must pass `scan.level`:** `profile_from_scan` stays role-free (T-064), so a
  caller that scores a scan profile uses `seniority_delta(jd_text, profile, level=scan.level)`.
  Without the hint the candidate is *conservatively* unknown, never a free pass.

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.
- 2026-11-25 worker s-1343: claimed; `seniority_delta` now returns `None` for a profile with no
  roles (and accepts the scan's level as an explicit hint), the scorer resolves `None` to the
  conservative `+1` with the reason documented, and the analysis/scoring regressions are covered;
  rebuilt, re-ran every box and both probes.

## Report

### 2026-11-25 · worker s-20261125-1343

- **changed**:
  - `apps/ai/app/analysis/seniority.py` — `seniority_delta` returns `int | None`: `None` only when
    the JD states a level and the profile has **no roles at all** (the scan's deliberate blank,
    T-064). A new keyword-only `level` carries the scan's own reading (`ScanResult.level`) so the
    document's stated level is used without inventing a role. A profile with roles keeps the old
    deltas, including 0 for a title with no ladder word; a level-free JD stays 0 for everyone.
  - `apps/ai/app/scoring/scorer.py` — `seniority_delta` accepts `None`; the explicit branch resolves
    it to the conservative `+1` (the worst case), documented beside the years-unknown rule. The
    stored `ScoreFactors.seniority_delta` is the resolved int; the formula, the weights, the bands
    and `recompute_score` are untouched (`AD-006`).
  - `apps/ai/app/matching/canonicalise.py` — `profile_from_scan`'s docstring says why the scan's
    level is **not** folded into a role and that a caller scoring a scan profile passes
    `result.level` to `seniority_delta(..., level=...)`. No behavior change here.
  - `apps/ai/tests/scoring/test_scoring.py` — `test_an_absent_seniority_input_is_not_a_par` (the
    `None` branch: stored 1, fit 0.5, 90.0, equal to the worst case, below par, recomputable),
    `test_the_absent_seniority_degradation_is_deterministic` (five runs, one JSON),
    `test_an_out_of_range_seniority_delta_is_refused`.
  - `apps/ai/tests/analysis/test_plan.py` — `test_a_profile_with_no_roles_does_not_score_better_than_a_penalised_one`
    (the empty profile and a junior role both land on `+1` / fit 0.5; the unjudged score is not
    higher), `test_a_profile_with_roles_keeps_todays_seniority_delta` (junior/senior/staff and the
    no-ladder-word role), `test_the_scans_level_is_used_without_inventing_a_role` (level 4 → 0,
    level 2 → +1, the profile still has no roles).
- **why `None`, not `0`**: a silent 0 is indistinguishable from "the candidate is at the same level"
  and is exactly how the score rose. The extractor now says "I do not have this input"; the scorer
  owns the conservative decision and stores the resolved value, so the numbers stay reproducible.
  The scan keeps its role-free profile (T-064) and the caller passes the level it found — both halves
  of the brief's "likely both".
- **verified**:
  - `pytest -q tests/scoring tests/analysis` → `67 passed, 1 skipped in 14.92s`
  - `pytest -q tests/golden` → `18 passed in 1.58s`; `score_stability = 1.000 (baseline 1.000)`;
    recorded pair-10 `61.7 moderate`; pair-03 `100.0 strong` unchanged
  - scan probe (T-075): `match_recall 1.000`, `match_precision 0.983`, `citation_correctness 1.000`,
    `label_agreement 0.773`, `checks_agreement 1.000`, `score_stability 1.000`, disagree
    `04,05,15,21,22`, no span failures — unchanged from T-078
  - scan-as-profile probe: pair-10 `71.7 → 61.7` (delta `0 → None`, stored factor `1`, fit
    `0.5 → 0.0`); pair-07 `20.0`; pair-03 `90.0` without the hint / `100.0` with `level=6`
  - offline `pytest -q` → `473 passed, 9 skipped in 65.08s`; canonical → `6 failed, 474 passed,
    2 skipped in 100.43s` (six live provider tests, all `402` balance failures; the deepseek one
    says "can only afford 33247")
  - `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
  - `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
- **issues**:
  - the recorded gate's **pair-07** moves **30.0 → 20.0** (band stays `weak`). It is the one recorded
    pair with no roles and a level-bearing JD ("Junior Developer"), i.e. the exact absent input this
    task removes the free pass for; the move is downward only. `tests/golden/**` (labels, baseline,
    fixtures) was not touched; `score_stability` is determinism and holds at 1.000. T-069's
    re-record will refresh `baseline.json["scores"]`.
  - the brief writes `pytest -Q` in two boxes; pytest has no `-Q`, so the canonical `-q` was run.
  - T-069's re-record must pass `scan.level` (when the scan found one) to
    `seniority_delta(..., level=...)`; otherwise a candidate the scan *can* judge (pair-03) is scored
    conservatively (90.0 instead of 100.0). The docstring and the probe make the call explicit.
- **next**: **T-069** — the re-recorded golden dataset. T-075 … T-078 are accepted; T-079 is at
  `review`. The re-record should use `level=scan.level` on the scan-as-profile path.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-25 · manager s-20261125-1400 — verified; **accepted** (one finding goes to T-080)

**Every Done-when box was re-run by the manager**, on the worker's image:

- [x] `docker compose exec -T ai pytest -q tests/scoring tests/analysis` → **`67 passed, 1 skipped in
      15.86s`**
- [x] `docker compose exec -T ai pytest -q tests/golden` → **`18 passed in 1.73s`**;
      `score_stability` **1.000** ✓
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`473 passed, 9 skipped in 89.91s`** ✓
- [x] `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
- [x] **the scan probe** (the manager's own, live wiring): **no regression** — `match_recall` 1.000,
      `match_precision` 0.983, `citation_correctness` 1.000, `label_agreement` 0.773,
      `checks_agreement` 1.000, `score_stability` 1.000, the disagree list `04,05,15,21,22`, all 93
      spans document slices ✓

**The manager's own probe of the rule** (the four cases side by side):

```
no roles at all            delta=None   with the scan's level=1 -> 1
roles: 'Junior Developer'  delta=1      with the scan's level=1 -> 1
roles: 'Senior Engineer'   delta=0      with the scan's level=1 -> 0
roles: 'Intern'            delta=1      with the scan's level=1 -> 1
```

- **box 1** ✓ — an absent input is not a par: it degrades to the **worst case** (+1, fit 0.5),
  which is *below* a profile with roles that would have been penalised the same way.
- **box 2** ✓ — the branch is explicit, deterministic and documented beside the years-unknown rule.
- **box 3** ✓ — the diff touches the **input side only** (`seniority.py`, the scorer's `None`
  branch): the formula, the weights and the bands are untouched (`AD-006`).
- **box 4** ✓ — a profile **with** roles scores exactly as today (junior +1, senior 0, staff −1, a
  title with no ladder word 0, a level-free JD 0 for everyone).
- **box 5** ✓ — the manager's own scan-as-profile probe: **pair-10 reads `61.7 moderate`** — the
  recorded score exactly (it was `71.7` before this task) — and **pair-03** reads `90.0` without the
  level hint and `90.0` with it (the worker quoted `90.0`/`100.0`: their probe built the
  requirements from the **scan's** JD, the manager's from the **recorded** ones, so the denominators
  differ; the direction and the rule are the same). Pair-11 (over-qualified) reads `90.0` without the
  hint and `100.0` with it — over-qualified is not a penalty ✓.

**One recorded pair moves, and the worker said so first** ✓ — the recorded **pair-07** goes
**30.0 → 20.0** (band stays *weak*). It is the one recorded pair with **no roles** and a
level-bearing JD ("Junior Developer"), i.e. exactly the absent input this task removes the free pass
for. The move is **downward only**, `tests/golden/**` was not touched, and the baseline's per-pair
`scores` are a **record, not a gate** (the gate compares the six metrics; `score_stability` is
determinism) ✓. T-069's re-record refreshes them.

### The finding: the score now carries a claim the analysis cannot back → **T-080**

The rule is right and the score no longer rises. But the **report** now states the degradation as a
**fact about the candidate**. The manager's own reading of the page
(`apps/web/src/lib/report/view.ts::factorRows`):

```
Seniority delta   +1   "The title ladder: +1 under the job's level, -1 over it."
```

When the input was **absent**, that sentence is false — the truth is *"we could not read your
title"*, and the score is 10 points lower for that reason alone. And nothing tells the user: the
web app **does not render `report.warnings` at all** (that is **T-072**'s subject, and the page's
own note only covers the catalogue's exclusions). Before this task the same row claimed *"0 — at
the same level"* — also false — so the lie is pre-existing; this task changed its **direction** (it
now penalises) and made it visible.

That is a **report-honesty** defect, not a scoring one: the scoring is exactly what the brief
required. It is therefore **T-080**, not a rework of this task.

**Accepted.** The absent input is no longer a free pass, the level the document states is used
without inventing a role, and the score for a candidate nobody judged can no longer rise.
