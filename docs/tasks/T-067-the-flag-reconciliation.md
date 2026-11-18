# T-067 · The flag reconciliation: two signals, one verdict

- status: ready
- quest: Q6
- depends: T-068
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/chains/requirements.py, apps/ai/app/matching/models.py, apps/ai/app/analysis/report.py, apps/ai/app/core/config.py, apps/ai/tests/chains/test_requirements.py, apps/ai/tests/matching/test_matcher.py, apps/ai/tests/analysis/test_report.py

## Goal

`required` decides **55 % of the score's weight**: a JD's required skills are the denominator of
`required_coverage`. Today one model reads the whole job description and infers the flag for each
requirement, sometimes without the relevant line in view.

Two independent signals are better than one opinion, and the disagreement is worth showing: the
model's verdict, and a **deterministic keyword scan of the requirement's own JD line** ("must have",
"required", "essential", "nice to have", "preferred", "bonus", "plus", "desirable").

"Good" means: the flag is reconciled **in code**, the disagreement is visible in the report, and the
keyword wins when the two differ.

## Context you need

- `apps/ai/app/chains/requirements.py` — the requirements chain and its `required` semantics.
- `apps/ai/app/matching/models.py` — `RequirementRow`, `MatchTable`.
- `apps/ai/app/scoring/scorer.py` — `required_coverage`, and the fact that an unmapped requirement is
  excluded from the denominator.
- `docs/tasks/T-068-one-structured-jd-call.md` — the call whose flags this task reconciles.

## Done when

- [ ] `docker compose exec ai pytest -q tests/chains tests/matching tests/analysis` → all pass, plus
      the new cases
- [ ] The keyword scan fires on the obvious phrasings: a requirement under a "Nice to Have" heading
      or next to "preferred" is `required = false`, and one next to "must have" is `required = true` —
      tests assert both
- [ ] When the model and the keyword scan **disagree**, the **keyword wins** and the report says so:
      the requirement carries a visible note naming the disagreement and the JD line that decided it
- [ ] The requirement's **JD line** is stored with it, so the report can show the basis for the flag —
      the report's "Why?" block for a requirement can display it
- [ ] `required_coverage`'s denominator is **unchanged** in shape: `matched(required)` over
      `total(required)`, and the visible denominator ("Scored 4 of the 7 requirements we could
      resolve") still counts exactly the same requirements as before for an unchanged input
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/chains/requirements.py`
- `apps/ai/app/matching/models.py`
- `apps/ai/app/analysis/report.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/tests/chains/test_requirements.py`, `tests/matching/test_matcher.py`,
  `apps/ai/tests/analysis/test_report.py`
- new fixtures under `apps/ai/tests/chains/fixtures/`

## Do not touch

- `apps/ai/app/scoring/**` — the formula, the weights and the bands are **not** this task's business
- `apps/ai/app/matching/matcher.py` — the buckets do not change
- `apps/web/**` — the page does not render the note yet

## Notes / gotchas

- **The keyword list is a safety net, not the truth.** It must be **narrow**: "required", "must",
  "must have", "essential", "minimum", "nice to have", "preferred", "bonus", "a plus", "desirable".
  "Strong" and "good" are not flags. When the keyword scan finds nothing, the **model's verdict
  stands** — the keyword only overrides on an explicit match.
- **The JD line matters more than the JD as a whole.** A requirement's flag is set by the wording
  *around it* ("3+ years of Python — required"). That is why T-068 returns a line reference for each
  requirement and this task reads that line.
- **Do not let the reconciliation change the denominator's membership.** A flag flip between
  required and nice-to-have changes the score — that is correct — but a requirement entering or
  leaving the *set* of requirements is not this task's business.
- The visible denominator is the product's honesty contract. If the reconciliation changes which
  requirements are counted, the page must say so.

## Research notes

- `apps/ai/app/scoring/config.py` — `SCORING` (`score-v1`), the versioned weights. **They do not
  change in this quest**, and `tests/scoring/test_scoring.py` parses the formula out of
  `docs/PLAN.md` §5 to refuse drift.
- `docs/EVAL.md` §5 — the baseline is a decision, not a number to bump. If this task moves a metric,
  say so in the report.

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
