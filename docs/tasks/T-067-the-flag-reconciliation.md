# T-067 · The flag reconciliation: two signals, one verdict

- status: done
- quest: Q6
- depends: T-068
- owner: -
- updated: 2026-11-24 19:00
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
      the new cases → `189 passed, 3 skipped in 18.07s`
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
      carries `jd_line` (the line bounds of the requirement's stored `evidence` span) and
      `required`; after T-068 the span **is** the line the model named, so the derivation is exact
      (the earlier "deviation" note is stale — the manager confirmed it)
- [x] `required_coverage`'s denominator is **unchanged** in shape: `matched(required)` over
      `total(required)`, and the visible denominator ("Scored 4 of the 7 requirements we could
      resolve") still counts exactly the same requirements as before for an unchanged input →
      `test_the_flag_note_moves_no_requirement_in_or_out`: membership `{python, kafka}` unchanged,
      `required_total == 1`, `required_matched == 1`
- [x] `docker compose exec ai ruff check .` → clean → `All checks passed!`
- [x] `docker compose exec ai ruff format --check .` → clean → `131 files already formatted`
- [x] **R1 — the heading fallback must not miss a heading the detector skipped.** A JD writing
      *"Nice to have:"* (mixed case, which T-062's detector does not accept) under *"Requirements:"*:
      the requirement under it is **not required** and the note names the wording (`'Nice to have'`);
      *"Must have:"* flips the other way; a heading with no flag wording **ends** the search (the
      model's verdict stands, no note); a long colon-ended prose line is not a heading →
      `test_a_mixed_case_nice_to_have_heading_overrides_the_model`,
      `test_a_mixed_case_must_have_heading_overrides_the_model`,
      `test_a_heading_without_a_flag_stops_the_inheritance`,
      `test_a_colon_ended_sentence_is_not_a_heading`,
      `test_a_label_like_line_is_short_and_ends_with_a_colon`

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
- 2026-11-24 s-20261124-1900: rework R1 — the heading fallback now takes the **nearest** context
  line, including a colon-ended, heading-shaped line the section detector skipped (T-062's case
  rule), and a heading with no keyword **ends** the search. Reproduced the defect first
  (`'Nice to have:'` → `required=True` from `'Requirements'`), then pinned it with five tests.
  Full suite, golden, ruff and drift green.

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

## Manager review (R1)

### 2026-11-24 · manager s-20261124-1900 — T-067 verification (R1) — **accepted**

- verdict: **accepted** — R1 is closed: the flag reads the **nearest** context line, including a
  colon-ended heading the detector skipped, and **doubtful context never overrides the model**.
- checked: the rework's diff, the behaviour on a second adversarial example (the manager's), the
  suites, the golden gate, the drift check, and an intermittent provider failure (diagnosed, not
  papered over).

**The defect, reproduced first by the manager, is gone.** Before the rework:

```
the sections found: 'Requirements' at 35, 'NICE TO HAVE' at 117   (the mixed-case one is missing)
Terraform (under 'Nice to have:') -> required=True  keyword='Requirements'  heading='Requirements'
```

After it:

```
Terraform  -> required=False keyword='Nice to have'  heading='Nice to have'
Rust       -> required=False keyword='NICE TO HAVE'  heading='NICE TO HAVE'
Curiosity  -> NO SIGNAL (the model's verdict stands)
weekly     -> NO SIGNAL (the model's verdict stands)
```

So a JD writing *"Nice to have:"* is read as the nice-to-have it is, and a colon-ended heading with
**no** flag wording (*"What you'll bring:"*, *"About the team:"*) **stops the inheritance** — the
model's verdict stands instead of being flipped by a borrowed "requirements".

**The nearest heading wins, including one the detector skipped.** `_nearest_heading` prefers the
**closest** preceding line, from the detector's sections *or* from a **label-like** line the detector
skipped (short, colon-ended, not a list item, no leading digit). That is exactly the shape the defect
needed: the detector's rule (*all caps or every word capitalised*) is unchanged, and the flag scan no
longer inherits a section the spellings it writes have no right to be read as. A **list item** ending
with a colon does not become a heading (the manager tested `- Python: the main language` — the real
`Requirements:` heading won, correctly).

**The suites (re-run by the manager):** `tests/chains tests/matching tests/analysis` → **187 passed** ·
ai **417 passed, 3 skipped** · api **86 passed** · ruff clean · the golden gate **PASS** (six metrics
**1.000**) · the drift check **3x MATCH**.

**An intermittent provider failure, diagnosed honestly.** Two of the manager's runs failed three
live tests with `RequirementsExtractionError: The requirements extraction call failed.` and the
ledger rows show `APIStatusError`, `input_tokens = output_tokens = 0`, latency ~0.5 s. The manager
then called the provider directly, on **both** roles:

```
probe            worker_fast  -> 'ok'
probe            worker       -> 'ok'
```

and the JD chain works on its own (all four of the manager's earlier p4 runs succeeded). It is an
**intermittent gateway error under parallel load**, not a logic defect in the branch. The chain's own
error policy is the right one for it (a bad turn gets one repair pass, then an exclusion or a fixed
sentence rather than a fabricated analysis) — and the manager has put the *kind* of error this raises
in the backlog, because it should not be allowed to become a failed analysis.

**Accepted.** T-067 is done: two signals, one verdict — the JD's own wording decides when it is
wrong, and a misread context never overrules it.


### 2026-11-24 · worker s-20261124-1900 — rework R1 (the heading fallback must not miss a heading)

**reproduced first** (the manager's defect, on the committed code):

```
'Nice to have:'  looks_like_heading -> False     # the spelling a JD writes
sections: [('Requirements', 0)]                  # the mixed-case heading is missing
Terraform (under 'Nice to have:') -> required=True keyword='Requirements' heading='Requirements'
```

**changed**

- `app/chains/requirements.py` — the heading fallback:
  - `_label_like(line)`: the shape a context line must have — short (≤ 60 chars, ≤ 6 words), one
    line, ending with a colon, not a bullet or a numbered item. **No case rule**, because the
    failure it prevents (a correct verdict flipped) is far worse than a missing label.
  - `_nearest_heading(full_text, line_start, sections)`: the **nearest** preceding heading, from
    the detector's sections *or* a label-like line it skipped. The nearest wins, so a
    *"Nice to have:"* shadows *"Requirements"*.
  - `flag_signal`: still the requirement's own line first; the heading fallback is now
    `_nearest_heading`, and a heading with no keyword returns **no signal** — inheritance stops at
    the nearest heading. The comment states the principle: the safety net must never be worse than
    the model it overrides; when the basis is doubtful the model's verdict stands and no note is
    emitted.
- `tests/chains/test_requirements.py` — five cases pin the shape and the behaviour:
  *"Nice to have:"* → not required, note names it; *"Must have:"* → required; a heading with no
  keyword (*"What you'll bring:"*) stops the inheritance and the model's `False` stands; a long
  colon-ended prose line is not a heading (its *"nice to have"* must not win); `_label_like`
  rejects bullets, numbered items and sentences.

**verified**

- Probe after the fix:
  `Terraform -> required=False keyword='Nice to have' heading='Nice to have'`;
  `Terraform under "What you'll bring:" -> None` (the model stands).
- `docker compose exec ai pytest -q tests/chains tests/matching tests/analysis` →
  `189 passed, 3 skipped in 18.07s`
- full ai suite → `416 passed, 9 skipped in 65.05s`; api → `86 passed in 17.23s`
- golden gate → `verdict: PASS (no metric below its baseline)` (`18 passed`)
- `docker compose exec ai ruff check .` → `All checks passed!`;
  `ruff format --check .` → `131 files already formatted`
- `./scripts/check-drift.ps1` → `api MATCH`, `ai MATCH`, `worker MATCH`, no drift

**issues**

- The scan is still local and lexical: a requirement's own line that names a flag in an unrelated
  clause wins on its own line (unchanged — it is the closest context).
- `docs/API.md` §4 still does not document the entry fields (`required`, `jd_line`, `flag_note`);
  not in this task's file list (noted in the first report).
- The page does not render the note yet (`apps/web/**` is out of scope).

**next**

- The manager's verification. Then T-074 (a requirement listed twice) and T-069 (the golden
  baseline) are the board's next ready tasks.

## Manager review

### 2026-11-24 · manager s-20261124-1830 — T-067 verification — **rework**

- verdict: **rework** — the reconciliation itself is right and well built, but the manager found a
  case where the **safety net is worse than the model it overrides**: a JD that writes
  *"Nice to have:"* gets the requirement read as **required**.
- checked: the diff, the reconciliation exercised by the manager's own probe, the note's split, the
  suites, the golden gate and the drift check.

**What is right and must not be undone:**

- **The keyword scan is narrow and whole-term**: *"must have"* before *"must"*, *"a plus"* before
  *"plus"*, word boundaries on both sides ✓; the manager's probe: Kafka (*"a plus"*) → **False**,
  Rust (*"must have"*) → **True** ✓.
- **The closest context wins**: the requirement's **own line** first, then the heading above it ✓
  (the manager's probe: a bare item under an all-caps heading inherits it ✓).
- **No keyword means the model's verdict stands** — `None`, never a guess ✓.
- **The keyword wins, and the disagreement is named**: `flag_overridden|<name>|<sentence>` is split
  out of `warnings` and lands on the requirement's entry as `flag_note`; the prefix never reaches the
  page's warning list ✓ (the manager's probe: the notes split correctly, including a sentence with a
  `|` in it, and nothing leaks into the page's list ✓).
- **Every matched/missing entry carries `required`, `jd_line` and `flag_note`**, so the page can
  show the basis for a flag ✓.
- **The denominator's membership does not move** — only a requirement's *weight* changes ✓.

**The defect the manager found.** The heading fallback reads the detector's **sections** (T-062's),
and the detector's heading test is `upper or _is_title_case(candidate)` — **all caps** or **every
word capitalised**:

```
'Requirements:'   looks_like_heading -> True
'Nice to Have:'   looks_like_heading -> True
'NICE TO HAVE:'   looks_like_heading -> True
'Nice to have:'   looks_like_heading -> False     <- the spelling a JD actually writes
```

So a JD that writes *"Nice to have:"* has **no section** there, and the requirement under it
inherits the **previous** heading:

```
the sections found: 'Requirements' at 35, 'NICE TO HAVE' at 117   (the mixed-case one is missing)
Terraform (under 'Nice to have:')  ->  required=True  keyword='Requirements'  heading='Requirements'
Rust     (under 'NICE TO HAVE:')  ->  required=False keyword='NICE TO HAVE'  heading='NICE TO HAVE'
```

**"Terraform" is reported as REQUIRED when the job description says it is a nice-to-have.** And it is
worse than a plain miss: the keyword **overrides the model**, and the model probably had it right —
so the safety net turns a correct verdict into a wrong one. A required flag moves the requirement into
the required denominator and puts a *"nice to have"* skill in the **Gaps** tab.

**The fix (one item): the flag's heading fallback must not miss a heading the detector skipped.**
Two acceptable shapes:
- the **flag scan** looks for the nearest preceding **label-like** line (short, ending with a colon)
  in addition to the detector's sections — local, and it leaves T-062's accepted detector alone; or
- the **detector** accepts a colon-ended line as a heading whatever its case (which also gives the
  *model* the section label, so its own flag gets better context) — but T-062's tests must then be
  updated with a reviewer's note.

Either way the test must pin the case: **a JD writing "Nice to have:" → the requirement under it is
not required**, and if the model is overridden, the note names *"nice to have"*.

**The principle to state in the code and the tests: the safety net must never be worse than the model
it overrides.** A misread context may not turn a correct verdict into a wrong one — when the
keyword scan and the model disagree and the scan's own basis is doubtful, the **model's** verdict
stands and the disagreement is **named**.

**The suites.** `tests/chains tests/matching tests/analysis` → **187 passed** · ai **417 passed,
3 skipped** · api **86 passed** · ruff clean · the golden gate **PASS** (six metrics **1.000**) · the
drift check **3x MATCH**.

**And the dependency deviation is now stale:** the brief derived the JD line from the requirement's
stored span *"because T-068's explicit line reference does not exist yet"* — **it exists now**
(T-068's `p4`), and after it the span **is** the line ✓, so the derivation is exact.

**Rework.** R1 (the heading fallback must not miss a heading) — everything else in the commit is
accepted and must not be undone.

