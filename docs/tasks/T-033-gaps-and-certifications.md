# T-033 · The gaps + the required-vs-preferred certifications + the report row

- status: ready
- quest: Q3
- depends: T-031, T-032
- owner: -
- updated: 2026-11-12
- files: apps/ai/app/analysis/**, apps/ai/app/scoring/**, apps/ai/alembic/**, apps/ai/app/db/models.py, apps/ai/tests/analysis/**

## Goal

The match table and the score become a **report**: the gaps the candidate has to close, the
certifications the job demands (and which of them the candidate holds), and the whole payload
written to the `analyses` row in the shape the API promises.

## Context you need

- The report shape is **fixed** in [`docs/API.md`](../API.md) §4 — `job_id`, `score`, `band`,
  `factors`, `matched`, `missing`, `excess`, `certs_required`, `certs_missing`, `learning_plan`,
  `tips`, `fit_summary`, `low_confidence`, `failed_checks`, `models`, `created_at`. The api serves it
  verbatim from `analyses.payload`.
- The table is `analyses` ([`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2) — **AI-owned**, so it goes
  in the **ai service's** migration (`alembic_version_ai`, `AD-012`).
- The score and its factors come from T-032; the match table from T-031.
- **The match table has FOUR buckets** (T-031): `matched`, `missing`, **`unmapped`** and `excess`.
  `missing` is the **gap list**; `unmapped` is a requirement the catalogue cannot resolve — a
  **question, not a gap**, so it is reported *beside* the gaps and never inside them.
- **A gap without evidence fails the gate** — so every gap carries the **JD's span**. The evidence
  is not decoration; it is the thing the gate checks.
- The certifications: the JD names them (the requirements chain's certifications), the catalogue
  knows what they are (`skill_catalog.certs`), and the profile knows what the candidate holds
  (the profile chain's certifications). The report says **required vs preferred**, with a source.
- The learning plan (`learning_plan`) is T-034's — write the row with an empty plan and fill it in
  the next task, or land T-034 before T-033. **Say which you did.**
- **The matcher (T-031) is ready but nothing calls it yet.** `services/pipeline.py` still stops
  after the requirements artefact. **This task owns the wiring** — it is the task that makes the
  report, so the pipeline is where the matcher, the scorer and the report builder meet.
- **The score's coverage denominator counts the RESOLVABLE required requirements only** (T-032) — an
  unmapped requirement is not a missing skill. The report shows the unmapped ones as a question.
- **`seniority_delta` has no producer yet.** T-032's scorer takes it as an input (-1 / 0 / +1) and
  refuses anything else. **This task supplies it**: a small **committed title ladder in code** — a
  table of the words a title uses (`intern`, `junior`, `mid`, `senior`, `staff`, `lead`,
  `principal`, `head`, `director`) mapped to levels. The delta is the JD's required level minus the
  candidate's highest role level, clamped to -1 / 0 / +1, and **0** when either side states no
  title. It is a table, not a model call: the report must be able to say *why* the candidate is
  under-level.
- **The gaps carry the catalogue's `importance`** (`docs/API.md` §4 shows it on every `missing`
  entry) and the gaps are ordered by it, **most important first**. That is what `importance` is
  for — `docs/PLAN.md` §5's formula does **not** weigh it, so the score and the ordering are two
  separate things.

## Done when

- [ ] `docker compose exec ai pytest -q tests/analysis` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `docker compose exec ai alembic upgrade head && docker compose exec ai alembic current` → the
      `analyses` revision applied in `alembic_version_ai`; `downgrade base` → `upgrade head` → both
      directions work
- [ ] `\d analyses` → the columns of `DATA_MODEL.md` §2, with `payload` as `jsonb`
- [ ] the report payload matches **the shape in `API.md` §4 exactly** — a test compares the keys it
      produces with the keys the contract lists (the contract wins; say so in the report if they
      differ)
- [ ] **every gap cites the JD span that requires it** — a test asserts that each entry in `missing`
      has a JD evidence span, and that the span's text really contains the requirement
- [ ] the **certifications** are marked **required** or **preferred**, each with a source (the JD span
      for a requirement, the catalogue for the details), and the ones the candidate holds are
      separated from the ones they are missing
- [ ] every gap carries the catalogue's **`importance`** and the gaps are ordered by it, **most
      important first** — a test asserts the order is descending
- [ ] the **`seniority_delta`** the scorer used is **derived, not assumed**: the title ladder is
      committed data, the delta is the JD's level minus the candidate's, clamped to -1/0/+1, and it
      is **0** when either side states no title — a test covers all three cases
- [ ] the score's **coverage denominator** excludes the unmapped requirements — the report's
      `required_coverage` matches the scorer's factor exactly
- [ ] `certs_required` and `certs_missing` are **disjoint** and together cover every certification
      the JD names
- [ ] `matched`, `missing` and `excess` are **disjoint and complete** — the same invariant the
      matcher guarantees, checked again on the report
- [ ] the score and the band come from T-032 **unchanged** — the report copies them, it does not
      recompute them
- [ ] `fit_summary` and `tips` are **filled by the model** (the manager writes the narrative) but the
      score, the band and the factors in the same payload are the computed ones — the narrative may
      never contradict them
- [ ] the `analyses` row is written **once** per job and its `payload` is the exact object the API
      returns — a test reads the row back and compares it with the served payload
- [ ] the row carries **no document text** outside `payload` — the columns are ids, counts and
      scores
- [ ] `GET /admin/jobs/{id}` shows the report's id and score, not the whole payload (it is a
      diagnostic view, not a data dump)
- [ ] **the pipeline runs the whole thing**: `services/pipeline.py` calls the matcher (T-031), then
      the scorer (T-032), then this report builder — so a job's artefacts include the **match
      table** next to the parsed text, the profile and the requirements, and the `analyses` row is
      written by the job itself. **This task owns the wiring**, because it is the task that makes
      the report: the worker on T-031 could not touch `services/pipeline.py`
- [ ] the end-to-end check runs against the **running stack**: a session → an upload → a JD → the job
      finishes `done` → the artefacts on disk include the match table → the `analyses` row exists and
      its `payload` is the object `GET /api/v1/jobs/{id}/result` returns

## Files you may touch

- `apps/ai/app/analysis/**` (the report builder, the narrative call)
- `apps/ai/app/scoring/**` (read-only)
- `apps/ai/app/db/models.py` (the `analyses` model)
- `apps/ai/alembic/**` (the `analyses` revision)
- `apps/ai/app/services/pipeline.py` (the wiring — call the matcher, then the scorer, then this)
- `apps/ai/tests/analysis/**`

## Do not touch

- `apps/api/**` — the api serves `analyses.payload` verbatim; it must not reshape it.
- `apps/ai/app/matching/**` (T-031), `apps/ai/app/catalog/**` (T-030).
- `apps/ai/app/llm/**` (T-020) — use the caller; do not call the provider directly.
- `docs/API.md` §4 — the contract is fixed; report a mismatch, do not change the shape.
- The pinned dependency versions.

## Notes / gotchas

- **The narrative cannot contradict the numbers.** The model writes `fit_summary` and `tips`; the
  score, the band and the factors are computed. If the model says "you are a strong match" and the
  band is `weak`, that is a defect — the prompt must tell the model the band and the factors it is
  writing about, and the gate checks the shape, not the prose.
- **`tips` are aimed at the gaps** — a tip that names a skill the report does not list as missing is
  noise. The prompt gets the gaps; it does not get the document.
- **A certification the JD does not name is not a requirement** — even if the catalogue knows it.
- **The evidence spans are the fragile part.** A span that does not contain the requirement fails the
  gate (T-035) and the report ships with `low_confidence`. Check the spans here, where you can see
  them, rather than in the gate.
- **One row per job.** Re-running the analysis writes a new row (or overwrites it deliberately) —
  say which in the report.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
