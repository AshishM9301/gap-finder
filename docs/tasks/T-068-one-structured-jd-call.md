# T-068 · One structured JD call: the complete requirement list

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-18
- files: apps/ai/app/chains/requirements.py, apps/ai/app/prompts/requirements.py, apps/ai/app/schemas/requirements.py, apps/ai/app/chains/support.py, apps/ai/app/core/config.py, apps/ai/tests/chains/test_requirements.py, apps/ai/tests/chains/test_retry.py

## Goal

The JD side cannot be a scan: the job description is the only source of the requirements, and the
`required` flag must be **read from the JD's own wording**. So one model call stays. What changes is
what it is asked to do.

Today it reads the whole JD and returns every requirement **with a verbatim quote**, then the code
verifies the quote locates, contains the claim and states the number — and the copy-paste is the
expensive, failure-prone part.

The new call returns the **complete requirement list with a flag and a line reference** — **no
quotes**. The code then finds the spans. The model stops hunting for exact substrings; it does the
one thing it is good at, reading the JD's wording.

"Good" means: one call, a smaller prompt, a far smaller output, and **no model-copied text** anywhere
in the requirements path.

## Context you need

- `apps/ai/app/chains/requirements.py` — the chain today, its `required` semantics, its exclusions.
- `apps/ai/app/prompts/requirements.py` — the versioned prompt (`p2`) and what it says about keeping
  skill names as written.
- `apps/ai/app/schemas/requirements.py` — `LLMRequirements`, `Requirements`.
- `apps/ai/app/chains/support.py` — `resolve_evidence`, `require_in_quote`, `require_number`.
- `docs/tasks/T-047-the-chain-must-survive-a-real-resume.md` — why the prompt says what it says.

## Done when

- [ ] `docker compose exec ai pytest -q tests/chains` → all pass, plus the new cases
- [ ] The model output contains **no quote field** — a test asserts the structured output has no
      verbatim text in it
- [ ] Every requirement's span is found **by the code**, from the requirement's line reference plus the
      document's own text — and every returned span locates in `full_text`
- [ ] The requirement list is **complete**: every catalogue alias in the JD appears in the
      requirements, and a test asserts it (this is the same cross-check the profile side needs, and
      it is what catches a dropped requirement)
- [ ] The `required` flag still comes from the **JD's own wording**, and the prompt says so as
      explicitly as `p2` does today
- [ ] The output is **measurably smaller** than today: the task reports the token counts from
      `llm_calls` for the same JD, before and after
- [ ] The repair pass still works for a bad turn, and the strictness does not move on the retry
- [ ] `docker compose exec ai ruff check .` → clean
- [ ] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/chains/requirements.py`, `support.py`
- `apps/ai/app/prompts/requirements.py`
- `apps/ai/app/schemas/requirements.py`
- `apps/ai/app/core/config.py` (new settings only)
- `apps/ai/tests/chains/test_requirements.py`, `tests/chains/test_retry.py`
- new fixtures under `apps/ai/tests/chains/fixtures/`

## Do not touch

- `apps/ai/app/matching/**` — the buckets and the canonicalisation do not change
- `apps/ai/app/scoring/**` — the score does not change
- `apps/ai/app/chains/profile.py` — the CV side is T-064/T-066's business
- `apps/ai/app/services/pipeline.py`
- `apps/web/**`

## Notes / gotchas

- **"No quotes" does not mean "no evidence".** The evidence is now the code's span. The report's
  "Why?" block shows the JD line — it must still show a line that **contains** the requirement, or
  the `evidence` check fails.
- **The completeness cross-check is the safety net.** The model can drop a requirement; a dropped
  requirement is a *missed gap* (the user is told they are ready for a job they are not). The
  deterministic alias scan over the JD catches it: any catalogue term in the JD that the model did
  not list is flagged.
- **The `min_years` pairing survives.** "3+ years of Python" must keep its number **and** its
  requirement — the code finds the number in the same span. The requirement's line reference is what
  makes that possible.
- **The prompt's existing rule stays.** `p2` says *"keep skill names as written"* and the validator
  wants the claim inside the quote — that rule is not the problem; the copying is.
- **Do not widen this into the CV side.** T-064 and T-066 own that.

## Research notes

- `apps/ai/app/chains/support.py::repair_messages` — the repair prompt names the **kind** of claim
  that failed and never echoes the model's output. That shape stays.
- `apps/ai/app/llm/caller.py::call_model` — the single path that writes an `llm_calls` row.
- `docs/EVAL.md` §5 — a change here moves the golden metrics; say so in the report.

## Work log

## Report

### 2026-11-18 · worker s-0000

- changed:
- verified:
- issues:
- next:
