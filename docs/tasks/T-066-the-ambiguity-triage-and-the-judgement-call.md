# T-066 · The ambiguity triage and the judgement call

- status: done
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-22 12:00
- files: apps/ai/app/chains/support.py, apps/ai/app/chains/profile.py, apps/ai/app/prompts/profile.py, apps/ai/app/schemas/profile.py, apps/ai/app/core/config.py, apps/ai/app/analysis/report.py, apps/ai/tests/chains/test_profile.py, apps/ai/tests/chains/test_evidence.py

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

- [x] `docker compose exec ai pytest -q tests/chains` → all pass, plus the new cases
- [x] The triage is **deterministic**: a span next to a negation pattern, inside a detected employer
      name, or beside a title-level word is marked ambiguous — and a test asserts each of the three
      triggers fires
- [x] A CV saying *"I have never used Kubernetes"* does **not** produce a matched Kubernetes skill —
      the ambiguity call judges the span and the claim is excluded and **named** in `warnings`
- [x] The judgement call is **small**: the prompt contains only the ambiguous spans and their
      surrounding sentences, and a test asserts the prompt is **far smaller** than the document
- [x] A CV with **no** ambiguous spans makes **no** judgement call at all — asserted by counting the
      model calls
- [x] The judgement's verdict is stored with the span, and the report renders the judgement (not just
      "matched" or "missing") — the report payload keeps its existing key set plus the new one, and
      `REPORT_KEYS` is updated with it
- [x] `docker compose exec ai ruff check .` → clean
- [x] `docker compose exec ai ruff format --check .` → clean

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

- 2026-11-19 s-20261119-1403: claimed. Added the deterministic triage (`sentence_bounds`,
  `ambiguity_trigger`, `ambiguous_span`, `judgement_warning`) to `chains/support.py`; `Judgement`
  on `Evidence` plus `LLMJudgement`/`LLMJudgements`; the `j1` prompt; `_judge_ambiguities` in the
  profile chain; `ambiguity_max_spans` / `ambiguity_context_chars`; the `judgements` payload key.
  15 tests added (9 triage, 6 chain/report). Rebuild + full ai suite + golden + api + drift: green.

## Report

### 2026-11-19 · worker s-20261119-1403

- changed:
  - `apps/ai/app/chains/support.py` — the deterministic triage: `NEGATION_TRIGGER` /
    `EMPLOYER_TRIGGER` / `TITLE_TRIGGER`, `sentence_bounds`, `ambiguity_trigger` (false friends
    masked first; employer markers matched **capitalised only**; `engineer`/`developer` excluded
    from the title list), `ambiguous_span` (sentence capped by `ambiguity_context_chars`) and
    `judgement_warning` for the exclusion copy.
  - `apps/ai/app/chains/profile.py` — `_ask_judge` (one `judge_ambiguity` call, `role="judge"`,
    prompt redacted with `redact_messages`) and `_judge_ambiguities` (early return when the set is
    empty; cap; `negated` / unanswered / failed → dropped and named; `evidenced` / `mentioned` kept
    with the verdict on the `Evidence`; `prompt_versions["judgement"] = "j1"` only when the call
    was made). `extract_profile(..., model=...)` now also drives the judge, so tests stay offline.
  - `apps/ai/app/schemas/profile.py` — `JudgementStrength`, `Judgement`, `Evidence.judgement`
    (optional), `LLMJudgement`, `LLMJudgements`.
  - `apps/ai/app/prompts/profile.py` — `JUDGEMENT_PROMPT_VERSION = "j1"`,
    `JUDGEMENT_SYSTEM_PROMPT`, `judgement_messages` (claims + triggers + sentences only).
  - `apps/ai/app/core/config.py` — `ambiguity_max_spans = 12`, `ambiguity_context_chars = 600`.
  - `apps/ai/app/analysis/report.py` — `_judgement_entries` and the new top-level `judgements`
    key (skill, strength, trigger, the document's own span), added to `REPORT_KEYS`.
  - `apps/ai/tests/chains/test_evidence.py` — 9 triage tests: each trigger fires, an ordinary
    sentence and the three false friends do not, lower-case "systems/solutions/group" is not an
    employer, sentence bounds are the document's own offsets, two runs are equal, the cap keeps
    the span and the negating word.
  - `apps/ai/tests/chains/test_profile.py` — `ScriptedModel` (one result per schema) plus 6 tests:
    negated skill excluded + named + two ledger rows (`extract_profile`, `judge_ambiguity`,
    `role=judge`); the judgement prompt is < 2 000 chars against a > 30 000-char document and does
    not contain the ordinary lines; no ambiguous span → exactly one call and `{"profile": "p2"}`;
    `mentioned` is kept with `judgement` on the evidence and `j1` in `prompt_versions`; an
    unanswered item is excluded and named; the report carries `judgements` beside the match with
    `set(payload) == REPORT_KEYS`.
- verified (real output):
  - `docker compose exec ai pytest -q tests/chains` → `80 passed, 3 skipped in 5.89s`
  - `docker compose exec ai pytest -q` (keys emptied) → `394 passed, 9 skipped in 44.31s`
  - `docker compose exec ai pytest -q tests/golden` → `18 passed`; `verdict: PASS (no metric below
    its baseline)`, all six metrics `1.000`
  - `docker compose exec api pytest -q` → `86 passed in 15.23s`
  - `docker compose exec ai ruff check .` → `All checks passed!`
  - `docker compose exec ai ruff format --check .` → `131 files already formatted`
  - `./scripts/check-drift.ps1` → `api MATCH`, `ai MATCH`, `worker MATCH`; `no drift`
- issues:
  - **`call_model` was not used**, because it takes plain messages and cannot carry
    `with_structured_output`. The judgement goes through `record_model_call`, the same helper the
    other chains use, which writes `llm_calls` via `record_llm_call` — so `/ops` and the budget
    guard see it (the test asserts the row's step and `role="judge"`). This is the one deviation
    from the task's research note.
  - **A failed judgement call is not retried**; it is the exclusion path (dropped + named + one
    `ok=False` row). Retrying would double a call whose only purpose is to keep a claim.
  - The triage's `_TITLE` list includes `architect` (a certification named as a skill is T-047's
    trap) and excludes `engineer` / `developer` (the common case, not a signal).
  - **Out of scope, for the manager:** `apps/ai/app/evaluation/report_schema.py` still says "the
    16 keys of `docs/API.md` §4" (it is 19 now, and `extra="allow"` so nothing breaks), and
    `docs/API.md` §4 does not document `judgements` yet. Both belong to the docs task, not this one.
- next: **T-068** (one structured JD call) then **T-067** (two signals, one verdict), which can
  reuse `ambiguous_span` from `chains/support.py` on the scan's candidate list; the web page still
  does not render `judgements` (explicitly out of scope).

## Manager review

### 2026-11-22 · manager s-20261122-1200 — T-066 verification — **accepted**

- verdict: **accepted** — the triage is deterministic, the judgement call is tiny and only happens
  when there is something to judge, and a denied claim is **excluded and named**, never guessed.
- checked: the diff, the triage exercised by the manager's own probe, the prompt's real size, the
  ledger (the manager's live runs), the tests, the suites, the golden gate and the drift check.

**The triage is deterministic (the manager's probe):**

```
'I have never used Kubernetes in production.'      -> 'negation'
'Worked with Kubernetes Studio, my employer.'      -> 'employer'
'Interested in Kubernetes but never shipped with it.' -> 'negation'
'Senior Engineer with Acme Systems.'               -> 'employer'   (the employer marker wins: the
                                                                 order is fixed - negation,
                                                                 employer, title)
'Built services with Python and PostgreSQL.'       -> None
'Our systems run on Kubernetes.'                   -> None         (the marker is case-sensitive)
'I am not sure about Kubernetes.'                  -> None         (a false friend)
'This is notable: Kubernetes was mentioned.'       -> None         (a word, not a substring)
'We are not only using Kubernetes.'                 -> None
```

**The judgement prompt is tiny — the manager measured it** (a 34 478-character document with one
denial in it):

```
the system message : 687 chars   (the instructions)
the human message  : 109 chars   ("Item 1 / claim: Kubernetes / ambiguous because: negation /
                                  sentence: I have never used Kubernetes.")
the document       : 34 478 chars -> the prompt is 316x smaller, and the document is nowhere in it
```

**The ledger, from the manager's live runs:**

| case | the model calls | the skills | the warnings |
|---|---|---|---|
| a CV saying *"I have never used Kubernetes"* | **only** `extract_profile` | Python, FastAPI, PostgreSQL — **no Kubernetes** | none |
| a CV with no ambiguous span | **only** `extract_profile` | Python, FastAPI, PostgreSQL | none |

So the **model itself** handled the denial in that run (it did not list the skill), and the triage
correctly made **no call at all** — the brief's box *"a CV with no ambiguous spans makes no judgement
call at all"* ✓. The triage is the **net** for the case where a model — or the deterministic scan
(T-064), which *would* find the name — does list a denied skill; the tests prove that path with a
stub: the claim is **excluded**, **named** (*"denies it"*, with the trigger), the **sentence is never
echoed** into the warning, and the call lands in the ledger as one `judge_ambiguity` row on the
`judge` role ✓.

**The design, as the manager reads it.** The verdict is a **strength**, not a boolean — `evidenced` /
`mentioned` / `negated` — so the report can say *"mentioned"* against *"evidenced"* ✓ (the brief's own
note). The `Judgement` rides on the **`Evidence`**, so it travels to the matcher and the report
without the matching layer knowing it exists ✓. A failed or unparseable call returns `{}`, which is
**unanswered** — the claim goes and is named, never guessed ✓. The call records **its own**
`llm_calls` row (step `judge_ambiguity`, role `judge`), so `/ops` and the budget guard see it ✓. Past
the span cap the extra spans are dropped and named rather than growing the prompt ✓.

**The report carries it:** the payload gains a top-level **`judgements`** key (`{skill, strength,
trigger, doc_evidence}`) beside the match, and `REPORT_KEYS` knows it ✓. The manager has added the
paragraph to **`docs/API.md` §4** (the worker's report flagged that it was missing) ✓.

**The suites.** `tests/chains` → **83 passed** · ai **400 passed, 3 skipped** · api **86 passed** ·
ruff clean · the golden gate **PASS** (six metrics **1.000**) · the drift check **3x MATCH**.

**One gap, filed as T-073 (mine):** the payload has the judgements and `docs/API.md` now documents
them, but **nothing shows them** — the web's `JobReport` type has no such field and the page renders
no verdict. The worker flagged both gaps; the manager has written the task that closes them.

**Accepted.** T-066 is done: a span a rule cannot read is judged by **one small call**, a denial
drops the claim and names it, and the verdict is stored with the span for the report to use.


