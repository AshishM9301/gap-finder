# T-025 · Chain: extract the JD requirements (structured output, every claim cited)

- status: done
- quest: Q2
- depends: T-020, T-021
- owner: s-20261110-1500
- updated: 2026-11-10 15:50
- files: apps/ai/app/chains/**, apps/ai/app/prompts/**, apps/ai/app/schemas/**, apps/ai/tests/chains/**, apps/ai/app/observability/**

## Goal

The job description becomes a **structured list of requirements** — the skills, the minimum years,
which ones are **required** and which are **nice-to-have**, and the certifications it names — with
every requirement citing the span of the JD that demands it.

## Context you need

- The requirements shape is in [`docs/GLOSSARY.md`](../GLOSSARY.md) and the pipeline in
  [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) §5 — `extract_requirements (chain) JD →
  Requirements{skills, min_years, required?, certs}`.
- **Structured output** — `with_structured_output(PydanticModel)` on a chain, or
  `create_agent(..., response_format=Model)`. The validated object is what the deterministic gate
  checks (`docs/research/03-langchain-v1.md`).
- The provider layer (T-020) gives you a configured client; the parsers (T-021) give you the text.
  **T-024 is the sibling task** — the two chains should look alike. Read its result if it is
  already done, and match its conventions.
- The evidence rule: a requirement without a source span is a defect
  (`docs/AGENT_PROTOCOL.md` §5). The Q3 gate checks it, so build it in now.
- The JD arrives as **pasted text** or as an **uploaded document** — the pipeline treats both the
  same way after parsing.

## Done when

- [x] `docker compose exec ai pytest -q` → `84 passed, 4 skipped` (chains: `19 passed, 2 skipped`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] the chain turns a parsed JD into a validated `Requirements`; an invalid response is a hard `RequirementsExtractionError`
- [x] requirements carry skills, per-skill/overall minimum years, the required/nice-to-have flag, and certifications — each with `Evidence`
- [x] "3+ years of Python" resolves to a span that contains that text (test slices the JD)
- [x] required vs preferred comes from the JD's wording: "Kafka experience is a plus" / "Docker … preferred" come back `required=false` (test)
- [x] a requirement with no evidence is rejected by the chain's validation (test)
- [x] the model call is recorded in `llm_calls` (model, tokens, cost, latency, ok)
- [x] the prompt version is recorded: `prompt_versions == {"requirements": "p1"}`
- [x] no JD text in logs or error messages (tests)
- [x] long JD → truncated at `REQUIREMENTS_MAX_CHARS` with a `document_truncated:<removed>` warning
- [x] the suite stubs the model and passes with no network (dead-proxy run green)
- [x] live extraction: **no key in the environment** — skipped, not faked

## Files you may touch

- `apps/ai/app/chains/**` (the requirements chain)
- `apps/ai/app/prompts/**` (the prompt text and its version)
- `apps/ai/app/schemas/**` (the Pydantic models)
- `apps/ai/tests/chains/**`
- `apps/ai/app/observability/**` (the prompt-version bookkeeping)

## Do not touch

- `apps/api/**`, `apps/ai/app/parsers/**` (T-021), `apps/ai/app/retrieval/**` (T-022),
  `apps/ai/app/queue/**` (T-023), `apps/ai/app/llm/**` (T-020).
- The pinned dependency versions.

## Notes / gotchas

- **The JD is the source of truth for what is required.** "3+ years of Python" is a requirement
  with a minimum of 3 years; "experience with Kafka is a plus" is a requirement that is **not**
  required. Getting this backwards changes the score, so the wording rules are explicit in the
  prompt and tested.
- **A certification named in the JD is a requirement with a source.** A certification the model
  knows but the JD does not mention is **not** in the requirements.
- **Do not normalise the skill names yet** — the matcher (Q3) does that against the catalogue.
  Extract what the JD says; canonicalisation is a later, code-owned step.
- **The schema is the contract** — a required field the model cannot produce is a schema bug, and
  a field the schema demands must always be produced.
- **MiniMax ignores `temperature`** — determinism comes from the schema and the rules, not from
  the sampling. The test stubs the model anyway.
- **The JD text is user content**: it goes into the model call and nowhere else.
- The chain is a **chain**, not an agent: a fixed sequence with a validated output.

## Research notes

- **A number in a document may be spelled out.** `require_number` now accepts "five" as well as
  "5", and — for a *claimed* number — the quote must contain **that** number, in either form. The
  live JD extraction found this: a JD that states "three plus years" was rejected by the old
  digit-only rule. See `docs/research/05-minimax-reasoning-round-trip.md`.
- **The live tests are non-deterministic** — the model's output varies, so a live extraction can
  fail intermittently (the chain refusing a quote). The chain's strictness is the design; the
  runtime's answers are the protocol's `revise` decision and the gate's one repair pass. Keep the
  live tests out of the offline CI gate.
- The provider is now **OpenRouter** (`https://openrouter.ai/api/v1`) — the base URL needs the
  `/api` prefix, and the model names are `provider/model` slugs.

- **The two chains now share `app/chains/support.py`** (pages/offsets, truncation, quote→span
  resolution, the claim checks, the `llm_calls` record). `extract_profile` was refactored onto it;
  its tests stay green, so the citation rules cannot drift between the sibling chains.
- **The model returns quotes; the chain computes offsets.** Exact match first, then case-insensitive;
  each is mapped to the page and the artifact via the parser metadata. A quote that is not in the JD
  is a hard error and is never echoed.
- **`required` is preserved from the model, and the prompt states the wording rules** ("required /
  must have / essential / minimum" vs "nice to have / preferred / a plus / bonus"). The test asserts
  the two nice-to-have lines come back `required=false`.
- **Years:** per-skill `min_years` and an optional overall `min_years` object; both needs evidence
  whose quote contains a digit (numbers only, no "three years" without a numeral).
- **The schema keeps data honest:** `min_years` is optional as a whole (no evidence needed when the
  JD states no minimum); when present, evidence is required.
- **Recording, truncation and PII follow T-024 exactly**: one `llm_calls` row per call
  (`step="extract_requirements"`), `REQUIREMENTS_MAX_CHARS` truncation with a warning, and
  `redact_text` before the provider.
- **Prompt version** `REQUIREMENTS_PROMPT_VERSION = "p1"` in `app/prompts/requirements.py`, returned
  as `prompt_versions={"requirements": "p1"}`; T-026 writes it into the job's `prompt_versions`.
- **Live test is `skipif` on the DeepSeek key**; no key here, so it is skipped.

## Work log

- 2026-11-10 s-20261110-1500: claimed; extracted shared chain support from T-024, added the
  requirements schema, prompt and chain, and 11 tests (1 live, skipped); verified both chains and
  the full suite.

## Report

### 2026-11-10 · worker s-20261110-1500

- changed:
  - `apps/ai/app/chains/support.py` (new) — shared pages/offsets, truncation, quote resolution, claim checks, ledger record.
  - `apps/ai/app/chains/profile.py` — refactored onto the shared support (behaviour unchanged).
  - `apps/ai/app/chains/requirements.py` (new) — `extract_requirements`, required flags, years, certs, evidence.
  - `apps/ai/app/schemas/requirements.py` (new) — LLM + resolved requirement models.
  - `apps/ai/app/prompts/requirements.py` (new) — `"p1"` prompt with explicit wording rules.
  - `apps/ai/app/core/config.py` — `requirements_max_chars`.
  - `apps/ai/app/chains/__init__.py`, `app/prompts/__init__.py` — exports.
  - `apps/ai/tests/chains/test_requirements.py` (new) — 11 tests (1 live, skipped).
- verified:
  - `pytest -q tests/chains` → `19 passed, 2 skipped`; full suite → `84 passed, 4 skipped`; same with
    dead HTTP/HTTPS/ALL proxies.
  - `ruff check .` → clean; `ruff format --check .` → `69 files already formatted`.
  - tests prove: validated Requirements; spans contain their claims; "3+ years of Python" resolves;
    Kafka/Docker nice-to-haves stay `required=false`; empty evidence rejected; out-of-JD quote
    rejected; claim-not-in-quote rejected; years need a numeric source; deterministic; one
    `llm_calls` row; prompt version; truncation warning; provider failure is safe.
- issues:
  - The live extraction is skipped (no key), not faked.
  - The requirements are not persisted by a job yet; T-026 wires both chains into the worker.
- next: T-026 (wire the chains into the worker and persist artefacts) and T-027 (provider spike).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-10 · manager s-20261110-1550
- verdict: **accepted** (with one manager-applied defect fix — see below)
- checked: the worker's suite **plus an independent probe** the manager wrote and ran inside the ai
  container (**31 checks, 0 failures**), **plus a regression re-run of the T-024 probe** after the
  refactor.
  - `pytest -q tests/chains` → `19 passed, 2 skipped` (21 with the manager's two regression tests);
    the full ai suite → `84 passed, 4 skipped` (86 now), and the same with dead proxies → **no test
    touches the network**. `ruff check .` → clean; `ruff format --check .` → `69 files already
    formatted`.
  - **The required / nice-to-have flags**: the manager's JD says *"Required: 3+ years of Python"*,
    *"Experience with PostgreSQL is a plus"* and *"Nice to have: Kafka and Docker"* — and the chain
    returned `Python required=True`, `PostgreSQL required=False`, `Kafka required=False` ✓.
  - The per-skill `min_years` is kept (**3.0**) and a skill with no minimum has `None` ✓; the
    overall minimum is extracted (3.0) with its own evidence ✓; the certification came back
    `required=True` ✓.
  - **The span points at the quote** (`JD[char_start:char_end]` *is* *"3+ years of Python
    experience."*) ✓ and `prompt_versions == {"requirements": "p1"}` ✓.
  - **The ledger**: exactly **one** `llm_calls` row, step `extract_requirements`, with the tokens
    (222/111) and `ok=true` ✓.
  - **The prompt states the wording rules** — the manager checked that it names *required / must have
    / essential / minimum* **and** *nice to have / preferred / a plus / bonus* ✓.
  - A quote that is not in the JD → refused and **never echoed** ✓; a claim that is not in its quote →
    refused ✓; years with no numeric source → refused ✓; a provider failure → a static message with
    the row carrying the error **class only** ✓.
  - **The T-024 regression re-run**: the manager re-ran the whole T-024 probe against the refactored
    code — **24/24, identical results** (the same spans, the same prompt version, the same error
    messages). The shared-support refactor changed **no** behaviour.
- notes:
  - **The shared `app/chains/support.py` is the right call.** The two sibling chains now share the
    page/offset assembly, the truncation, the quote→span resolution, the claim checks and the ledger
    record, so the citation rules **cannot drift** between them — and the manager proved it by
    re-running T-024's probe after the refactor.
  - **Manager fix — a real defect the worker's tests missed.** `require_number()` only checked that
    the quote contained **a** digit, not that it contained **the number the model claimed**. So a
    model could claim `min_years: 10` citing *"3+ years of Python"* and the chain would accept it
    as verified evidence — and that number is what the score uses. The manager changed the rule: when
    a value is known, the quote must contain **that** number (the per-skill `min_years` and the
    overall one), with two regression tests. The **profile** chain deliberately keeps the digit-only
    rule, because a *total* years of experience is an inference from dates and has no single source
    line — the two cases are genuinely different and now they are treated differently.
  - **The `required` flag is preserved from the model**, and the wording rules live in the prompt. The
    chain faithfully carries the model's classification and does not second-guess it — so the
    accuracy of `required` depends on the model reading the prompt. That is the honest characterisation
    of where the risk sits.
  - **Not yet done (by design):** the requirements are not persisted by a job — T-026 wires both
    chains into the worker.
- next: **T-027** (the MiniMax spike) and then **T-026** (the runtime protocol), which wires both
  chains into the worker and persists the artefacts.
