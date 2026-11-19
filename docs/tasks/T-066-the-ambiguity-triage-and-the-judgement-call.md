# T-066 · The ambiguity triage and the judgement call

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/chains/support.py, apps/ai/app/chains/profile.py, apps/ai/app/prompts/profile.py, apps/ai/app/schemas/profile.py, apps/ai/app/core/config.py, apps/ai/tests/chains/test_profile.py, apps/ai/tests/chains/test_evidence.py

## Goal

A deterministic scan reads a string, not a sentence. It cannot tell *"I built with Kubernetes"* from
*"I have **never** worked with Kubernetes"* from *"I attended a Kubernetes meetup"* from
*"React Native Studio (my employer)"*. **Negation is the one place a matcher is strictly worse than
a reader** — and it is a false *match*, which is as harmful as a false gap.

The fix is not to give the model the whole document back. It is to give it **only the spans that are
ambiguous**, with their sentences, and let it judge those.

"Good" means: the scan marks the spans a deterministic rule cannot decide, and one small model call
resolves exactly those.

## Context you need

- `apps/ai/app/chains/support.py` — `resolve_evidence`, `require_in_quote`, the tolerance passes.
- `apps/ai/app/chains/profile.py` — the chain's shape, its exclusion policy and its repair pass.
- `apps/ai/app/prompts/profile.py` — the versioned prompt (`p2`).
- `apps/ai/app/schemas/profile.py` — the structures the chain returns.
- `docs/tasks/T-047-the-chain-must-survive-a-real-resume.md` — the failure class this protects.

## Done when

- [ ] `docker compose exec ai pytest -q tests/chains` → all pass, plus the new cases
- [ ] The triage is **deterministic**: a span next to a negation pattern, inside a detected employer
      name, or beside a title-level word is marked ambiguous — and a test asserts each of the three
      triggers fires
- [ ] A CV saying *"I have never used Kubernetes"* does **not** produce a matched Kubernetes skill —
      the ambiguity call judges the span and the claim is excluded and **named** in `warnings`
- [ ] The judgement call is **small**: the prompt contains only the ambiguous spans and their
      surrounding sentences, and a test asserts the prompt is **far smaller** than the document
- [ ] A CV with **no** ambiguous spans makes **no** judgement call at all — asserted by counting the
      model calls
- [ ] The judgement's verdict is stored with the span, and the report renders the judgement (not just
      "matched" or "missing") — the report payload keeps its existing key set plus the new one, and
      `REPORT_KEYS` is updated with it
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/chains/support.py`, `profile.py`
- `apps/ai/app/prompts/profile.py`
- `apps/ai/app/schemas/profile.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/app/analysis/report.py` (the payload key and the copy for the judgement)
- `apps/ai/tests/chains/test_profile.py`, `tests/chains/test_evidence.py`
- new fixtures under `apps/ai/tests/chains/fixtures/`

## Do not touch

- `apps/ai/app/matching/**` — the buckets do not change
- `apps/ai/app/scoring/**` — the score does not change
- `apps/ai/app/services/pipeline.py` — the pipeline's call order is unchanged
- `apps/web/**` — the page does not render the judgement yet; that is a later task

## Notes / gotchas

- **The triage must be deterministic.** If the set of ambiguous spans depends on a model, the whole
  determinism of Q6 is lost. The triggers are patterns and lists, not judgements.
- **Negation patterns need a scope.** "not" appears in "notable", "not only" and "I am not sure".
  Match on phrase patterns near the span, not on bare substrings.
- **"Interested in", "familiar with", "planning to"** are weaker evidence than "built", "shipped",
  "maintained" — but they are not disqualifying. The judgement should return a **strength**, not a
  boolean, so the report can say "mentioned" versus "evidenced".
- **Keep the existing exclusion policy.** An ambiguous span the model cannot resolve is **excluded
  and named**, exactly as today — never guessed.
- The judgement call must record its own `llm_calls` row like every other model call, with its own
  step name, or `/ops` and the budget guard go blind to it.
- **Do not let the judgement call grow.** If the ambiguous set is large, the triage's triggers are
  too broad — tighten them, do not enlarge the prompt.

## Research notes

- `apps/ai/app/llm/pii.py` - the redaction that runs before any provider call. The judgement prompt
  contains document text and **must** go through it.
- `apps/ai/app/llm/caller.py::call_model` - the one path that writes the `llm_calls` row; use it.
- `docs/research/06-the-splitter-and-rag-recall.md` - why a reader beats a matcher for context, and
  why the retrieval path is parked. **Do not re-derive it.**
- **The scan's false-positive rate, measured (manager, 2026-11-19).** T-064's scan is faithful — every
  item's span is the document's own slice, character for character, and two runs are byte-identical —
  but it **over-fires on ordinary prose**, because a word-boundary rule cannot tell a technology from
  an English word. One paragraph of ordinary prose:

  ```
  Research and Development lead. I go to market and drive the go-to-market plan.
  Grade A in mathematics. Swift delivery is our thing; we react fast to change.
  Built on rails with a spring 2021 launch. Trust and safety reviews. Ruby on the team.
  Level B certification. C and D grades in school.
  ```

  produced **six** findings — `go`, `Swift`, `react`, `rails`, `Ruby`, `C` — every one of them a
  *correct span of a wrong thing*. The word-boundary rule stops `s3` inside `s3bucket` and `go`
  inside `going` ✓, but a whole English word that is also a catalogue name still fires. **These six
  are the triage's input**: the reconciliation must kill them, and the scan's output is the
  *candidate list*, never the verdict.

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
