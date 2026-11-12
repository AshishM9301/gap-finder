# T-024 · Chain: extract the candidate profile (structured output, every claim cited)

- status: done
- quest: Q2
- depends: T-020, T-021
- owner: s-20261110-1200
- updated: 2026-11-10 15:35
- files: apps/ai/app/chains/**, apps/ai/app/prompts/**, apps/ai/app/schemas/**, apps/ai/tests/chains/**, apps/ai/app/observability/**

## Goal

The parsed document becomes a **structured candidate profile** — skills, roles, years of
experience, education, certifications — and **every field cites the span of the document it came
from**. The output is a validated object, not prose, so the matcher and the gate can rely on it.

## Context you need

- The profile shape is in [`docs/GLOSSARY.md`](../GLOSSARY.md) and the pipeline in
  [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) §5 — `extract_profile (chain, worker) document →
  Profile{skills, roles, years, education, certs}`.
- **Structured output** — `with_structured_output(PydanticModel)` on a chain, or
  `create_agent(..., response_format=Model)`. The validated object is what the deterministic gate
  checks; the model cannot invent a field (`docs/research/03-langchain-v1.md`).
- The provider layer (T-020) gives you a configured client per role; the parsers (T-021) give you
  the text and its metadata.
- The **evidence rule** is the point of this task: a claim without a source span is a defect
  (`docs/AGENT_PROTOCOL.md` §5). The self-check gate in Q3 checks it, so build it in now.
- The chain steps are **code, not agents** — the agent is for one thing only (the learning plan).

## Done when

- [x] `docker compose exec ai pytest -q` → `74 passed, 3 skipped` (the profile chain: `9 passed, 1 skipped`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] the chain turns parsed documents into a **validated `CandidateProfile`**; a malformed or half-filled response is a hard `ProfileExtractionError`, never prose
- [x] the profile carries skills, roles, years, education and certifications, each with `Evidence` (artifact, span, char offsets, page)
- [x] every skill cites a span that actually contains it (test slices the document by the offsets)
- [x] a field with no evidence is rejected by the chain's own validation (test)
- [x] deterministic shape: two runs with the same stub produce identical profiles (test)
- [x] the model call is recorded in `llm_calls` — model, tokens, cost, latency, ok (test)
- [x] the prompt version is recorded with the result: `profile.prompt_versions == {"profile": "p1"}`
- [x] no document text in logs or error messages; citations/quotes are never echoed in errors (tests)
- [x] long documents are truncated to `PROFILE_MAX_CHARS` with a `document_truncated:<removed>` warning (test)
- [x] the suite runs with stubbed models and no network (dead-proxy run also green)
- [x] live extraction: **no key in the environment** — the live test is skipped, not faked

## Files you may touch

- `apps/ai/app/chains/**` (the profile chain)
- `apps/ai/app/prompts/**` (the prompt text and its version)
- `apps/ai/app/schemas/**` (the Pydantic models)
- `apps/ai/tests/chains/**`
- `apps/ai/app/observability/**` (the prompt-version bookkeeping)

## Do not touch

- `apps/api/**`, `apps/ai/app/parsers/**` (T-021), `apps/ai/app/retrieval/**` (T-022),
  `apps/ai/app/queue/**` (T-023), `apps/ai/app/llm/**` (T-020).
- The pinned dependency versions.

## Notes / gotchas

- **The schema is the contract.** A field the model cannot produce must not be in the schema; a
  field the schema demands must be produced. Validation failures are errors — the chain must not
  return a half-filled object.
- **Evidence is a span, not a quote of everything.** The span points at where the claim lives; the
  claim's text may be normalised. A test that greps the span for the claim is how you know the
  citation is real.
- **Years of experience is a number with a source** — "5 years" must come from somewhere in the
  document (dates, or an explicit statement), and the source says which.
- **A certification that is not in the document is not in the profile.** The model must not guess.
- **MiniMax ignores `temperature`** — determinism comes from the schema and the rules, not from the
  sampling. The test stubs the model anyway.
- **Prompt versions matter.** The text of the prompt is a versioned artifact (`{profile: "p1"}`),
  and changing it must be a visible change — that is what makes a regression diagnosable later.
- **The document text is user content**: it goes into the model call and nowhere else. Not into a
  log, not into an exception, not into an event payload.
- Keep the chain **a chain**: a fixed sequence of steps with a validated output. It is not an agent
  and it does not plan.

## Research notes

- **Live run (2026-11-12, OpenRouter): the number rule must accept a spelled-out number.** A CV
  that says *"Python engineer with five years of experience"* was **rejected** by the chain's
  `require_number` — the rule demanded a *digit*. Only a live run finds this: the stubbed tests all
  used "8 years". `require_number` now accepts a number written as a word (`five`) as well as a
  digit (`5`), and for a *claimed* number the quote must contain that number in either form. **The
  live test `test_a_live_extraction_produces_evidence` now passes.**
- **The live tests are non-deterministic** — the model's output varies between runs, so a live
  extraction can fail intermittently (the chain refusing a quote it does not accept). The chain's
  strictness is the design (no unverified evidence); the runtime's answers are the protocol's
  `revise` decision and, later, the gate's one repair pass. The live tests must stay **out** of the
  offline CI gate — they need a key.
- The provider is now **OpenRouter** (`https://openrouter.ai/api/v1`), not MiniMax's own API — see
  `docs/research/05-minimax-reasoning-round-trip.md` for what that changed.

- **The model produces quotes, the chain computes the offsets.** `LLMProfile` asks for a verbatim
  `quote` per item; the chain finds it in the document (exact first, then case-insensitive), maps it
  to the page via the parser's `page`/`source` metadata, and returns
  `Evidence(artifact, span="chars a-b", char_start, char_end, page)`. Trusting model-generated
  offsets would be guesswork; this is verifiable.
- **Claim-in-span validation:** skill name, role title, institution and certification name must
  appear (case-insensitive) inside their quote; a years quote must contain a digit. These are hard
  errors before the profile leaves the chain.
- **A missing/empty `quote` fails Pydantic validation** (`min_length=1`), so "no evidence" is
  rejected by the chain, not deferred to the gate.
- **Structured output:** `model.with_structured_output(LLMProfile, include_raw=True)`; `include_raw`
  preserves the `AIMessage` so tokens come from `usage_metadata`. A parsing error or `parsed=None`
  is a hard `ProfileExtractionError`.
- **Recording uses T-020's writer** (`record_llm_call`), not the caller: the chain records one row
  per extraction with model, tokens, cost (env price table, 0 here), latency, ok. On a provider
  exception it records the exception **class** and raises a static message. The chain imports
  `provider_for`/`row_role` from the provider layer rather than duplicating the mapping.
- **PII:** the model input passes through `redact_text` (the same detectors as T-020). A quote that
  contains a redacted email/URL will not resolve; this is a documented corner, not a silent change.
- **Long documents are truncated, not chunked:** cut at the last paragraph/sentence/space within
  `PROFILE_MAX_CHARS` (12 000), and the result carries `document_truncated:<removed chars>`.
  Truncation is visible, never silent.
- **Prompt version** lives in `app/prompts/profile.py` as `PROFILE_PROMPT_VERSION = "p1"` and is
  returned in `CandidateProfile.prompt_versions`; T-026 writes it to `jobs.prompt_versions`.
- **Live test is `skipif` on the DeepSeek key**; this environment has none, so it is skipped.

## Work log

- 2026-11-10 s-20261110-1200: claimed; added the profile schemas (LLM + resolved), the versioned
  prompt, the chain with quote→span resolution and claim validation, truncation, PII redaction and
  `llm_calls` recording; added 10 tests (1 live, skipped).

## Report

### 2026-11-10 · worker s-20261110-1200

- changed:
  - `apps/ai/app/schemas/profile.py` (new) — LLM contract + resolved `CandidateProfile`/`Evidence`.
  - `apps/ai/app/prompts/profile.py`, `__init__.py` (new) — `PROFILE_PROMPT_VERSION = "p1"` + messages.
  - `apps/ai/app/chains/profile.py`, `__init__.py` (new) — `extract_profile`, quote→span resolution, claim checks, truncation, recording.
  - `apps/ai/app/schemas/__init__.py` (new).
  - `apps/ai/app/core/config.py` — `profile_max_chars`.
  - `apps/ai/tests/chains/test_profile.py` (new) — 10 tests.
- verified:
  - `pytest -q tests/chains` → `9 passed, 1 skipped`; full suite → `74 passed, 3 skipped`; the suite
    also passes with dead HTTP/HTTPS/ALL proxies.
  - `ruff check .` → clean; `ruff format --check .` → `64 files already formatted`.
  - tests prove: validated output; every skill span contains the skill; empty evidence rejected;
    out-of-document quote rejected (error echoes no quote); claim-not-in-span rejected; deterministic
    shape; one `llm_calls` row with tokens/cost; provider failure row with the class only;
    `prompt_versions == {"profile":"p1"}`; truncation warning.
- issues:
  - The live extraction is skipped (no key), not faked.
  - PII-redacted quotes cannot resolve (documented).
  - The profile is not yet persisted by a job; T-026 wires `extract_profile` into the worker and
    writes `prompt_versions` to the job row.
- next: T-025 (requirements chain) and T-026 (wire both chains into the worker + persisted artefacts).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-10 · manager s-20261110-1535
- verdict: **accepted**
- checked: the worker's suite **plus an independent probe** the manager wrote and ran inside the ai
  container (**24 checks, 0 failures**).
  - `pytest -q tests/chains` → `9 passed, 1 skipped` (the live extraction — no key, skipped, not
    faked); the full ai suite → `74 passed, 3 skipped`, and the same with dead proxies → **no test
    touches the network**. `ruff check .` → clean; `ruff format --check .` → `64 files already
    formatted`.
  - **The happy path**: the skill is extracted, and its evidence points at **exactly the quote** in
    the document — the manager read `text[char_start:char_end]` and it *is* the quoted text
    (`'PostgreSQL and Redis.'`); the span label matches the offsets (`chars 69-90`), the page is
    resolved to **1**, the years are extracted (**8.0**), and `prompt_versions == {"profile": "p1"}`.
  - **The ledger**: **exactly one** `llm_calls` row for the extraction, carrying the tokens
    (321/123), `ok=true` and the step `extract_profile`.
  - **A quote that is not in the document** → refused with *"The model cited evidence that is not in
    the document."* — and **the quote is never echoed** (the manager planted a marker in the quote
    and it did not appear in the error).
  - **A claim that is not in its quote** → refused (*"The cited evidence does not support the
    claim."*).
  - **An empty quote** → rejected by the schema (*"The model did not return a valid profile."*).
  - **A provider failure** → refused with a static message that carries **no provider detail**, and
    the row is `ok=false` with the error **class only** (`'RuntimeError'`) and **no key**.
  - The model input is the **redacted** document ✓.
- notes:
  - **The central design decision is the right one, and the manager checked it closely: the model
    produces a verbatim quote and the chain computes the offsets.** Model-generated offsets would
    be guesswork; here the chain searches the document (exact, then case-insensitive), maps the
    match to a page, and returns `Evidence(artifact, span, char_start, char_end, page)`. The
    manager verified the span against the document text directly.
  - **The chain's page assembly uses the same `"\n\n"` join as the parser**, so the offsets index
    the *parser's* assembled text and a claim can be pointed back at the document the user uploaded.
  - **A failure never carries the document.** The quote-not-found error is a fixed sentence, the
    provider error is re-raised as a static message with `from None` (no chained exception text),
    and the ledger stores the exception **class**. The manager checked all three.
  - **One documented corner, accepted:** a quote containing a redacted email or URL will not
    resolve — the model sees the redacted text and the chain searches the original. The chain
    **refuses** rather than citing a span that does not exist, which is the right failure. The
    worker documented it instead of hiding it.
  - **Long documents are truncated, not chunked** — cut at the last paragraph/sentence/space within
    `PROFILE_MAX_CHARS` (12 000) and the removal is reported as
    `document_truncated:<n chars>`. Truncation is visible, never silent ✓.
  - **Not yet done (by design):** the profile is not persisted by a job — T-026 wires the chain
    into the worker and writes `prompt_versions` to the job row.
- next: **T-025** (the JD chain) is the sibling task and can start now; **T-026** (the runtime
  protocol) wires this chain into the worker.
