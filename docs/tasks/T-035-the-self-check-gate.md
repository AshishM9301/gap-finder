# T-035 · The self-check gate: the checks, the critic, one repair pass, low confidence

- status: ready
- quest: Q3
- depends: T-026, T-033, T-034
- owner: -
- updated: 2026-11-12
- files: apps/ai/app/evaluation/**, apps/ai/app/analysis/**, apps/ai/tests/evaluation/**, apps/ai/app/llm/**

## Goal

Nothing reaches the user unverified. Six deterministic checks run on the report; a failed check
triggers **one** repair attempt; if it still fails, the report ships **anyway** — marked
`low_confidence: true` with the names of the failed checks. Never an infinite judge loop.

## Context you need

- The six checks are written down in [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) §7:
  **schema**, **evidence**, **coverage**, **arithmetic**, **catalogue**, **freshness**.
- **The coverage check is four buckets, not three** (T-031): the requirements partition into
  `matched` + `missing` + **`unmapped`**, and `excess` is the profile-side set. The check is
  therefore *"every requirement appears exactly once in matched ∪ missing ∪ unmapped"*, and the
  disjointness is over the **canonical** skills (a canonical is never both matched and missing).
  An unmapped requirement is a **question**, not a gap — it must not be counted as a missing skill
  anywhere, least of all in the score.
- The report is T-033's; the plan is T-034's; the score is T-032's; the matcher is T-031's.
- **The arithmetic check already exists** — T-032 wrote the "recompute the score from the stored
  factors" test. Reuse it; do not write a second version.
- The **critic** is optional and **advisory**: a different model from the generator, in the `judge`
  role (`model_for('judge')` — it falls back to the worker's fast model, which is a *different* model
  from the generator ✓). It may only **override** an `accept`, and only when a critic model is
  configured.
- The columns exist: `analyses.low_confidence` and `analyses.failed_checks`
  ([`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2).
- The rule: **one** repair pass, then ship with the doubt visible. The gate never blocks the user
  forever.

## Done when

- [ ] `docker compose exec ai pytest -q tests/evaluation` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] all **six** checks are implemented and each is tested by a report that violates **only** that
      one — the test names each check
- [ ] a **deliberately corrupted report** is rejected: a gap with no evidence, and a score that does
      not match its own factors — both are caught, by the *evidence* and the *arithmetic* check
- [ ] a failed check triggers **exactly one** repair attempt — a test counts the repair calls and
      asserts **one**, never two
- [ ] when the repair does not fix it, the report **still ships**: `low_confidence: true` and
      `failed_checks` naming the checks that failed
- [ ] when the repair **does** fix it, the report ships with `low_confidence: false` and no failed
      checks
- [ ] a **clean** report ships with `low_confidence: false` and **no** repair attempt at all
- [ ] the critic, when configured, may **override an accept** with a structured verdict; without a
      critic model, the deterministic checks alone decide
- [ ] the critic runs on a **different model** from the generator — a test asserts the two model
      names differ
- [ ] the gate never loops: a test runs the gate over a permanently broken report and asserts it
      finishes (bounded attempts, bounded time)
- [ ] the gate writes the failures into `analyses.failed_checks` and `analyses.low_confidence` — a
      test reads the row back
- [ ] the gate **never raises the report's content** into an error message or a log line — a test
      plants a marker and asserts it is absent
- [ ] the check names are **stable** (`schema`, `evidence`, `coverage`, `arithmetic`, `catalogue`,
      `freshness`) — they are what the report shows the user, so they are part of the contract

## Files you may touch

- `apps/ai/app/evaluation/**` (the checks, the repair loop, the critic)
- `apps/ai/app/analysis/**` (the report it verifies)
- `apps/ai/app/llm/**` (only the critic's wiring)
- `apps/ai/tests/evaluation/**`

## Do not touch

- `apps/api/**` — the api serves the report verbatim, including `low_confidence` and
  `failed_checks`.
- `apps/ai/app/scoring/**` (T-032) — the arithmetic check **reads** the scorer; it does not change
  it.
- `apps/ai/app/matching/**` (T-031), `apps/ai/app/catalog/**` (T-030).
- `docs/API.md` §4 — the contract is fixed.
- The pinned dependency versions.

## Notes / gotchas

- **A check must be cheap and deterministic.** The six checks are code over the report; only the
  critic talks to a model.
- **One repair pass, then ship.** The temptation is to loop until it passes; that is a hang with a
  bill attached. The design is: try to fix it once, then let the user see it with the doubt
  attached. **A low-confidence report is a good outcome** — it is honest, and the alternative is the
  user waiting forever.
- **The critic stays advisory until it is measured** — it has not been compared with human labels
  yet (that is the golden-eval work in Q4/T-043). So it must not be able to *break* a good report
  silently: an override is recorded with its rationale.
- **The freshness check** is the one people forget: a certification the report claims is held must
  carry a **date**; an undated one is stale. "A certification's status is undated or stale" fails.
- **`failed_checks` is user-facing.** The names are stable strings, and the report shows them.
- **The gate must not invent content to make a check pass.** A repair may re-derive the report; it
  may not fabricate the evidence.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
