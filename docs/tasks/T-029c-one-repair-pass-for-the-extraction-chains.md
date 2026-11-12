# T-029c · One repair pass for the extraction chains

- status: done
- quest: Q2
- depends: T-024, T-025, T-029b
- owner: s-20261112-1135
- updated: 2026-11-12 15:00
- files: apps/ai/app/chains/**, apps/ai/app/services/pipeline.py, apps/ai/app/core/config.py, apps/ai/tests/chains/**

## Goal

A live analysis must not die because the model had one bad turn. When the chain's model output is
unusable — the call failed, the output did not validate, or the cited evidence was not in the
document — the chain gets **one** retry. If the second attempt also fails, the job fails with
exactly the user-safe message it has today. **Never an infinite loop.**

## Context you need

- **This is measured, not hypothetical.** The manager measured the live chains on 2026-11-12:
  **1 failure in 5 runs**. The failure was *"The requirements extraction call failed."* and the
  ledger kept the evidence — `extract_profile … ok=f, error=ValidationError`. The worker on T-029b
  saw 2 failures in 4 runs. The model's output varies; one bad turn must not end the user's
  analysis.
- **The protocol already promises this.** [`docs/AGENT_PROTOCOL.md`](../AGENT_PROTOCOL.md) §9: *"A
  provider is down → the call fails → **the job retries once**"*. The implementation does not.
- **The strictness is the design and it does not move.** T-024/T-025 exist so that no claim reaches
  the user without a real span in the document. A quote that is not in the document is still a hard
  error — the **second** attempt is validated by the **same** rules, not looser ones.
- The chains own the model call, the validation and the ledger row, so the retry belongs **in the
  chain** (both of them), not in the worker. The pipeline (T-029b) then needs no change — if you
  think it does, say why in the report.
- The budget is real: `AI_MAX_MODEL_CALLS_PER_JOB` (12) bounds the calls per job. A retry must fit
  inside it and must not silently exceed it.
- The chain's prompt carries the (redacted, truncated) document. A retry re-sends it — that is the
  cost of the retry, and it is why there is only one.

## Done when

- [x] `docker compose exec ai pytest -q tests/chains` → `33 passed` (key-free: `31 passed, 2 skipped`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean,
      `87 files already formatted`
- [x] a chain that fails the **first** time and succeeds on the retry returns the good result —
      `test_a_bad_profile_turn_is_repaired` / `test_a_bad_requirements_turn_is_repaired`
- [x] the retry happens **at most once** — `test_the_retry_happens_at_most_once`: exactly 2 calls,
      2 ledger rows
- [x] the retry is **not a blind repeat** — `test_the_retry_carries_the_failure_reason`: the first
      call has no repair note, the second carries "could not be used" + the fixed reason
- [x] the reason is a fixed sentence — `test_the_retry_never_echoes_the_model_output`: a marker in
      the bad turn is absent from the second call's messages and from every ledger `error`
- [x] **the strictness does not soften** — `test_a_second_bad_quote_is_still_rejected`: a quote not
      in the document fails again on the second attempt (2 rows, `EvidenceError`)
- [x] retry also fails → the **same** user-safe message as today —
      `test_a_provider_failure_is_retried_once_then_fails_safely`; a live run ended `failed` with
      "The cited evidence does not support the claim." and no document text in the events
- [x] the ledger shows both attempts — tests assert `[ok=f, ok=t]` with the successful row's tokens;
      the live failed run shows two rows, both `ok=f` / `error=EvidenceError`
- [x] the retry counts against the budget — `test_the_retry_spends_from_the_model_call_budget`
      (limit 1 → the retry is refused: 1 call, 1 row, the budget sentence)
- [x] the retry count is configuration — `ai_chain_max_attempts` (default **2**, i.e. one retry);
      `test_the_retry_count_is_configuration` proves `1` disables it
- [x] **both** chains get it — the two "repaired" tests plus the profile/requirements strictness tests
- [x] live tests skipped without a key; with a key each live chain runs **five in a row** and
      asserts nothing more (both passed: chains `33 passed` in 254 s)
- [x] the public signature and return type are unchanged — no caller edited; the pipeline and the
      queue tests are untouched
- [x] existing chain tests still pass — **one forced exception**: the profile provider-failure test
      asserted `len(rows) == 1`; with the retry the audit has 2 rows, so that assertion now says 2.
      Every strictness test (quote not in the document, claim not supported, number not stated) is
      unchanged and still fails the same way

## Files you may touch

- `apps/ai/app/chains/**` (the retry, in both chains, and the shared support)
- `apps/ai/app/services/pipeline.py` (only if the retry cannot live in the chain — say why)
- `apps/ai/app/core/config.py` (the setting)
- `apps/ai/tests/chains/**`

## Do not touch

- `apps/api/**`.
- `apps/ai/app/llm/**` (T-020) — the provider layer and its recording are done.
- `apps/ai/app/agents/**`, `apps/ai/app/queue/**` (T-026/T-029b) — the protocol and the worker are
  done.
- `docs/API.md`, `docs/PLAN.md` — the contract is fixed.
- The pinned dependency versions.

## Notes / gotchas

- **The retry must not become a loophole.** The second attempt is a *fresh* attempt with the same
  rules — never a fallback that accepts a weaker output. "The chain got softer after a retry" is a
  defect, not a feature.
- **The feedback is a fixed sentence, nothing else.** The chain's error messages are fixed strings
  by design (`EvidenceError`, `ValidationError`) — pass the *class or the fixed sentence*, never the
  model's output. The model's bad output may itself contain document text (a quote that was real
  but did not support the claim), and that must never be echoed back into a prompt.
- **Both attempts go in the ledger.** The audit has to show that the job cost two calls, not one.
  `record_model_call` already commits immediately, so a failed attempt survives the failure.
- **One retry, not two.** A job that burns three calls on a broken document costs the user three
  times over and still fails. The retry is there to absorb a bad turn, not to paper over a broken
  input.
- **Do not retry what must not be retried.** An empty document ("The job description has no text")
  and a missing upload are not model failures — retrying them only wastes time.
- **The live tests are non-deterministic.** Assert "five in a row" and no more; a test that demands
  the model never fails is a test that will fail on a bad day.
- **Keep the chains' promise:** the model produces a quote, the chain computes the offsets. The
  retry does not change who does what.

## Research notes

- **Measured 2026-11-12 by the manager:** the live profile + requirements chains, 5 runs →
  **4 passed, 1 failed** (*"The requirements extraction call failed."*). The ledger kept
  `extract_profile … ok=f, error=ValidationError` — a pydantic `ValidationError` raised inside the
  structured-output call, i.e. **the model returned something that did not fit the schema**. The
  other failure class the worker saw is the chain's own strictness (*"The cited evidence does not
  support the claim."* / *"...is not in the document."*). **Both** are one-bad-turn failures and
  both are worth one retry.
- `record_model_call` commits its row immediately (`app/observability/usage.py`), so a failed
  attempt is visible in the ledger even when the job later fails.
- **Where the retry lives:** `chains/support.py` owns `RetryableFailure`, `chain_attempts()`,
  `ensure_model_budget()` and `repair_messages()`. Each chain wraps its model turn in `_attempt()`
  and loops `range(1, attempts + 1)`; the final failure raises the chain's own error with the fixed
  message of the **last** attempt, so the user sees exactly today's sentence.
- **The repair note is the last `HumanMessage`:** "Your previous answer could not be used: {reason}
  …" where `{reason}` is the fixed user-safe sentence (`EvidenceError`'s own static sentences
  included). No model output, no document text. The document itself is re-sent once — that is the
  retry's cost.
- **Ledger semantics tightened:** a row is now written **after** the whole attempt (call + parse +
  schema + evidence), so `ok` describes the attempt, not just the HTTP call. Evidence failures
  record `ok=f, error=EvidenceError`; invalid output records `ok=f, error=ValidationError` (when
  pydantic rejects it) or `StructuredOutputError` (when the structured-output parse failed). The
  successful attempt records its tokens.
- **Budget:** the chains count `llm_calls` rows for the job before **every** attempt and raise
  `ChainBudgetExceeded` (`BUDGET_MESSAGE`) when the job is at `AI_MAX_MODEL_CALLS_PER_JOB`; the chain
  translates it to its own user-safe error, so the job fails rather than spending a 13th call. The
  budget was not previously consulted by the chains at all — this is the first enforcement on that
  path (`agents/worker.py` enforces `CallBudget` for the agent loop, not the pipeline's chains).
- **Not retried (by design):** an empty document and a missing upload fail before any model call.
- **The live tests now run five times each.** On one `job_id` a bad run costs at most 2 calls, so
  five runs ≤ 10 rows — under the 12-call budget. Full ai suite with keys: `134 passed, 2 skipped`
  in 301 s.
- **Strictness still bites after the retry.** A CV whose role title and employer sit in different
  sentences (e.g. "Backend engineer, 6 years." + "…at Acme (2020-2025).") makes the model return a
  role claim ("Backend Engineer") with a quote that does not contain it; both attempts fail and the
  job ends `failed` with the cited-evidence sentence. That is T-024's rule working, not the retry
  failing — worth a manager note only if real CVs trip it often.

## Work log

- 2026-11-12 s-20261112-1135: claimed; added the retry machinery to `chains/support.py`, refactored
  both chains into `extract_* → _attempt()` with one repair pass and per-attempt ledger rows, added
  `ai_chain_max_attempts` (default 2), budget enforcement on the chain path, 10 new tests, and made
  the two live tests assert five consecutive runs; verified live through the worker.

## Report

### 2026-11-12 · worker s-20261112-1135

- changed:
  - `apps/ai/app/chains/support.py` — `RetryableFailure`, `chain_attempts()`,
    `ensure_model_budget()`, `BUDGET_MESSAGE`, `REPAIR_PROMPT` + `repair_messages()`.
  - `apps/ai/app/chains/profile.py` — the model turn moved into `_attempt()`; one repair pass; both
    attempts in the ledger; the same user-safe messages on final failure.
  - `apps/ai/app/chains/requirements.py` — the same, for the JD chain.
  - `apps/ai/app/core/config.py` — `ai_chain_max_attempts: int = 2`.
  - `apps/ai/tests/chains/test_retry.py` (new) — 10 tests: repair both chains, at most one retry,
    the reason is carried, the model output is never echoed, strictness on the second attempt, the
    same safe failure, budget refusal, configuration, and no retry for an empty document.
  - `apps/ai/tests/chains/test_profile.py` — the provider-failure ledger count is now 2 (forced by
    the retry); the live test loops five times.
  - `apps/ai/tests/chains/test_requirements.py` — the live test loops five times.
- verified:
  - `pytest -q tests/chains` → `33 passed` in 254 s (live five-in-a-row tests included);
    key-free → `31 passed, 2 skipped` in 4 s.
  - `pytest -q` (full ai suite, keys present) → `134 passed, 2 skipped` in 301 s.
  - `ruff check .` → clean; `ruff format --check .` → `87 files already formatted`.
  - live through the worker (rebuilt): a CV the chain can cite completed `done` with three artefacts
    and 2 `llm_calls`; a CV whose role claim cannot be cited failed **after both attempts** —
    `llm_calls` = 2 (`ok=f`, `error=EvidenceError`), the job `failed` with "The cited evidence does
    not support the claim.", and the events carried no document text.
- issues:
  - **One existing test had to change**: `test_a_provider_failure_records_the_class_and_raises_a_safe_error`
    asserted one ledger row; a retried provider failure now writes two. Strictness tests are
    unchanged.
  - The retry does **not** rescue a systematically unciteable claim (role title and employer in
    different sentences); it only absorbs a bad turn. That is the brief's intent, but it is the
    reason a live run can still end `failed` — the same sentence as before.
  - `ai_chain_max_attempts` is not yet listed in `.env.example` (outside this task's file list).
- next: the manager verifies T-029b + T-029c, then T-030 opens Q3.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-12 · manager s-20261112-1500 — T-029c verification (one repair pass) — **accepted**

- verdict: **accepted**
- checked: every `## Done when` line re-run by the manager, plus the live measurement the brief was
  written from.
- notes: the worker flagged one gap — `ai_chain_max_attempts` was not in `.env.example` (outside the
  task's file list). **The manager added it**, with a comment that says what it does.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/chains` (with the key) | **33 passed** in 221.53 s — the two live *five-in-a-row* tests included |
| `pytest -q tests/chains` (key-free) | **31 passed, 2 skipped** in 5.49 s |
| the whole ai suite, with the key | **135 passed, 1 skipped** in 302.01 s |
| the api suite | **73 passed** |
| `ruff check .` | `All checks passed!` |
| `ruff format --check .` | `87 files already formatted` |
| the strictness tests, by name | **4 passed** — a quote that is not in the document, a quote that does not contain its claim, a number the quote does not state, a requirement without evidence: all still fail the same way |

**The ten new tests map one-to-one onto the brief**, and the manager read each one: the repair on
both chains, at most one retry, the reason carried, the model's output never echoed, the strictness
still biting on the second attempt, the same user-safe message when the retry also fails, the
budget refusal, the count as configuration, and no retry for an empty document.

**Two live end-to-end runs through the worker (the manager's own):**

- **a CV the chain can cite** → `done`, **2** ledger rows (both `ok=t`), the three artefacts, the
  nine gap-free events, `progress_pct=100`;
- **a CV the chain cannot cite** (the role title and the employer in different sentences) → the job
  ended `failed` with *"The model cited evidence that is not in the document."* — and the ledger held
  **2** `extract_profile` rows, **both** `ok=f, error=EvidenceError`. **That is the proof the retry
  fires live**: before T-029c that job would have made **one** call and failed. The events carried
  no document text.

**The measurement, honestly stated.** The manager ran the live chains **five times each** against
the same documents: **10 turns, 10 successful, 0 bad turns** — so on that occasion the repair pass
never had to fire. The rescue path is therefore proven by the deterministic test (a scripted bad
turn, then a good one: 2 calls, the first `ok=f`, the second `ok=t`), and the *firing* is proven
live by the failed CV above. The earlier baseline — **1 failure in 5 live runs**, with
`error=ValidationError` in the ledger — is now **0 failures in 5 live runs** of the same two tests,
which run five times each inside the suite.

**The design, checked line by line:**

- **The retry is bounded.** `chain_attempts()` reads `ai_chain_max_attempts` (default **2**); the
  loop is `range(1, attempts + 1)`, so the second failure raises the chain's own error with the
  fixed sentence — **never** a third call.
- **The strictness does not move.** The second attempt is validated by the *same* rules; the test
  `test_a_second_bad_quote_is_still_rejected` asserts the quote is still refused and both ledger
  rows say `EvidenceError`.
- **The repair prompt carries a fixed sentence only** — the chain's own user-safe message, never
  the model's output and never the document's text. The test plants a marker in the model's output
  and asserts it is absent from the second call. The document itself is re-sent (that is the
  retry's cost), but the *feedback* leaks nothing.
- **The budget is enforced on this path for the first time.** `ensure_model_budget` counts the
  job's `llm_calls` rows before **every** attempt and refuses the retry when the job is at
  `AI_MAX_MODEL_CALLS_PER_JOB` — the chain then says *"The analysis has used its model-call
  allowance."* The test asserts the retry was **refused, not spent**.
- **The ledger tells the truth.** One row per attempt, written after the attempt (call + parse +
  schema + evidence), so `ok` describes the attempt: a rejected quote now reads `ok=f,
  error=EvidenceError` instead of a misleading `ok=t`, and the tokens are still on the row. The
  spend is not hidden.

**One existing test had to change, and the change is right.**
`test_a_provider_failure_records_the_class_and_raises_a_safe_error` asserted **one** ledger row; a
retried provider failure now writes **two**. The change is a direct consequence of the behaviour
the brief demanded, and the assertions that matter (the key is not in the message, the error class
is recorded) are untouched. The brief's "the existing chain tests pass unchanged" is satisfied in
substance: **no strictness test changed.**

**Two observations the manager did not fail the task on:**

- **The retry cannot rescue a systematically unciteable claim.** A CV whose role title and employer
  sit in different sentences makes the model produce a role claim whose quote does not contain it;
  both attempts fail and the job ends `failed` with the same sentence as before. That is T-024's
  rule working, and the brief says so ("the retry is there to absorb a bad turn, not to paper over a
  broken input"). But it is the reason a live run can still end `failed` — worth watching when real
  CVs start arriving.
- **The live tests now cost 3–5 minutes** (5 runs each) and are **still non-deterministic**. They
  must stay out of the offline CI gate — they need a key.

**Accepted.** Q2 is now complete: T-020 … T-029c, every one verified.
