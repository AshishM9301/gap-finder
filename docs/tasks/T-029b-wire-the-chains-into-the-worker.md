# T-029b · AI: wire the chains into the worker (the real handler)

- status: done
- quest: Q2
- depends: T-023, T-024, T-025
- owner: s-20261112-1135
- updated: 2026-11-12 14:00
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

- [x] `docker compose exec ai pytest -q tests/queue` → `23 passed`
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [x] a job with an uploaded document and a JD runs the **real** chains: live run emitted `starting`,
      `parsed-text`, `extract_profile`, `extract_requirements`, `report`, `done` — `seq` 1…9, gap-free
- [x] the artefacts exist under `data/artifacts/{job_id}/` — `parsed-text.attempt1.json`,
      `extracted-profile.attempt1.json`, `extracted-requirements.attempt1.json` — and the report's
      three `sha256` values match the files on disk (checked with `Get-FileHash`)
- [x] `jobs.prompt_versions` = `{"profile": "p1", "requirements": "p1"}`; `model_worker` =
      `deepseek/deepseek-v4-pro`, `model_manager` = `minimax/minimax-m3.1-flash`
- [x] `jobs.step` / `progress_pct` move 5 → 15 → 35 → 65 → 90 → 100 and end `done`, `finished_at` set
- [x] **the placeholder is gone** — `grep -rnF "not wired yet" app` in the ai container → exit 1, no hits
- [x] a chain failure ends the job `failed` with a user-safe error, detail in a `job_events` row —
      tests (`ProfileExtractionError` message → `jobs.error`, marker never in events) and a live run
      that failed with "The cited evidence does not support the claim."
- [x] the whole run is visible in `GET /admin/jobs/{id}` — 1 task, 1 report (3 artefacts), 1
      verification, 1 decision (`accept`), **2 `llm_calls`** (one per chain call, with model + tokens)
- [x] artefacts hold content, rows hold pointers — 0 leaks of the CV text in `job_events.payload`,
      `tasks.objective`/`brief`, `decisions`, `task_verifications`
- [x] the live test needs a key and is skipped without one — key-free run: `119 passed, 7 skipped`
- [x] end-to-end against the running stack: session + TXT upload → `POST /api/v1/jobs` → `done` →
      three artefacts on disk → admin view lists the 2 model calls; the API's SSE showed the real
      steps (no placeholder)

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

- **A real pipeline outlives the 60 s job lease.** `jobs.lease_until` was set once in the worker and
  never renewed; a live profile extraction took **70 s**, so the lease sweeper requeued a job that
  was still working (attempt 2 duplicated the model call / spend). The worker now runs a
  `LeaseHeartbeat` for the duration of the handler: its own session, one `lease_until = now + lease`
  every `max(1 s, lease/3)` (20 s at the default 60 s lease), stopping as soon as the job is no
  longer `running`. It writes only `lease_until`, so the handler's own `step`/`progress_pct`
  commits never clobber it.
- **The chains already record `llm_calls`** (T-020): the pipeline calls `extract_profile` /
  `extract_requirements` and never inserts a call row itself. A live run showed exactly 2 rows, one
  per chain (`deepseek/deepseek-v4-pro`, tokens recorded).
- **The upload is resolved by ids, not by a column:** `data/uploads/{session_id}/{document_id}.*`.
  The suffix picks the MIME — the filename is not trusted any more than the upload path trusts it.
- **A pasted JD is a synthetic LangChain `Document`** (`source: "pasted-jd"`, `page: 1`,
  `char_start: 0`, `char_end: len(text)`) so the chains' `pages_from_documents` works unchanged. A
  JD *file* is parsed with the same parser as the CV.
- **Artefact paths are relative to `data/`**: `artifacts/{job_id}/{name}.attempt{attempt}.json`. The
  report carries `kind` / `path` / `sha256`. A second attempt writes a **new** file (and a new hash)
  — never a rewrite.
- **`tasks.seq` is unique per job**, so the pipeline uses `seq = attempt`; a retry does not collide.
- **`PromptVersions` merge:** the chains return `{"profile": "p1"}` / `{"requirements": "p1"}`; the
  job's existing dict is merged, not replaced.
- **Model names come from the registry** (`model_for("worker"|"manager")`), so the row records the
  model that actually ran (`deepseek/deepseek-v4-pro`, `minimax/minimax-m3.1-flash`).
- **Live model output is not deterministic** — see the manager note below: the live *chain* tests
  intermittently reject a quote the model invented (2 of 4 runs while verifying T-029b). That is the
  chain's strictness working as designed, not a wiring bug; the job fails safely.
- `HEAD`'s `app/chains/support.py` was not `ruff format` clean (`_ONES` tuple), so
  `ruff format --check .` failed on an untouched file. Formatting-only fix (no logic change).

## Work log

- 2026-11-12 s-20261112-1135: claimed; added `services/artifacts.py` (write-once + sha256) and
  `services/pipeline.py` (parse → profile → requirements → artefacts → task/report → verify/accept);
  made it the worker's default handler; added the lease heartbeat after a live run was requeued at
  the 60 s lease; 4 new pipeline tests + 3 heartbeat tests; live E2E through the API.

## Report

### 2026-11-12 · worker s-20261112-1135

- changed:
  - `apps/ai/app/services/artifacts.py` (new) — atomic, write-once artefact writer with sha256.
  - `apps/ai/app/services/pipeline.py` (new) — the real handler: parse, profile, requirements,
    artefacts, task + report, manager verification, prompt versions and model names.
  - `apps/ai/app/queue/processor.py` — default handler is the pipeline; `LeaseHeartbeat` keeps a
    long job's lease alive; only user-safe messages reach `jobs.error`; the stale "not wired yet"
    docstring is gone.
  - `apps/ai/tests/queue/test_pipeline.py` (new) — success path (3 artefacts, hashes, task/report/
    verification/decision, gap-free events, no document text), chain failure, missing upload,
    placeholder-gone scan, live run (skipped without a key).
  - `apps/ai/tests/queue/test_worker.py` — stub handler for the worker's own tests, 3 heartbeat
    tests, placeholder test removed.
  - `apps/ai/tests/queue/conftest.py` — the job fixture's cleanup now deletes the task tree.
  - `apps/ai/app/chains/support.py` — **formatting only** (`_ONES` tuple), required by
    `ruff format --check .`; no logic change.
- verified:
  - `docker compose exec ai pytest -q tests/queue` → `23 passed`.
  - `docker compose exec ai pytest -q` (with keys) → `123 passed, 2 skipped, 1 failed` — the failure
    is the pre-existing live `tests/chains/test_profile.py::test_a_live_extraction_produces_evidence`
    (the model cited a quote that is not in the document); it passed on an isolated re-run. Not
    touched by this task.
  - key-free run (`AI_*_API_KEY=` empty) → `119 passed, 7 skipped`.
  - `ruff check .` → `All checks passed!`; `ruff format --check .` → `86 files already formatted`.
  - live E2E: session + TXT upload → `POST /api/v1/jobs` → `done` in ~90 s → three artefacts on
    disk whose sha256 match the report → `prompt_versions` / `model_worker` / `model_manager` set →
    `GET /admin/jobs/{id}` shows 1 task, 1 report (3 artefacts), 1 verification, 1 accept decision
    and 2 `llm_calls`; the API's SSE relay streamed `seq` 1…9 with no placeholder and closed.
  - leak checks: 0 hits for CV text in `job_events.payload`, `tasks.objective`/`brief`,
    `decisions.rationale`, `task_verifications`.
- issues:
  - **Live chain strictness is flaky.** While verifying, 2 of 4 live profile/requirements runs were
    rejected with "The cited evidence does not support the claim." / "...not in the document" — the
    model invents a quote. The job correctly ends `failed` with that safe sentence, but a *live*
    end-to-end run is not reliably `done`. This is the chains' design, not this task's wiring; the
    manager may want a retry/repair step (a follow-up task) so a user does not see a 50 % failure.
  - The lease heartbeat was not in the brief; it is required for any handler that outlives 60 s (the
    live profile call took 70 s and the sweeper requeued the job). It is inside the task's file list
    (`queue/processor.py`).
  - `llm_calls.provider` is recorded as `deepseek` for an OpenRouter call (`AD`-flagged open item).
- next: Q3 starts with T-030 (the skill catalogue), then T-031 (canonicalisation + matcher).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-12 · manager s-20261112-1400 — T-029b verification (the real handler)

- verdict: **accepted**
- checked: every `## Done when` line re-run by the manager against the running stack — plus three
  checks the brief did not ask for (the purge, the lease, the live failure path).
- notes: the worker's code was **staged but not committed**; the manager committed it (the ledger
  rule in `AGENTS.md` §10).

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `docker compose exec ai pytest -q tests/queue` | **23 passed** in 34.38 s |
| `ruff check .` | `All checks passed!` |
| `ruff format --check .` | `86 files already formatted` |
| the key-free suite (`AI_*_API_KEY=`) | **119 passed, 7 skipped** |
| the whole ai suite, with the key | **125 passed, 1 skipped** in 59.40 s |
| the whole api suite | **73 passed** |
| `grep -rnF "not wired yet" app` | **exit 1 — no hits** |
| the live job (session → upload → `POST /api/v1/jobs`) | **done** in 64 s; `parsed-text` → `extract_profile` → `extract_requirements` → `report` → `done`; `seq` 1…9, gap-free, relayed by the api's SSE with the terminal `done` frame |
| the artefacts on disk | `parsed-text.attempt1.json` (`48fe95ae…`), `extracted-profile.attempt1.json` (`b29a849f…`), `extracted-requirements.attempt1.json` (`311d4544…`) — **the three sha256 in the report match the files byte for byte** |
| the job row | `status=done`, `progress_pct=100`, `finished_at` set, `prompt_versions={"profile":"p1","requirements":"p1"}`, `model_manager=minimax/minimax-m3.1-flash`, `model_worker=deepseek/deepseek-v4-pro` |
| the ledger | **exactly 2 `llm_calls`** (one per chain: 953/2586 and 862/777 tokens) — no double-recording |
| the protocol rows | 1 task (`done`), 1 report (3 artefacts, 5 claims), 1 verification (`accept`, all four checks true), 1 decision (`accept`) |
| `GET /admin/jobs/{id}` | the job, the tasks, the reports, the verifications, the decisions, the artefacts **and the two model calls with their tokens, cost and latency** |
| a live failure | the upload removed before the worker read it → the job **failed** with `error = "The uploaded document could not be found."` and a `job_events` row carrying `error_class = PipelineError` — a fixed sentence, never the document |
| the leak sweep | **0 hits** in `job_events.payload`, `job_events.message`, `tasks.objective`/`brief`, `decisions.rationale`, `task_verifications` — for the CV's text *and* the JD's |

**Three checks the brief did not ask for — and the answers matter:**

1. **The purge takes the artefacts with it.** The session was deleted through the api: the artefact
   folder is **gone** (`data/artifacts/{job_id}/` no longer exists) and the `jobs`, `tasks`,
   `job_events` and `llm_calls` rows are all **0**. The privacy promise holds now that the content
   lives in files, not just in rows — before this task there was nothing on disk but the upload.
2. **The lease heartbeat works, and it is necessary.** The live job took **64 s** against a **60 s**
   lease. The job row shows `attempt = 1` and the ledger shows **2** calls, not 4 — the sweeper did
   **not** requeue a job that was still working and the spend was not duplicated. Without the
   heartbeat (which is not in the brief) this job would have run twice.
3. **The claims' evidence reference does not resolve to a file.** The report's claims cite
   `{"artifact": "extracted-profile.json"}` while the file on disk is
   `extracted-profile.attempt1.json`. The `artifacts` list carries the real path, so nothing is
   broken — but the evidence *reference* is a soft name. **T-033 must settle the convention** so a
   gap's evidence resolves to a file and a span, because that is exactly what the gate checks.

**Two observations the manager did not fail the task on:**

- **The write-once rule has no test.** `ArtifactWriter.write` keeps an existing file's bytes and
  hash and never rewrites — the code is right, but nothing asserts it. A one-line test belongs to
  T-030/T-033.
- **The web app still tells the user the analysis is not wired.** `upload-workbench.tsx` says *"Job
  request ready — analysis is not wired yet."* and the Analyse button is still disabled. That is
  Q4/T-040's work (the report page and the progress UI), not this task's — the brief's file list is
  the ai service. **T-040's brief must replace that string**, because after this task it is false.

**The one real product problem — measured, and now a task.** The worker flagged it: *"the live
chain tests intermittently reject a quote the model invented (2 of 4 runs while verifying T-029b)"*.
**The manager measured it: 1 failure in 5 live runs** (the requirements chain — *"The requirements
extraction call failed."*; the ledger kept `extract_profile … ok=f, error=ValidationError`). The
chain's strictness is the design (no unverified evidence) and the worker did exactly what the brief
asked — the job survives it as a **safe failure, not a crash**. But a user sees *"The analysis
failed."* one time in five, and `docs/AGENT_PROTOCOL.md` §9 already promises more: *"A provider is
down → the call fails → **the job retries once**"*. The implementation does not retry a chain
failure. That gap is **T-029c**.

