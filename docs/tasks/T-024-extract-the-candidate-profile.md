# T-024 · Chain: extract the candidate profile (structured output, every claim cited)

- status: ready
- quest: Q2
- depends: T-020, T-021
- owner: -
- updated: 2026-11-08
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

- [ ] `docker compose exec ai pytest -q` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] the chain turns a **parsed document** into a **validated** profile object — the Pydantic model
      is the output type, and an invalid response is a **hard error**, not prose that happens to
      look right
- [ ] the profile carries: the skills, the roles, the years of experience, the education and the
      certifications — each with its **evidence** (the artifact name and the character range or the
      line it came from)
- [ ] **every skill cites a span** that actually contains it — a test takes a document with a known
      skill, extracts it, and asserts the cited span contains that text
- [ ] a field with **no evidence is rejected** by the chain's own validation (not by a later task) —
      a test asserts it
- [ ] the chain is **deterministic in its shape**: the same document produces the same profile
      fields (the model may phrase a summary differently, but the skills, the roles and the years
      must not drift between runs — the test runs it twice with a stubbed model)
- [ ] the model call is **recorded** in `llm_calls` — model, tokens, cost, latency, ok (T-020's
      writer)
- [ ] the **prompt version** is recorded with the result (`{profile: "p1"}`) so a later change can be
      diffed against it
- [ ] the chain **never logs the document's text** and never puts it in an error message; the error
      says what failed, not what the document said
- [ ] a **long document** is handled: the text is chunked or truncated to the model's window with a
      recorded warning (never silently) — the report says how
- [ ] the chain works **without a network** in the test suite: the tests stub the model
- [ ] **only with a key**: one live extraction of a small document succeeds and produces a profile
      with evidence. **If the env has no key, say so and do not fake it**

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
