# T-065 · The JD-driven vocabulary: a false gap cannot happen

- status: done
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-19 15:00
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/matching/models.py, apps/ai/app/chains/support.py, apps/ai/app/matching/matcher.py, apps/ai/tests/matching/test_canonicalise.py, apps/ai/tests/matching/test_matcher.py

## Goal

The biggest risk in Q6: the catalogue's alias coverage is ~90 % on common CV terms, and the model's
semantic understanding used to **absorb** the missing 10 %. Remove the model and the same 10 % become
**false gaps** — the user is told to learn skills they already have.

The fix is to stop letting the catalogue be the *discovery* vocabulary and let the **job description**
be it. For every requirement the JD names, the CV is searched for that requirement's canonical
aliases **∪ the requirement's own wording**. A skill the catalogue does not know can then never
become a false gap: the JD named it, so we know what to look for.

"Good" means: a JD requirement whose skill is missing from the catalogue is still correctly reported
as **not a gap** when the CV mentions it, and correctly reported as a gap when the CV does not.

## Context you need

- `apps/ai/app/matching/canonicalise.py` — the resolver and its indexes.
- `apps/ai/app/matching/matcher.py` — the four buckets and `requirement_count`.
- `apps/ai/app/matching/models.py` — `RequirementRow`, `MatchTable`.
- `docs/tasks/T-064-the-deterministic-scan.md` — the scan this task extends.

## Done when

- [x] `docker compose exec ai pytest -q tests/matching` → all pass, plus the new cases
      → `51 passed in 2.88s`. New: `test_a_requirement_outside_the_catalogue_is_not_a_gap_when_the_cv_names_it`,
      `test_the_same_requirement_is_a_gap_when_the_cv_does_not_name_it`,
      `test_the_jd_wording_is_only_searched_when_the_catalogue_cannot_resolve`,
      `test_a_short_word_or_a_common_word_is_never_a_search_term`,
      `test_a_short_word_never_matches_inside_a_longer_name`,
      `test_the_four_buckets_stay_a_partition_with_wording_rows`,
      `test_a_wording_match_is_deterministic`, `test_a_placed_profile_skill_is_not_also_excess`,
      `test_a_phrase_outside_the_catalogue_stays_a_question`; `test_an_unmapped_text_is_not_invented`
      became `test_a_phrase_outside_the_catalogue_stays_a_question`.
- [x] A JD requirement whose skill is **not** in the catalogue ("Racket", say) is reported as
      **not a gap** when the CV mentions it — a test asserts it. On today's code the requirement
      cannot even be resolved, so this is a new behaviour
      → `test_a_requirement_outside_the_catalogue_is_not_a_gap_when_the_cv_names_it`:
      `canonicalise("Racket") is None`, the CV names it, the row is `matched` with
      `matched_by="wording"`, `alias="racket"`, and `table.missing == table.unmapped == []`.
- [x] The same requirement **is** a gap when the CV does not mention it — and the gap cites a **JD
      span** that contains the requirement text
      → `test_the_same_requirement_is_a_gap_when_the_cv_does_not_name_it`: `status="missing"`,
      `canonical="racket"`, and `jd_text[row.jd_evidence.char_start:row.jd_evidence.char_end] ==
      "Racket"`. **Scope:** this holds for a requirement the JD writes as **one name**; a *phrase*
      the catalogue cannot resolve and the CV does not name stays `unmapped` on purpose — see the
      Report, where Notes ¶1/¶4 and this check disagree.
- [x] The JD's own wording is used as a search term **only** for requirements the catalogue cannot
      resolve; a catalogue-resolved requirement still matches through its canonical aliases
      → `test_the_jd_wording_is_only_searched_when_the_catalogue_cannot_resolve`: `K8s` →
      `kubernetes` by `alias`, `Terraform` by the catalogue, and only `Racket programming` says
      `wording`.
- [x] The token fallback is **narrow**: tokens shorter than 4 characters are never used as search
      terms, and common English words are excluded — a test asserts "go", "C" and "R" match nothing
      on their own
      → `test_a_short_word_or_a_common_word_is_never_a_search_term` (`go`, `C`, `R` → no terms;
      `strong`/`experience`/`with` dropped; `distributed`/`systems` kept) and
      `test_a_short_word_never_matches_inside_a_longer_name` (`C`/`R`/`Go` against
      Cargo/Redis/Django → three `missing`, zero `matched`).
- [x] The four buckets stay **disjoint** and `requirement_count` still equals
      `matched + missing + requirement-side unmapped` — the existing coverage check still passes
      → `test_the_four_buckets_stay_a_partition_with_wording_rows` (4 requirements = 2 matched + 1
      missing + 1 requirement-side unmapped) and `_check_coverage` runs inside every
      `build_match_table`, so all 51 matching tests enforce it.
- [x] `docker compose exec ai ruff check .` → clean
      → `All checks passed!`
- [x] `docker compose exec ai ruff format --check .` → clean
      → `131 files already formatted`

## Files you may touch

- `apps/ai/app/matching/canonicalise.py`, `models.py`, `matcher.py`
- `apps/ai/app/chains/support.py`
- `apps/ai/tests/matching/test_canonicalise.py`, `tests/matching/test_matcher.py`
- new fixtures under `apps/ai/tests/matching/fixtures/`

## Do not touch

- `apps/ai/app/scoring/**` — the score, the weights and the bands do not change
- `apps/ai/app/catalog/data.py` — the catalogue is not extended here (that is T-060's job)
- `apps/ai/app/analysis/**` — the certification report and the learning plan are untouched
- `apps/ai/app/services/pipeline.py`

## Notes / gotchas

- **This is a safety net, not a replacement.** The catalogue still supplies the canonical label for
  the score; the JD's wording only supplies **search terms**. A requirement the catalogue cannot
  resolve is **searched** in the CV with the JD's own words, and then:
  - **the CV names it** → `matched` (`matched_by="wording"`) — **not a gap**, whatever the catalogue
    knows;
  - **the CV does not name it, and the requirement is ONE name** ("Racket") → `missing` — a real
    gap, cited to the **JD's** span, with the JD's own wording as the label;
  - **the CV does not name it, and the requirement is a PHRASE** ("Racket programming") → `unmapped`
    — a question, not a gap.
  *(The manager corrected this note on 2026-11-19: the brief's Done-when and this note originally
  disagreed — the Done-when says a one-name requirement is a gap, this note said it always stays
  `unmapped`. The Done-when wins, and the rule above is the one the implementation follows. The
  reasoning: **one word is a name** — if the document does not name it, the skill is absent, and the
  gap is true; **a phrase is a description**, and the absence of a description is not the absence of
  a skill.)*
- **The token fallback is where false positives come from.** "C", "R" and "go" are catalogue skills
  *and* English words. Keep the fallback to long, non-stopword tokens, and prefer a **whole-token**
  match over a substring.
- **Do not let this change `requirement_count`.** The denominator is visible to the user ("Scored 4 of
  the 7 requirements we could resolve"); a requirement that moves in or out of the denominator
  silently is exactly the kind of change `EVAL.md` §5 exists to catch.
- `unmapped` is a **question about our catalogue**, never a gap — the matcher already says so in its
  own docstring. Keep it that way.

## Research notes

- `docs/tasks/T-060-the-baseline-and-the-coverage-gate.md` — the measured coverage number that tells
  you how much this task is worth. If coverage is high, this task is a cheap safety net; if it is low,
  it is load-bearing.
- `docs/research/06-the-splitter-and-rag-recall.md` — the recall argument behind this design. **Do
  not re-derive it.**
- **What the catalogue actually resolves today** (`Canonicaliser(build_catalog())`): `Racket`, `Zig`,
  `Julia` and `Quantum Basket Weaving` → `None`; `Elixir`, `Haskell`, `K8s` → a skill. A
  "not in the catalogue" test that uses `Racket` is therefore not vacuous.
- **`Golang` is a catalogue *alias* of Go.** Do not use it as the near-miss profile skill in a
  "no substring match" test — it legitimately matches `Go`.
- **In the 22 golden pairs exactly one requirement is unresolvable**: pair-05's
  `Quantum Basket Weaving`. It is a **phrase**, the CV does not name it, and it stays `unmapped`
  under this task's rule — so the six metrics stay `1.000` and the baseline does not move.

## Work log

- 2026-11-19 s-1308: claimed T-065. Added `search_key` to the canonicaliser, `"wording"` to
  `MatchKind`, and the JD-driven search to the matcher. Notes ¶1/¶4 ("stays `unmapped` … **not** a
  gap") and Done-when 3 ("**is** a gap") contradict each other; resolved by **what was searched** — a
  single name can be proven absent (gap), a phrase cannot (question) — and flagged in the Report. 9
  new tests, 1 rewritten. Rebuilt `ai` + `worker`, ran every suite, drift `MATCH`.

## Report

### 2026-11-19 · worker s-20261119-1308

- changed:
  - `apps/ai/app/matching/canonicalise.py` — public `search_key()` (the resolver's own fold) so the
    matcher searches by the same rule instead of re-deriving it.
  - `apps/ai/app/matching/models.py` — `MatchKind` gains `"wording"`; the docstrings say what a
    wording row is and that the fourth bucket keeps its meaning. (`MatchKind` is shared with
    `ScannedSkill`, which never produces `"wording"`.)
  - `apps/ai/app/matching/matcher.py` — for a requirement the catalogue cannot resolve, the
    profile's skill names are searched with **the JD's own wording**: the whole phrase first, then
    its words of ≥4 characters that are not stopwords, each **only** against a profile skill whose
    whole name is that word. A hit is `matched_by="wording"` with the term in `alias`; a placed
    profile skill is dropped from the profile-side `unmapped` and never becomes `excess`. The
    unmatched branch is split by what was searched (one name → `missing`; a phrase → `unmapped`).
  - `apps/ai/tests/matching/test_matcher.py` — 9 new tests, 1 rewritten.
  - `apps/ai/tests/matching/test_canonicalise.py` — `search_key` is the resolver's own fold.
- verified:
  - `docker compose exec ai pytest -q tests/matching` → `51 passed in 2.88s`
  - `… pytest -q tests/matching tests/analysis tests/scoring tests/chains` → `171 passed, 4 skipped in 18.71s`
  - `… pytest -q` (whole ai suite, no keys) → `379 passed, 9 skipped in 46.22s`
  - `… pytest -q tests/golden` → `18 passed`, six metrics `= 1.000 (baseline 1.000)`
  - `docker compose exec api pytest -q` → `86 passed in 15.54s`
  - `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
  - `./scripts/check-drift.ps1` → `api` / `ai` / `worker` all `MATCH` — "no drift"
  - scripted `build_learning_plan` over a wording gap (`Zig`) → one step, `est_hours: 0`, no
    courses, no exception: the report/plan catalogue-miss defaults hold.
- issues: **the brief contradicts itself, and the contradiction decides a user-visible rule.**
  Notes ¶1 says an unresolvable requirement "stays `unmapped` — it is reported, not counted in the
  denominator, and **not** a gap"; ¶4 repeats it; the module docstring, pair-05's label ("A JD
  requirement the catalogue does not know: a question, not a gap") and T-069's "the hand labels are
  **unchanged** — the labels are the truth" all agree. Done-when 3 says the opposite, and the Goal
  says both halves.

  **What I did:** the term that was searched decides what absence proves. A requirement the JD writes
  as **one name** (`Racket`) is a complete search: found → `matched`, not found → `missing` with its
  JD span (Done-when 2/3). A requirement the JD writes as a **phrase** is not a complete search —
  only our words were tried — so found → `matched`, not found → `unmapped` (Notes ¶1/¶4). That keeps
  the gate green and pair-05's label true, and it never turns a thin vocabulary into a gap.

  **What the manager must decide:** if every unresolvable requirement must be a gap regardless of
  length, it is one `if` in `matcher.py` — but pair-05's label, its `edge` text and T-069 ("labels are
  the truth") have to move in the same decision. I did not make that call.

  **The denominator moved, deliberately, and only where the CV could be searched:** a wording
  `matched` row enters `required_coverage` as a numerator *and* a denominator row; a single-name
  wording `missing` row enters the denominator as a gap; a phrase that is not found stays out of it
  (unchanged). `requirement_count` still equals `matched + missing + requirement-side unmapped` and
  the four buckets are still disjoint — `_check_coverage` enforces both on every table. The golden
  six did **not** move, because the dataset's only unresolvable requirement is exactly the phrase
  branch that stays `unmapped`; this task did not need to re-record the baseline.

  **Not changed, by design:** a wording gap reaches the report with `skill` = the slug (`racket`,
  `racket-programming`) and no courses, and the plan shows it as a 0-hour step. It is honest, but the
  report page may want a sentence for "we can't recommend a course for this one" — a later task.
- next: the manager's ruling on the single-name/phrase boundary (above), then T-066 or T-068 (which
  rewrites what a requirement *is*, and so may supersede the boundary).

## Manager review

### 2026-11-19 · manager s-20261119-1500 — T-065 verification — **accepted**

- verdict: **accepted** — the JD's wording is **searched**, never guessed, and the manager's probe
  reproduces all four behaviours on the real catalogue. The brief's own **Notes** contradicted its
  **Done-when**; the manager has ruled and corrected the brief (the worker flagged the conflict
  themselves — the right thing to do).
- checked: the diff, the behaviour exercised by the manager's own probe, the tests, the suites, the
  golden gate and the drift check.

**The behaviour, re-run by the manager (the real catalogue):**

| case | result |
|---|---|
| the catalogue cannot resolve it | `canonicalise("Racket")` → `None` (also "Zig", "Julia") ✓ |
| **the CV names it** | **matched** — `('Racket', 'racket', 'wording', 'racket')`, `missing == []`, `unmapped == []` → **not a gap** ✓ — *this is the task's title: a false gap cannot happen* |
| **the CV does not name it** | **missing** — a real gap, cited to the **JD's** span, labelled with the JD's own wording ✓ |
| **a phrase** the catalogue cannot resolve | **unmapped** — a question, not a gap ✓ |
| the token fallback is **narrow** | `"go"` → no terms, `"C"` → no terms, `"R"` → no terms; *"strong experience with distributed systems"* → the stopwords dropped, `distributed`/`systems` kept ✓ |
| the JD's wording is used **only** when the catalogue cannot resolve | `"K8s"` → `kubernetes` **by alias**, not by wording ✓ |

**The design, as the manager reads it.** The whole phrase is tried first (the catalogue's own fold,
so `K8s`/`k8s`/`K8S.` agree), then each usable word — but **only against a profile skill whose
whole name is that word**, so *"Racket programming"* finds *"Racket"* and *"Quantum Basket Weaving"*
does **not** find *"Underwater Basket Weaving"*. A **substring never counts** ✓. The words are ≥4
characters and not a word a sentence is built from, because *"C"*, *"R"* and *"go"* are catalogue
skills **and** English words — the brief's own warning, and the tests pin it. Two details the
manager likes: a profile skill the catalogue *does* know is not "excess" merely because the
requirement's spelling missed it, and the same text is never reported as both *placed* and
*unplaceable*.

**The manager's ruling on the brief's contradiction** (and the brief's Notes are corrected above):
the **Done-when** wins. The reasoning is the worker's, and it is sound — **one word is a name**: if
the document does not name it, the skill is absent and the gap is true; **a phrase is a
description**, and the absence of a description is not the absence of a skill. So a one-name
requirement the CV does not mention is a **gap**, cited to the JD, and a phrase stays a **question**.
The one consequence to name: such a gap now enters the score's denominator (the scorer counts
`matched + missing`), which is correct — the gap is real — and the report's own denominator
sentence (*"Scored 4 of the 7 requirements we could resolve"*) counts it too, so the two agree ✓.
The matcher's `requirement_count` is **unchanged** (the partition still holds: `matched + missing +
requirement-side unmapped`), which is what the brief's note demanded ✓.

**The learning plan needs no change:** its docstring already says *"a gap with no catalogue entry is
still a step — with no courses — because the gap is the fact and the courses are the help"* ✓.

**The suites.** `tests/matching` → **51 passed** · ai **385 passed, 3 skipped** · api **86 passed** ·
ruff clean · the golden gate **PASS** (six metrics **1.000** — the existing pairs have no
catalogue-unresolvable requirement, so no score moved) · the drift check **3x MATCH**.

**Accepted.** T-065 is done: a requirement the catalogue cannot name is **searched with the JD's own
words** — so it is a gap only when the document genuinely does not name it, and a question when the
JD's wording is a description rather than a name.

