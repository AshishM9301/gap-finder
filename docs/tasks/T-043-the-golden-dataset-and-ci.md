# T-043 · The golden dataset, the offline pytest gate and CI

- status: in-progress
- quest: Q4
- depends: T-035
- owner: s-20261116-0917
- updated: 2026-11-16
- files: apps/ai/tests/golden/**, apps/ai/tests/**, apps/ai/eval/**, .github/workflows/**, scripts/eval_runner.py, docs/EVAL.md

## Goal

A change to a prompt, a model or the matcher must not make the product worse — and the build has
to **say so**. This task builds the **golden dataset** (≥ 20 labelled resume/JD pairs), a **pytest
gate** that runs **offline, with no API key**, and the **CI workflow** that runs it.

## Context you need

- **The gate must be free and offline.** A test that needs a provider key does **not** belong in the
  gate — it belongs in a nightly job. The gate runs the **deterministic** parts of the product:
  the parser, the canonicaliser, the matcher, the scorer, the planner and the gate's six checks.
- **What is already deterministic:** the matcher (T-031), the score (T-032), the report builder
  (T-033), the learning plan (T-034) and the six checks (T-035). The **chains** are the model calls
  — so the golden dataset stores the **extracted profile and requirements** (the chains' outputs)
  as fixtures, and the gate replays them.
- **The labels** are what the gate measures:
  - **match recall** — of the skills a labelled resume really has, how many the matcher finds;
  - **match precision** — of the skills the matcher reports, how many are really there;
  - **citation correctness** — of the gaps the matcher reports, how many carry a span that really
    contains the requirement (the evidence check's rule, applied to the labels);
  - **the score's stability** — the same fixture always gives the same score (the code is
    deterministic; the gate proves it).
- **The baseline is recorded**, so the gate **fails when a number drops below it**. The baseline
  file is **committed** next to the dataset, with the numbers it was taken at.
- The chains' outputs are the fixtures: a resume's parsed text, the extracted profile, the
  extracted requirements and the expected labels. **The dataset holds no real personal data** —
  it is written for this product (a made-up CV is fine).
- The pytest suite runs inside the ai container: `docker compose exec ai pytest -q`. The **live**
  tests (the ones that need a key) are skipped without one; the golden gate must be **green with
  no key at all** — that is the whole point.

## Done when

- [ ] `docker compose exec ai pytest -q` → all pass **with no API key in the environment** — and the
      count is printed in the report
- [ ] `docker compose exec ai pytest -q tests/golden` → the golden gate on its own, and it says what
      it measures
- [ ] the dataset has **at least 20 labelled pairs** — a resume (or its parsed text) with the
      JD, the extracted profile and requirements, and the expected skills, gaps and certifications
- [ ] **every pair is labelled by hand**, and the labels are in the repo (the expected skills, the
      expected gaps, the expected certifications) — a test asserts each pair has labels
- [ ] the dataset holds **no real personal data**: a test scans it for anything that looks like a
      real name, e-mail or phone number
- [ ] the gate measures **match recall**, **match precision** and **citation correctness**, and
      prints them — one line per metric, with the number
- [ ] the **baseline is committed** with the dataset, and the gate **fails** when a metric drops
      below it — a test lowers the baseline deliberately and asserts the gate fails
- [ ] the gate is **deterministic**: two runs give the same numbers (a test runs it twice)
- [ ] the gate runs **offline**: it makes **no** network call — a test asserts no socket is opened
      (or the calls are stubbed and counted as zero)
- [ ] the gate covers the **deterministic** surface: the matcher, the scorer, the planner and the
      six checks — a test asserts each is exercised by the dataset
- [ ] **a deliberately broken matcher fails the gate** — a test breaks the canonicaliser (or feeds a
      corrupted fixture) and asserts the gate catches it
- [ ] the **CI workflow** exists (`.github/workflows/`) and runs: the ruff checks, the format check,
      the **api** suite, the **web** lint/typecheck/test/build and the **ai** suite — all **offline**
- [ ] the CI workflow runs the **golden gate** and fails the build when the gate fails
- [ ] the CI workflow needs **no secret**: it runs with no API key and no model access — say in the
      report how you proved it
- [ ] the workflow's steps match the repo's commands: `docker compose exec ai pytest -q`,
      `docker compose exec ai ruff check .`, `cd apps/web && pnpm lint && pnpm typecheck && pnpm build`
- [ ] `docs/EVAL.md` explains **how to add a pair**, what the metrics mean, and how to re-take the
      baseline (and says plainly that the baseline is a decision, not a number to bump)
- [ ] the end-to-end check: the gate runs in CI on a clean checkout with no key and is green

## Files you may touch

- `apps/ai/tests/golden/**` (the dataset and the gate)
- `apps/ai/eval/**` (the runner, if the gate needs one)
- `apps/ai/tests/**` (the helpers)
- `scripts/eval_runner.py` (the offline runner)
- `.github/workflows/**` (the CI)
- `docs/EVAL.md` (how it works, how to add a pair)

## Do not touch

- `apps/ai/app/**` — **the gate measures the product; it does not change it**. If the gate finds a
  real defect, **report it** (the manager opens a task) — do not fix the product inside this task.
- `apps/ai/app/chains/**` — the chains need a key; the gate replays their outputs as fixtures.
- The pinned dependency versions.

## Notes / gotchas

- **The gate is a measurement, not a rewrite.** If a metric fails, the *baseline* is what moves (and
  only deliberately) — the product does not.
- **The dataset is the product's regression suite.** Twenty pairs that exercise the real shapes:
  a Node.js CV, a data-engineering CV, a CV with a certification, a JD with a duplicate
  requirement, a JD whose skill the catalogue does not know, a JD with **no** requirements, a CV
  with no extractable skills. **The edges are the point.**
- **The fixtures are the chains' outputs.** The chains are not deterministic (the model varies), so
  the gate cannot call them — it replays a **recorded** profile and requirements set. Say in the
  report how the fixtures were produced.
- **A baseline is a decision.** Lowering it to make the build green is the failure mode; the docs
  must say so, and the PR must say it.
- **CI must be free.** If a check needs a key, it is a nightly job, not the gate.
- **The offline proof**: no sockets. A test that counts the provider calls is the proof (the same
  discipline as the matcher's no-model-call test).

## Research notes

- **The deterministic surface** (T-031 … T-035): the canonicaliser, the matcher, the scorer, the
  report builder, the planner and the six checks — all pure code over stored inputs.
- **The non-deterministic surface**: the chains' extraction and the narrative. The gate replays the
  first; the second is not in the gate.
- **The live tests** (the chains' live extraction, the reasoning spike) need a key and are skipped
  without one — they belong to a nightly job, not to CI.

## Work log

- 2026-11-16 s-20261116-0917: claimed; writing the gate (`apps/ai/tests/golden/golden_gate.py`), the
  22-pair dataset, the baseline, the test module and the CI workflow.
## Report

## Blocker

## Manager diagnosis

## Manager review
