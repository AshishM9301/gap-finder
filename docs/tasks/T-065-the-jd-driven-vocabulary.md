# T-065 · The JD-driven vocabulary: a false gap cannot happen

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-18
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

- [ ] `docker compose exec ai pytest -q tests/matching` → all pass, plus the new cases
- [ ] A JD requirement whose skill is **not** in the catalogue ("Racket", say) is reported as
      **not a gap** when the CV mentions it — a test asserts it. On today's code the requirement
      cannot even be resolved, so this is a new behaviour
- [ ] The same requirement **is** a gap when the CV does not mention it — and the gap cites a **JD
      span** that contains the requirement text
- [ ] The JD's own wording is used as a search term **only** for requirements the catalogue cannot
      resolve; a catalogue-resolved requirement still matches through its canonical aliases
- [ ] The token fallback is **narrow**: tokens shorter than 4 characters are never used as search
      terms, and common English words are excluded — a test asserts "go", "C" and "R" match nothing
      on their own
- [ ] The four buckets stay **disjoint** and `requirement_count` still equals
      `matched + missing + requirement-side unmapped` — the existing coverage check still passes
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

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
  resolve stays `unmapped` — it is reported, not counted in the denominator, and **not** a gap.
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

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
