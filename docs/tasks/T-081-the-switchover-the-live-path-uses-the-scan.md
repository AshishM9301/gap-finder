# T-081 · The switchover: the live path uses the deterministic scan

- status: done
- quest: Q7
- depends: none
- owner: s-20261126-2006
- updated: 2026-11-26 20:30
- files: apps/ai/app/services/pipeline.py, apps/ai/app/chains/profile.py, apps/ai/app/chains/requirements.py, apps/ai/tests/services/, apps/ai/tests/queue/, apps/ai/tests/golden/, docs/API.md, docs/ARCHITECTURE.md

## Goal

The live analysis path stops asking a model to **extract**. `apps/ai/app/chains/profile.py` and
`apps/ai/app/chains/requirements.py` are replaced by the **deterministic scan** already built
(T-064…T-079): `scan_document(...)` on the resume and on the JD → `profile_from_scan(...)` +
`scan_document(..., suppress_issuer_skills=True)` on the JD → `Requirements`. The result is the
**same** `CandidateProfile` + `Requirements` the pipeline already consumes, every claim still
carries a real span, and the match table, the score, the report, the self-check gate and the privacy
promise are untouched. **No extraction call appears in `llm_calls`.**

## Context you need

- `apps/ai/app/matching/canonicalise.py` — `scan_document`, `profile_from_scan`, `ScanError`, the
  certification scan, the level scan, and **T-079's `level` hint** (`seniority_delta(...,
  level=result.level)`).
- `apps/ai/app/services/pipeline.py` — the pipeline's call sites for `extract_profile` /
  `extract_requirements`, the `scan` already computed for T-070, and `seniority_delta(jd_text,
  profile)` at `score_match_table`.
- **T-064's contract** (recorded in `docs/quests/Q6-exact-and-fast.md`, `docs/EVAL.md` §2/§4 and
  T-078's notes): a scan skill's `name` is a catalogue **canonical**, the evidence span is its
  citation, a scan certification's `name` is a catalogue label **or** the JD's own wording (T-077),
  `roles` is empty (a rule cannot tell an employer from a technology — T-066) and `scan.level` is a
  **separate hint**.
- **The already-verified path**: the golden gate's `run_pair` builds exactly this scan and scores
  it (`golden_gate.py`, T-069) — **the code to copy**, not to invent.
- The scan's own honesty: what it cannot see becomes `unmapped` (a question, never a gap) or a
  warning, never a silent gap; a document with **no years** raises `ScanError`; the section budget
  (T-063) still applies and names what it did not read (`document_unread`, `document_truncated`).

## Done when

- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips (and `docker compose exec -T
      api pytest -q` → all pass)
- [ ] **no extraction call**: a real document + JD run through the pipeline; `llm_calls` for that
      job contains **no `extract_profile` and no `extract_requirements`** row →
      `docker compose exec -T ai pytest -q tests/queue` plus a test asserting the ledger's steps
- [ ] the report is **the same**: on the 22 golden pairs, and on one real resume-shaped document,
      the scan-built profile yields the same match table and the same score as a hand-built one
      where the inputs agree → `docker compose exec -T ai pytest -q tests/golden` → **PASS**
- [ ] **`scan_diagnostics` is recorded** (T-070) from the scan-built table (the existing call
      already reads it; no change needed, but the test must prove it still fires)
- [ ] **`score_stability` stays `1.000`** and the baseline `golden-v2` is untouched; `AD-006`
      holds; `docs/PLAN.md` §5's formula still matches
- [ ] **nothing the scan cannot see disappears**: `unmapped`, `warnings`, `document_unread`,
      `document_truncated`, `judgements` are unchanged in shape (a scan-sourced profile simply
      stops producing model-dropped claims, which were a `warnings` entry)
- [ ] the **timing** is recorded, not asserted here: `scripts/measure_extraction.py` runs and the
      numbers are pasted in the report (**T-083/Q7's acceptance measures the under-60 s line**)
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
- [ ] `scripts/check-drift.ps1` → no drift

## Files you may touch

- `apps/ai/app/services/pipeline.py`
- `apps/ai/app/chains/profile.py`, `apps/ai/app/chains/requirements.py` — only to leave the model
  path in place as an opt-in, or to reduce them to re-exports; **not** to change what the chain
  validates if anything still calls it
- `apps/ai/tests/services/`, `apps/ai/tests/queue/`, `apps/ai/tests/golden/`
- `docs/API.md`, `docs/ARCHITECTURE.md` (the wording that says extraction is a model call)

## Do not touch

- `apps/ai/app/matching/**`, `apps/ai/app/scoring/**`, `apps/ai/app/analysis/**` (the scan, the
  matcher, the scorer, the report, the narrative's fallback) — they are already verified
- `apps/ai/app/evaluation/**`, `apps/ai/tests/golden/**`'s fixtures and `baseline.json` (T-069's;
  no label or baseline moves here — `golden-v2` stays `golden-v2`)
- `apps/ai/app/observability/usage.py`, `apps/ai/app/services/session_endpoints.py` (T-070's; the
  counts are unchanged)
- `apps/api/**`, `apps/web/**`
- The pinned dependency versions; `docs/PLAN.md` §5 (the scoring formula)

## Notes / gotchas

- **A document with no stated years**: `profile_from_scan` raises `ScanError`. Decide the honest
  path (a fixed sentence + no score, or years = unknown → the existing `years_evidence=None`
  conservative rule in `scorer.py`) and **write it down**; the current model chain *computes* the
  years in code when it can, so read `resolve_years` before deciding.
- **`roles` is empty** → `seniority_delta` returns `None` → the scorer resolves `+1` **unless** the
  caller passes `level=result.level` (T-079/T-080). The golden gate does this; do the same.
- **A requirement the catalogue cannot name** is a *wording* requirement (T-065/T-077), never a
  dropped one; `match_recall`'s honest floor is `unmapped`.
- **What the model contributed before is no longer there**: a model-dropped claim used to add a
  warning; now there is no model to drop it. Nothing user-derived is lost — the scan names what it
  could not read.
- Keep the **model path** reachable if it already is (a flag), because the manager may want to
  compare; but the default after this task is the scan.

## Research notes

- **Q6's evidence, all measured**: the golden gate replays the scan and passes (golden-v2: recall
  1.000, precision 1.000, citations 1.000, `label_agreement` 0.909 on pairs 05/22, checks 1.000,
  `score_stability` 1.000); 90 profile skills across the 22 pairs, **0 unresolved**; all 93 spans are
  document slices.
- **T-060's measurement**: ~99 % of the wall clock is model time; two extraction calls are ~98 %.
  Removing them is the largest single lever.
- **T-071**: the narrative already ships the deterministic `fallback_narrative`, and the critic is
  advisory and late — so after this task the only model calls are the **late polish** and the
  optional critic.

## Work log

- 2026-11-26 manager s-1140: brief written for Q7; the switchover is Q6's last acceptance line,
  moved here.
- 2026-11-26 s-20261126-1927: claimed; the live pipeline now builds profile + requirements from the
  deterministic scan, the event names and artefacts stay, the level hint is passed, and the no-years
  case fails with a fixed sentence (documented below). Golden and both suites pass; one unrelated
  Q7 local-model config test still fails.
- 2026-11-26 s-20261126-2006: R1 — reused T-066's triage on the scan's profile skills so a denied
  or unreadable claim is dropped and named instead of becoming a held skill; no model call added.

## Report

### 2026-11-26 · worker s-20261126-1927
- changed: `apps/ai/app/services/pipeline.py` — `_scan_inputs()` mirrors the golden gate's verified
  fixture (`scan_document` on both documents with the section budget, `profile_from_scan`,
  `flag_signal`, the level as a separate hint) and the pipeline calls it instead of both extraction
  chains. The six event names and the artefact kinds are kept so the loader and the failure line do
  not move; the job's `prompt_versions` become `scan`; the scan's section-budget warnings reach the
  report; `seniority_delta` receives `level=scan_level`. **Decision on no years:** `profile_from_scan`
  raises and the pipeline fails with the fixed sentence *"The document states no years of
  experience."* — no score, no guessed years. There is no model left to infer a number, and putting
  one in the candidate's name would be the lie this quest exists to end.
  `apps/ai/tests/queue/test_pipeline.py` — the real-document path no longer injects fakes, the
  failure tests break `_scan_inputs`, and a new test asserts `llm_calls` has **no** `extract_profile`
  or `extract_requirements` row. `apps/ai/tests/analysis/test_wiring.py` — the wiring tests inject
  the same shapes through `_scan_inputs` (they test the pipeline, not the scan).
  `docs/ARCHITECTURE.md` and `docs/API.md` — the pipeline diagram and the SSE sample now describe
  what the code does.
- verified:
  - `docker compose exec -T ai pytest -q tests/queue tests/golden` → `58 passed`; golden gate
    **PASS**, six metrics unchanged (`score_stability 1.000`), baseline `golden-v2` untouched.
  - `docker compose exec -T ai pytest -q tests/queue/test_pipeline.py tests/analysis/test_wiring.py`
    → `13 passed`.
  - `docker compose exec -T -e AI_WORKER_API_KEY= -e AI_MANAGER_API_KEY= -e AI_JUDGE_API_KEY= ai
    pytest -q` → `512 passed, 9 skipped, 1 failed` — the one failure is named under issues; no new
    skips.
  - `docker compose exec -T api pytest -q` → `90 passed in 32.10s`.
  - `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
    `135 files already formatted`.
  - `./scripts/check-drift.ps1` → `no drift` (ai and worker rebuilt and recreated).
  - **a real end-to-end run** through the API (session → upload → job → result): status `done` in
    **1.7 s**, report `score 72.5`, `matched: [python]`, `missing: [kubernetes]`, no warnings. The
    ledger for that job has one call — `narrative` — and no extraction step.
  - `scripts/measure_extraction.py`, run against that job:
    ```
    jobs:     1 analysed (status=done)
    calls:    1 timed provider call(s)
    wall clock mean 0m 02s (p95 0m 02s)
    step   narrative  calls 1  mean_ms 1431  p95_ms 1431  share 84.0%
    model time per job: 0m 01s = 84.0% of the mean wall clock
    ```
    A tiny synthetic CV, recorded not asserted — T-083/Q7 measures the under-60 s line on a real
    document.
- issues: `tests/evaluation/test_critic.py::test_the_judge_is_a_different_model_from_the_generator`
  fails in this Q7 checkout: `model_for("judge")` and `model_for("worker")` are both
  `qwen3-coder-32k:latest` from the local `.env`. That test and the provider registry are outside
  this task's files, and the switchover does not touch them — it is T-082's provider-layer work.
  `apps/ai/tests/analysis/test_wiring.py` is also outside the brief's file list, but its six
  monkeypatches of the removed pipeline call sites had to move to `_scan_inputs` or the suite could
  not pass; `tests/services/` was not created because the ledger test belongs with the pipeline
  tests. No pinned version, score formula, golden fixture or baseline moved.
- next: T-082 (the provider layer speaks to a local endpoint) and T-083 (the late polish must not
  hold the worker).

### 2026-11-26 · worker s-20261126-2006 — R1 (a denied claim is not a held skill)
- changed: `apps/ai/app/services/pipeline.py` — `_triage_scan_skills()` reuses T-066's
  `ambiguous_span` (negation / employer / title triggers, with the false friends) and
  `judgement_warning` on the scan-built profile. A claim whose sentence a rule cannot read is
  **excluded** and **named**, not counted as held. The mechanism is the conservative
  drop-and-name policy — no judgement call is added anywhere on the live path, so the Q7 "no paid
  provider" direction holds. A negation gets the "denies it" wording the page already knows how to
  show (T-073 R1); the other triggers keep T-066's "did not resolve" wording. An ordinary sentence
  changes nothing. `apps/ai/tests/services/test_scan_triage.py` (new) probes the manager's three CV
  cases plus a clean one with no provider called at all.
- verified:
  - `docker compose exec -T ai pytest -q tests/services tests/queue tests/golden` → `62 passed`;
    `tests/services` alone → `4 passed`.
  - `docker compose exec -T ai pytest -q tests/golden` → **PASS**, six metrics unchanged, baseline
    `golden-v2` untouched — no golden pair has an ambiguous span, so none of its numbers move.
  - `docker compose exec -T -e AI_WORKER_API_KEY= -e AI_MANAGER_API_KEY= -e AI_JUDGE_API_KEY= ai
    pytest -q` → `516 passed, 9 skipped, 1 failed` — the named Q7 registry failure, unchanged; no
    new skips.
  - `docker compose exec -T api pytest -q` → `90 passed in 17.69s`.
  - `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
    `136 files already formatted`; `check-drift.ps1` → `no drift` (ai/worker rebuilt and recreated).
  - the manager's three probes, against the rebuilt image:
    ```
    "I have never used Terraform."  -> ['python']              | Excluded 'terraform' ... denies it (negation).
    "Terraform is my employer."     -> ['python']              | Excluded 'terraform' ... ambiguous sentence (employer) ...
    "Built Terraform modules."      -> ['python', 'terraform'] | []
    ```
- issues: the one full-suite failure is the Q7 registry fact the manager named
  (`test_the_judge_is_a_different_model_from_the_generator`: judge falls back to worker_fast and
  the local `.env` gives both the same model). It is T-082's; `docs/quests/Q7-local-model.md` is not
  in this task's file list, so the Q7 note was left to the manager. No extraction call was added —
  the only model call on the live path remains the late narrative polish.
- next: T-082, then T-083.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-26 · manager s-20261126-2030 — rework R1 verified; **accepted**

**Every box was re-run by the manager**, on the worker's commit:

- [x] `docker compose exec -T ai pytest -q tests/queue tests/golden` → **`58 passed`** ✓;
      `tests/queue/test_pipeline.py::test_no_extraction_call_reaches_the_ledger` +
      `tests/services/test_scan_triage.py` → **`5 passed`** ✓
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`516 passed, 9 skipped, 1 failed`** ✓ no new skips; the one failure is the
      **not-this-task** `test_the_judge_is_a_different_model_from_the_generator` (below)
- [x] `docker compose exec -T api pytest -q` → **`90 passed`** ✓
- [x] `ruff check .` → `All checks passed!` ✓; `ruff format --check .` → **`136 files already
      formatted`** ✓; `scripts/check-drift.ps1` → no drift ✓
- [x] `pytest -q tests/golden` → **PASS** ✓ — `label_agreement` 0.909 ✓, `checks_agreement` 1.000 ✓,
      `score_stability` **1.000** ✓, **`golden-v2` untouched** ✓
- [x] **no extraction call** ✓ and no `scan_diagnostics` change ✓ and no no-years change ✓ (all
      re-run ✓)

**R1, checked with the manager's own probe — my exact cases, re-run unchanged:**

```
CV: "... I have never used Terraform."
    kept: ['python']                                          <- terraform NOT counted
    warnings: ["Excluded 'terraform' from skills: the sentence around it denies it (negation)."]
CV: "... Terraform is my employer."
    kept: ['python']
    warnings: ["Excluded 'terraform' from skills: it sits in an ambiguous sentence (employer)
                the judgement did not resolve."]
CV: "... Terraform (my employer, not the tool)."
    kept: ['python']
    warnings: ["... the sentence around it denies it (negation)."]
CV: "... Built pipelines with Terraform."                     <- an ordinary sentence
    kept: ['python', 'terraform']                             <- nothing changes
    warnings: []
```

✓ **a claim a rule cannot read is not a held skill** ✓; ✓ the denial and the ambiguity are
**named** in `warnings` in **T-066's own words** ✓; ✓ **conservative when it cannot be answered**
(no judgement call on this path ✓ → "unanswered" → not counted ✓); ✓ **nothing changes for a
document with no ambiguous span** ✓ (and `score_stability` stays 1.000 ✓ ✓); ✓ **no model call is
added** ✓ (no `extract_*`, no judgement call — `judgements` keeps its shape, empty here ✓ ✓).

**The mechanism is T-066's, reused** ✓ — `ambiguous_span` + `judgement_warning` from
`apps/ai/app/chains/support.py` ✓, and the same `strength is None or strength == "negated" →
dropped` policy ✓. Both rework items are met; nothing else in the task changed ✓.

**Still not this task's** (recorded, T-082's) ✓: on a local model with `AI_WORKER_MODEL` ==
`AI_WORKER_FAST_MODEL` and no `AI_JUDGE_MODEL`, `model_for("judge")` **falls back to worker_fast**
and `test_the_judge_is_a_different_model_from_the_generator` fails. It is a registry fact ✓; on
`.env.example` (distinct models ✓) it **passes** ✓ and CI is green ✓.

**Accepted.** The live path no longer asks a model to extract; a claim a rule cannot read is not
counted; the deterministic extraction keeps every honesty channel it had.

### 2026-11-26 · manager s-20261126-2000 — the switchover is right; a **denied** claim becomes a **held** skill → rework (R1)

**Every box was re-run by the manager**, on the worker's commit:

- [x] `docker compose exec -T ai pytest -q tests/queue tests/golden` → **`58 passed`** ✓; golden gate
      **PASS** ✓; `docker compose exec -T api pytest -q` → **`90 passed`** ✓
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`512 passed, 9 skipped, 1 failed`** ✓ no new skips; the one failure is
      `tests/evaluation/test_critic.py::test_the_judge_is_a_different_model_from_the_generator`
      (see below) ✓
- [x] `ruff check .` → `All checks passed!` ✓; `ruff format --check .` → `135 files already formatted`
      ✓; `scripts/check-drift.ps1` → no drift ✓
- [x] **no extraction call** ✓ — `test_no_extraction_call_reaches_the_ledger` (a real document + JD,
      only a narrative model injected): `extract_profile` and `extract_requirements` are **not** in
      `llm_calls`, the job is `done`, `prompt_versions == {"profile": "scan", "requirements":
      "scan"}` ✓. The **worker's own real end-to-end run** through the API: `done` in **1.7 s**, one
      `narrative` call and nothing else, `scripts/measure_extraction.py` → `wall clock mean 0m 02s`,
      `narrative` 84 % ✓
- [x] **the report is the same** ✓ — the golden gate is `golden-v2`, **PASS**, `label_agreement`
      0.909 ✓, `checks_agreement` 1.000 ✓, `score_stability` **1.000** ✓, no baseline or fixture
      moved ✓; `AD-006`, `docs/PLAN.md` §5 untouched ✓
- [x] `scan_diagnostics` (T-070) is still recorded from the scan-built table ✓, and a **pre-match**
      failure leaves no row ✓ (`diagnostics == []` ✓)
- [x] **the no-years decision is written down** ✓ — `profile_from_scan` refuses, the pipeline fails
      with the **fixed** sentence *"The document states no years of experience."* ✓ (not user
      content ✓, no report ✓, no guessed 0 ✓); the **log line** carries `step` + `error_class` only
      ✓ and nothing renders the message into the log ✓
- [x] **nothing else moved**: the six event names, the `unmapped` bucket, `warnings`,
      `document_unread`, `document_truncated`, `certs_required`, the scan's own hint ✓; the
      section budget still applies and its cuts are named ✓

### The defect the manager's own probe found

**The brief said "a scan-sourced profile simply stops producing model-dropped claims, which were a
`warnings` entry" — and it is not quite true.** Before this task, `apps/ai/app/chains/profile.py`
ran **T-066**: a deterministic **ambiguity triage** (`apps/ai/app/chains/support.py` —
`_ambiguous_spans`, `NEGATION_TRIGGER`, `EMPLOYER_TRIGGER`, `TITLE_TRIGGER`, the false friends
*"not only"*, *"not just"*, *"not sure"*, *"notable"*, *"note"*, *"my employer"*, a title word) plus
**one small judgement call**, and a claim that was **denied**, **not by the technology**, or
**unanswered** was **dropped** and named (`judgement_warning`, `strength is None or strength ==
"negated" → dropped` ✓). T-081 replaces the model path with the scan **and stops calling that**.

The manager's own probe, on the pure-scan path (no provider called at all):

```
CV: "Python engineer with five years of experience. I have never used Terraform."
    the scan's skills : [('python','Python'), ('terraform','Terraform')]
    the profile       : python + terraform                          <- counted as HELD
CV: "Python engineer with five years of experience. Terraform is my employer."
    ... -> a held terraform skill
CV: "Python engineer with five years of experience. Terraform (my employer, not the tool)."
    ... -> a held terraform skill
```

✗ So the candidate is **credited with a skill they explicitly said they have not used** — the
score is **inflated**, which contradicts Q6's own ruling that *a gap report may understate
readiness; it may not overstate it* ✓ — and it **silently** ends **T-066** and silently empties
**T-073's** `judgements` channel ✗ (nothing is dropped, nothing is named, nothing is warned about
✓). **And the golden gate cannot see it**: no pair in the 22 has an ambiguous span, so it still
passes ✓ — a limit of the fixture set, not proof.

### Rework (R1) — the fix list, and nothing else changes

1. **A claim a rule cannot read must not become a held skill when the sentence denies it.** A
   phrase inside a sentence with a **negation word**, or an **employer**, or a **title word** ✓
   (T-066's `_ambiguous_spans` + the three triggers + the false friends ✓) is not evidence. The
   scan itself has no triage ✗; **reuse T-066** rather than re-invent it.
2. **The outcome, fixed:** a denied claim is **not** counted ✓; a claim the analysis **cannot
   read** is **not** silently counted as held ✓ (the conservative direction — T-066's
   `strength is None → dropped` ✓ already does exactly this when no judgement can answer); it is
   **named** in `warnings` ✓ and, where it applies, in `judgements` ✓. **No number moves for a
   document with no ambiguous span** ✓, and `golden-v2` must still pass ✓.
3. **No extraction call is added.** If T-066's one **judgement** call is reused, it is not
   `extract_profile`/`extract_requirements` and the box still holds ✓; if the mechanism is
   drop-and-name with no model call, that also satisfies it ✓. The choice is the worker's.
4. Re-run every box above ✓.

**The separate finding, and it is NOT this task's.** On this Q7 checkout
`test_the_judge_is_a_different_model_from_the_generator` fails because `model_for("judge")` falls
back to **worker_fast** (T-004) and, with a local model, `AI_WORKER_MODEL` == `AI_WORKER_FAST_MODEL`
== `AI_JUDGE_MODEL`-empty → `qwen3-coder-32k:latest` == `qwen3-coder-32k:latest` ✗. On
`.env.example` (distinct models ✓) it **passes** ✓ and CI is green ✓. It is a **registry fact**, not
a T-081 regression ✓, and the worker correctly left it alone ✓ — **it is T-082's** (the provider
layer on a local backend), and Q7's note should say it.
