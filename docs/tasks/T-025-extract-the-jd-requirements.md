# T-025 · Chain: extract the JD requirements (structured output, every claim cited)

- status: ready
- quest: Q2
- depends: T-020, T-021
- owner: -
- updated: 2026-11-08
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

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] the chain turns a **parsed JD** into a **validated** requirements object — an invalid response
      is a **hard error**, not prose that happens to look right
- [ ] the requirements carry: the skills, the minimum years, the **required vs nice-to-have** flag,
      and the certifications — each with its **evidence** (the span of the JD that demands it)
- [ ] **every requirement cites a span that actually contains it** — a test uses a JD with a known
      requirement ("3+ years of Python") and asserts the cited span contains that text
- [ ] **required vs preferred is read from the JD's own words** — "required", "must have",
      "nice to have", "preferred" — and a test asserts a requirement worded as *nice to have* comes
      back as **not required**
- [ ] a requirement with **no evidence is rejected** by the chain's own validation (a test asserts
      it)
- [ ] the model call is **recorded** in `llm_calls` — model, tokens, cost, latency, ok
- [ ] the **prompt version** is recorded with the result (`{requirements: "p1"}`)
- [ ] the chain **never logs the JD text** and never puts it in an error message
- [ ] a **long JD** is handled: the text is chunked or truncated to the model's window with a
      recorded warning (never silently) — the report says how
- [ ] the chain works **without a network** in the test suite: the tests stub the model
- [ ] **only with a key**: one live extraction of a small JD succeeds and produces requirements with
      evidence. **If the env has no key, say so and do not fake it**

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
