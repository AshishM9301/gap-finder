# T-029b · AI: wire the chains into the worker (the real handler)

- status: ready
- quest: Q2
- depends: T-023, T-024, T-025
- owner: -
- updated: 2026-11-12
- files: apps/ai/app/queue/processor.py, apps/ai/app/agents/**, apps/ai/app/services/**, apps/ai/tests/queue/**, apps/ai/app/core/config.py

## Goal

The worker stops pretending. A job runs the **real** pipeline — parse the document, extract the
candidate profile, extract the JD's requirements — writes the artefacts, records the prompt versions
and the models that ran, and finishes with a result the manager can verify. Today the handler emits
*"The analysis pipeline is not wired yet."* and calls it a day.

## Context you need

- The pieces exist and are verified: the parser (T-021), the chunker (T-022), the two chains
  (T-024/T-025), the runtime protocol (T-026). You are **wiring**, not rebuilding.
- The artefact kinds are in [`docs/AGENT_PROTOCOL.md`](../AGENT_PROTOCOL.md) §9:
  `parsed-text`, `extracted-profile`, `extracted-requirements`. The files live under
  `data/artifacts/{job_id}/` and are written **once** and hashed.
- The job row has the columns for this: `model_manager`, `model_worker`, `prompt_versions`
  ([`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2), plus `step` and `progress_pct` for the progress.
- The chains return their own prompt versions (`{"profile": "p1"}` / `{"requirements": "p1"}`) —
  merge them into `jobs.prompt_versions`.
- The chains record their calls in `llm_calls` themselves (T-020). **Do not record them twice.**
- The chain failures are user-safe: `ProfileExtractionError` / `RequirementsExtractionError` with a
  fixed message. That message is what the job's `error` may carry — never the document's text.
- **The provider is OpenRouter now** (`https://openrouter.ai/api/v1`) — see
  [`docs/research/05-minimax-reasoning-round-trip.md`](../research/05-minimax-reasoning-round-trip.md).

## Done when

- [ ] `docker compose exec ai pytest -q tests/queue` → all pass, and the count is printed in the report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] a job with an uploaded document and a JD runs the **real** chains: the worker emits a
      `parsed-text` step, an `extract_profile` step and an `extract_requirements` step, and the
      `job_events` show them in order with a gap-free `seq`
- [ ] the artefacts exist under `data/artifacts/{job_id}/` — the parsed text, the profile and the
      requirements — and each is referenced from the task report with its **sha256**
- [ ] `jobs.prompt_versions` holds `{"profile": "p1", "requirements": "p1"}` and
      `jobs.model_manager` / `jobs.model_worker` name the models that actually ran
- [ ] `jobs.step` and `jobs.progress_pct` move through the steps and end at 100
- [ ] **the placeholder is gone** — grep for "not wired yet" in `apps/ai/app` → 0 hits
- [ ] a chain failure ends the job `failed` with a **user-safe** error, and the detail is in a
      `job_events` row — never the document's text, never the JD's text
- [ ] the whole run is visible in `GET /admin/jobs/{id}` — the tasks, the reports, the decisions and
      the **model calls** (one `llm_calls` row per model call, with the model, the tokens and the cost)
- [ ] the artefacts hold the **content** and the rows hold **pointers** — no document text in
      `job_events`, in `tasks.objective` or in a decision's rationale
- [ ] **the live test needs a key** and is skipped without one — the offline suite passes with no key
- [ ] the end-to-end check runs against the running stack: upload → `POST /api/v1/jobs` → the job
      finishes `done` → the artefacts are on disk → the admin view lists the model calls

## Files you may touch

- `apps/ai/app/queue/processor.py` (the handler)
- `apps/ai/app/agents/**` (the orchestration the handler drives)
- `apps/ai/app/services/**` (the artefact writer)
- `apps/ai/tests/queue/**`
- `apps/ai/app/core/config.py`

## Do not touch

- `apps/api/**` — the api is a relay; it must not learn about artefacts.
- `apps/ai/app/chains/**` (T-024/T-025) — the chains are done; call them, do not change them.
- `apps/ai/app/llm/**` (T-020) — the provider layer and its recording are done.
- `docs/**` except your own task file.

## Notes / gotchas

- **The chains are deterministic in shape, the model is not.** A live chain can refuse a quote the
  model produced (the chain's strictness is the design). The job must survive that as a **failure
  with a safe message**, not a crash.
- **Do not double-record the model calls.** The chains write their own `llm_calls` rows; a second
  row would double the spend and break the audit totals.
- **The artefacts are written once.** A corrected artefact is a new file with a new hash — do not
  rewrite one in place.
- **The artefact folder is per job**: `data/artifacts/{job_id}/`. The session purge deletes it
  (T-028's purge already removes those folders).
- **The job's `error` is a user-safe sentence.** The detail goes in a `job_events` row.
- The job must end `done` with `finished_at` set, or `failed` — never `running`.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
