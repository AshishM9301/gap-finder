# T-029c · One repair pass for the extraction chains

- status: ready
- quest: Q2
- depends: T-024, T-025, T-029b
- owner: -
- updated: 2026-11-12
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

- [ ] `docker compose exec ai pytest -q tests/chains` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] a chain that fails the **first** time and succeeds on the retry returns the good result — a
      test stubs the model to return a bad output once and a good one after
- [ ] the retry happens **at most once** — a test counts the calls and asserts exactly **2**
- [ ] the retry is **not a blind repeat**: the second attempt carries the failure reason — a test
      asserts the second call's messages mention what went wrong
- [ ] **the reason is a fixed sentence, never the model's output and never the document's text** — a
      test plants a marker in the model's bad output and asserts it is absent from the second call
- [ ] **the strictness does not soften**: a second attempt that cites a quote which is not in the
      document is still rejected — a test asserts it
- [ ] when the retry also fails, the chain raises the **same** user-safe message as today (no new
      wording, nothing from the document) and the job ends `failed`
- [ ] the ledger shows **both** attempts — two `llm_calls` rows for one chain, the first `ok=f`
      and the second `ok=t`, with the successful one's tokens
- [ ] the retry counts against the job's model-call budget — a test asserts the chain refuses to
      exceed `AI_MAX_MODEL_CALLS_PER_JOB`
- [ ] the retry count is **configuration** (a setting, e.g. `AI_CHAIN_MAX_ATTEMPTS=2`), not a
      constant buried in the chain — and the default is **one** retry
- [ ] **both** chains get it: the profile chain and the requirements chain — a test for each
- [ ] the live test is skipped without a key; with a key, the live chains pass **five times in a
      row** — and the live test asserts **no more** than that (the model is not deterministic)
- [ ] the chain's public signature and its return type do not change — the callers (T-029b's
      pipeline, the tests) need no edit
- [ ] the existing chain tests still pass **unchanged** — the strictness tests (a quote that is not
      in the document, a claim the quote does not support, a number the quote does not state) must
      still fail the same way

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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
