# T-067 · The flag reconciliation: two signals, one verdict

- status: review
- quest: Q6
- depends: T-068
- owner: s-20261122-1232
- updated: 2026-11-22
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

- [x] `docker compose exec ai pytest -q tests/chains tests/matching tests/analysis` → all pass, plus
      the new cases → `173 passed, 3 skipped in 18.44s`
- [x] The keyword scan fires on the obvious phrasings: a requirement under a "Nice to Have" heading
      or next to "preferred" is `required = false`, and one next to "must have" is `required = true` —
      tests assert both → `test_the_jd_wording_overrides_the_models_flag_both_ways`: Kafka ("a plus")
      → `False`, Docker (bare item under `NICE TO HAVE`) → `False`, Redis ("required") → `True`,
      Python (under `REQUIRED`) → `True`
- [x] When the model and the keyword scan **disagree**, the **keyword wins** and the report says so:
      the requirement carries a visible note naming the disagreement and the JD line that decided it →
      `flag_overridden|Kafka|<sentence>` is split out of `warnings` and lands on the Kafka entry as
      `flag_note`; the prefix never appears in `payload["warnings"]`
- [x] The requirement's **JD line** is stored with it, so the report can show the basis for the flag —
      the report's "Why?" block for a requirement can display it → every matched/missing entry now
      carries `jd_line` (the line bounds of the requirement's stored `jd_evidence` span) and
      `required`; **deviation**: derived at render time from the existing span because T-068's
      explicit line reference does not exist yet (see Report)
- [x] `required_coverage`'s denominator is **unchanged** in shape: `matched(required)` over
      `total(required)`, and the visible denominator ("Scored 4 of the 7 requirements we could
      resolve") still counts exactly the same requirements as before for an unchanged input →
      `test_the_flag_note_moves_no_requirement_in_or_out`: membership `{python, kafka}` unchanged,
      `required_total == 1`, `required_matched == 1`
- [x] `docker compose exec ai ruff check .` → clean → `All checks passed!`
- [x] `docker compose exec ai ruff format --check .` → clean → `131 files already formatted`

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

- 2026-11-22 s-20261122-1232: claimed. Added the flag-override contract to `matching/models.py`
  (`flag_override_warning` / `split_flag_overrides`), the deterministic keyword scan and the
  reconciliation to the JD chain, and `jd_line` / `required` / `flag_note` to the report entries.
  Rebuilt `ai` + `worker`, ran the suites, ruff and drift. T-068 (the explicit line reference) is
  still open, so the JD line is derived from the stored evidence span.

## Report

### 2026-11-22 · worker s-20261122-1232

- changed:
  - `apps/ai/app/matching/models.py` — the chain → report contract: `FLAG_OVERRIDE_PREFIX`,
    `flag_override_warning(...)` (a machine-readable `flag_overridden|<name>|<sentence>` entry whose
    sentence names the keyword and the section/line that decided it) and `split_flag_overrides(...)`
    (notes out, unparseable entries stay in `warnings`).
  - `apps/ai/app/chains/requirements.py` — the narrow keyword lists (`REQUIRED_FLAG_TERMS`,
    `PREFERRED_FLAG_TERMS`, longest-first, whole-term boundaries), `flag_signal(...)` (the
    requirement's own line first — nearest keyword to the span, ties to the earlier — then the
    containing section heading), and the reconciliation in `_attempt`: evidence resolves first, the
    keyword wins on disagreement, the note is emitted.
  - `apps/ai/app/analysis/report.py` — `jd_line(...)`; `build_report` splits the notes out of
    `warnings`, and each matched/missing entry carries `required`, `jd_line` and `flag_note`.
  - tests: both override directions, heading inheritance, line-beats-heading, no-keyword → the
    model stands, note transport/attachment, denominator membership unchanged, and the reconciled
    flag surviving the matcher with its span.
- verified:
  - `docker compose exec ai pytest -q tests/chains tests/matching tests/analysis` →
    `173 passed, 3 skipped in 18.44s`
  - full suite → `400 passed, 9 skipped in 44.76s`; golden `verdict: PASS (no metric below its
    baseline)`, all six metrics `1.000`
  - `docker compose exec ai ruff check .` → `All checks passed!`
  - `docker compose exec ai ruff format --check .` → `131 files already formatted`
  - `./scripts/check-drift.ps1` → `no drift: every service runs the repository's code.`
    (api / ai / worker MATCH)
- issues:
  - **T-068 dependency deviation.** The task's `depends:` is T-068 (the structured JD call that
    returns an explicit line reference), which is still `ready`. The stored per-requirement
    `evidence` span already locates the JD line, so `jd_line` is derived from it at render time;
    nothing is guessed, and when T-068 lands the derivation can read the stored reference instead.
  - **Scope: skills only.** The reconciliation covers `skills`; certification flags keep the
    model's verdict. A certification is not part of `required_coverage`, so the score is unaffected
    — a follow-up if the same treatment is wanted there.
  - **`docs/API.md` §4 is not updated.** The entry shape grew `required`, `jd_line` and `flag_note`
    on `matched` and `missing`; `REPORT_KEYS` (top level) is unchanged. `docs/API.md` is not in this
    task's file list — the manager should document the entry fields.
  - **The page does not render the note yet.** `apps/web/**` is explicitly out of scope; the
    payload carries everything the "Why?" block needs.
  - **Privacy:** the note and the JD line live only in `payload`. `write_analysis`'s diagnostic
    columns keep the skill names and the flags, never the document text (the existing column test
    still passes).
- next: T-068 (the structured JD call), then the web page renders `flag_note` / `jd_line`.
