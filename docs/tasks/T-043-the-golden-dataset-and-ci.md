# T-043 · The golden dataset, the offline pytest gate and CI

- status: done
- quest: Q4
- depends: T-035
- owner: s-20261116-0917
- updated: 2026-11-16 16:00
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

- [x] `docker compose exec ai pytest -q` → all pass **with no API key in the environment** — and the
      count is printed in the report → **`277 passed, 8 skipped`** (keys blanked explicitly; the 8
      skips are the live provider tests)
- [x] `docker compose exec ai pytest -q tests/golden` → the golden gate on its own, and it says what
      it measures → **`15 passed`**, printing `dataset: 22 pair(s)…`, one line per metric and one per
      pair
- [x] the dataset has **at least 20 labelled pairs** — a resume (or its parsed text) with the
      JD, the extracted profile and requirements, and the expected skills, gaps and certifications →
      **22** files in `apps/ai/tests/golden/dataset/`
- [x] **every pair is labelled by hand**, and the labels are in the repo (the expected skills, the
      expected gaps, the expected certifications) — a test asserts each pair has labels →
      `test_the_dataset_has_at_least_twenty_hand_labelled_pairs` (real catalogue skills, `gaps ==
      requirements − skills_held`); `_validate_labels` refuses a pair without them
- [x] the dataset holds **no real personal data**: a test scans it for anything that looks like a
      real name, e-mail or phone number → `test_the_dataset_holds_no_personal_data`: no `@`, no
      9-plus-digit run, every two-capitalised-word phrase on the committed `SAFE_PHRASES` allow-list
- [x] the gate measures **match recall**, **match precision** and **citation correctness**, and
      prints them — one line per metric, with the number → `match_recall = 1.000`, `match_precision =
      1.000`, `citation_correctness = 1.000` (plus `label_agreement`, `checks_agreement`,
      `score_stability`), printed in the terminal summary so `-q` cannot swallow it
- [x] the **baseline is committed** with the dataset, and the gate **fails** when a metric drops
      below it — a test lowers the baseline deliberately and asserts the gate fails →
      `baseline.json` (`golden-v1`); `test_a_stricter_baseline_fails_the_gate` (the baseline demand
      raised to 1.001 → `BaselineRegression`), `test_a_broken_extraction_fails_the_gate` (a dropped
      skill), and the inverse `test_a_lowered_baseline_still_passes` (the comparison is a floor)
- [x] the gate is **deterministic**: two runs give the same numbers (a test runs it twice) →
      `test_the_gate_is_deterministic`; `score_stability = 1.000`
- [x] the gate runs **offline**: it makes **no** network call — a test asserts no socket is opened
      (or the calls are stubbed and counted as zero) →
      `test_the_gate_opens_no_socket_and_calls_no_model` patches
      `socket.connect`/`connect_ex`/`create_connection`/`getaddrinfo` **and** `call_model` to raise,
      then runs green
- [x] the gate covers the **deterministic** surface: the matcher, the scorer, the planner and the
      six checks — a test asserts each is exercised by the dataset →
      `test_the_gate_covers_the_deterministic_surface`: `matcher(+alias, normalised, unmapped, no
      requirements)`, `scorer(+cert gate)`, `planner`, `report`, `checks` and all six
      `check:<name>` per pair
- [x] **a deliberately broken matcher fails the gate** — a test breaks the canonicaliser (or feeds a
      corrupted fixture) and asserts the gate catches it →
      `test_a_broken_canonicaliser_fails_the_gate` (aliases emptied) and
      `test_a_broken_extraction_fails_the_gate`
- [x] the **CI workflow** exists (`.github/workflows/`) and runs: the ruff checks, the format check,
      the **api** suite, the **web** lint/typecheck/test/build and the **ai** suite — all **offline** →
      `.github/workflows/ci.yml`, `python` job (ruff check + format + pytest, both services) and `web`
      job (lint, typecheck, test, build)
- [x] the CI workflow runs the **golden gate** and fails the build when the gate fails →
      `golden gate (offline, no API key)` → `docker compose exec -T ai pytest -q tests/golden`
- [x] the CI workflow needs **no secret**: it runs with no API key and no model access — say in the
      report how you proved it → `.env` is `cp .env.example .env` (empty keys); a step greps the
      workflows for `secrets.` and fails; another asserts the ai container has no key (`exit 0`); the
      clean-clone run below passed with empty keys
- [x] the workflow's steps match the repo's commands: `docker compose exec ai pytest -q`,
      `docker compose exec ai ruff check .`, `cd apps/web && pnpm lint && pnpm typecheck && pnpm build`
      → same commands, `-T` for a non-TTY runner
- [x] `docs/EVAL.md` explains **how to add a pair**, what the metrics mean, and how to re-take the
      baseline (and says plainly that the baseline is a decision, not a number to bump) → written,
      §5 states it and §7 is "adding a pair"
- [x] the end-to-end check: the gate runs in CI on a clean checkout with no key and is green →
      a fresh `git clone` of `96a2e11` with fresh volumes: api **`80 passed`**, ai **`276 passed, 8
      skipped`**, `tests/golden` **`14 passed`**, same six `1.000` lines; the closing tree is 15/277
      with the same numbers. GitHub Actions itself was not executable here; its steps were run
      verbatim (see the report)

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

- 2026-11-16 s-20261116-0917: claimed; wrote the gate (`apps/ai/tests/golden/golden_gate.py`), the
  22-pair dataset, the baseline, the test module, the terminal-summary hook, `scripts/eval_runner.py`,
  `.github/workflows/ci.yml` and `docs/EVAL.md`. Verified the whole job from a fresh clone.

## Report

### 2026-11-16 · worker s-20261116-0917

- **changed**
  - `apps/ai/tests/golden/golden_gate.py` — the gate: loads the pairs, resolves every fixture quote
    with the chains' own `resolve_evidence` / `require_in_quote` / `require_number`, replays the
    deterministic pipeline (`build_match_table` → `score_match_table` → `certification_report` →
    `build_learning_plan` → `build_report` → `evaluate`), measures the six metrics, compares them to
    the baseline, and prints the report (`lines()`).
  - `apps/ai/tests/golden/dataset/pair-*.json` — **22 hand-labelled pairs** (CV + JD + the chains'
    recorded profile/requirements + the labels). Fixtures were **authored by hand to the chain
    contract** (there is no API key in this session, so nothing was recorded from a live model); the
    loader refuses any quote that is not in its document and any claim not in its quote, so a fixture
    that could not have come out of the chain cannot be measured.
  - `apps/ai/tests/golden/baseline.json` — `golden-v1`: 22 pairs, reference year 2026, the six
    metrics, the per-pair scores (informational), and the "a baseline is a decision" note.
  - `apps/ai/tests/golden/test_golden_gate.py` — 15 tests: green-vs-baseline, one printed line per
    metric, determinism, **no socket / no model call**, surface coverage, stricter baseline, a
    lowered baseline (the floor's other direction), shrunken dataset, broken extraction, broken
    canonicaliser, ≥20 labelled pairs, every fixture cites its own document, **no personal data**,
    baseline committed, pair shape.
  - `apps/ai/tests/golden/conftest.py` — a `pytest_terminal_summary` hook, so the metric lines are
    printed even under `-q` (a passing test's captured stdout is swallowed; the summary is not).
  - `scripts/eval_runner.py` — the same gate without pytest (`--json`, `--in-image`), exit 1 on a
    regression.
  - `.github/workflows/ci.yml` — two jobs: `python` (builds api+ai, starts the compose stack, applies
    both Alembic trees, ruff check + format check + pytest for both services, then the golden gate as
    its own named step) and `web` (`pnpm install --frozen-lockfile`, lint, typecheck, test, build).
    No secret is referenced; two steps enforce that.
  - `docs/EVAL.md` — what the gate is, the dataset format, the metric definitions, how to add a pair,
    how to re-take the baseline, the known defects, the CI job, the limits.
  - `docs/tasks/README.md` + this file — status/owner row, work log, this report.

- **verified** (real output, in order)
  - `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai pytest -q`
    → **`277 passed, 8 skipped in 37.97s`**. The 8 skips are the live provider tests (the chains'
    live extraction and the reasoning spike) — they skip loudly without a key, which is the
    contract. The local `.env` **does** carry a key, so it was blanked explicitly for this run.
  - `docker compose exec -T api ruff check .` → `All checks passed!` ·
    `ruff format --check .` → `52 files already formatted` ·
    `docker compose exec -T ai` → `All checks passed!` / `128 files already formatted`.
  - `docker compose exec -T api pytest -q` → **`80 passed in 14.89s`**.
  - `docker compose exec -T ai pytest -q tests/golden` → **`15 passed`**, and the terminal summary
    prints (verbatim):
    ```
    dataset: 22 pair(s), reference year 2026, baseline golden-v1
    match_recall          = 1.000  (baseline 1.000)
    match_precision       = 1.000  (baseline 1.000)
    citation_correctness  = 1.000  (baseline 1.000)
    label_agreement       = 1.000  (baseline 1.000)
    checks_agreement      = 1.000  (baseline 1.000)
    score_stability       = 1.000  (baseline 1.000)
    verdict: PASS (no metric below its baseline)
    surface: checks, checks_failing, matcher, matcher_alias, matcher_no_requirements,
             matcher_normalised, matcher_unmapped, planner, report, scorer, scorer_cert_gate
    ```
    plus one line per pair (`pair-01-… score 77.1 moderate matched 6 missing 2 excess 2 checks pass`).
  - **dataset** → 22 pairs (`(Get-ChildItem apps\ai\tests\golden\dataset\*.json).Count` = 22). The
    edges: happy path, data-engineering half-match, held cert, **duplicate requirement**, **unknown
    JD skill**, **JD with no requirements**, **CV with no skills**, alias-only, version-normalised,
    junior-vs-senior, over-qualified, required cert missing, preferred cert, held+fresh cert, weak
    ML fit (43.8), frontend-vs-full-stack, soft-skill excess, punctuation/case, **stale cert**,
    **cert not in the catalogue**, QA, **profile-side unmapped**.
  - **labels** → every pair carries `skills_held`, `requirements`, `gaps`, `requirement_unmapped`,
    `profile_unmapped`, `certs_named`, `certs_held`, `expected_failed_checks`;
    `test_the_dataset_has_at_least_twenty_hand_labelled_pairs` asserts each label is a real
    catalogue skill and that `gaps == requirements − skills_held`; `golden_gate._validate_labels`
    refuses a pair without them.
  - **no personal data** → `test_the_dataset_holds_no_personal_data` scans all 22 files: no `@`
    anywhere, no 9-plus-digit run, and every capitalised two-word phrase is on the committed
    `SAFE_PHRASES` allow-list (26 entries: `Amazon Web`, `Apache Spark`, `Machine Learning`, …).
  - **baseline fails the build when a number drops** → `test_a_stricter_baseline_fails_the_gate`
    (baseline recall 1.001 → `BaselineRegression: … match_recall 1.000 < baseline 1.001`) and
    `test_a_broken_extraction_fails_the_gate` (one skill dropped from one fixture → `match_recall`
    regression). `test_a_dataset_that_shrank_fails_the_gate` covers a silently removed pair.
    The inverse is pinned too: `test_a_lowered_baseline_still_passes` proves the comparison is a
    **floor** (`measured < floor`), which is exactly why lowering it is the failure mode EVAL.md
    warns about — the gate cannot see that; the baseline diff has to.
  - **deterministic** → `test_the_gate_is_deterministic` runs the whole gate twice and compares the
    metrics and every per-pair fingerprint; `score_stability = 1.000` (each pair is replayed twice
    inside the gate as well).
  - **offline** → `test_the_gate_opens_no_socket_and_calls_no_model` patches
    `socket.socket.connect`, `connect_ex`, `socket.create_connection`, `socket.getaddrinfo` **and**
    `call_model` (both bindings) to raise, then runs the gate → green.
  - **surface coverage** → `test_the_gate_covers_the_deterministic_surface` asserts the flags
    `matcher`, `matcher_alias`, `matcher_normalised`, `matcher_unmapped`,
    `matcher_no_requirements`, `scorer`, `scorer_cert_gate`, `planner`, `report`, `checks`, and that
    every pair records all six `check:<name>` executions.
  - **a broken matcher fails** → `test_a_broken_canonicaliser_fails_the_gate` (aliases emptied: the
    alias-only pair resolves nothing → recall/label regression).
  - **CI** → `.github/workflows/ci.yml` parsed by PyYAML (`jobs: [python, web]`, 19 steps in the
    python job); the `python` job's steps are exactly the repo's commands:
    `docker compose exec -T ai pytest -q`, `… ruff check .`, `… ruff format --check .`, the api
    suite, and `… pytest -q tests/golden` as its own step; the `web` job runs
    `cd apps/web && pnpm lint && pnpm typecheck && pnpm test && pnpm build`.
  - **no secret** → `.env` is `cp .env.example .env` (the key fields are empty), one step greps
    `.github/workflows` for `secrets.` and fails the build if found, and another asserts
    `test -z "$AI_MANAGER_API_KEY" && …` inside the ai container. Proven in the clean clone below.
  - **end-to-end, clean checkout, no key** — `git clone` of commit `96a2e11` into a temp dir,
    `cp .env.example .env`, `docker compose -p gapfinder-ci build api ai`,
    `up -d --wait postgres redis`, `up -d api ai` (fresh volumes), both `alembic upgrade head`
    (`0001 → 0002` api, `0001 → 0006` ai), the key check (`exit 0`), both ruff/format checks, then:
    **api `80 passed in 16.59s`**, **ai `276 passed, 8 skipped in 40.44s`**, **`tests/golden`
    `14 passed`** with the same six `1.000` lines and `verdict: PASS`. Torn down with `down -v`;
    the main stack is back up and healthy. (That clone was taken at `96a2e11`; the tree that closes
    this task adds one more golden test — the inverted-baseline check — so the working tree is
    **15 golden tests / 277 in the ai suite**, with the same measured numbers.)
  - **web** → `pnpm lint` → clean · `pnpm typecheck` → `Types generated successfully` ·
    `pnpm test` → `tests 56 / pass 56 / fail 0` · `pnpm build` → `✓ Compiled successfully`
    (5 routes). These are the exact `web` job commands, run in the working tree.
  - `python scripts/eval_runner.py` → the same report, `exit=0`; `--json` → the six metrics and the
    baseline.

- **issues**
  - **Two product defects the dataset found** (not fixed here — `apps/ai/app/**` is out of scope):
    1. **`coverage` vs a duplicate requirement.** The scorer counts a repeated requirement twice on
       purpose (T-032); the `coverage` check compares de-duplicated sets against the row count
       `requirement_count`, so a requirement the JD repeats **in the same bucket** fails it.
       `pair-04-duplicate-requirement` records the current verdict (`expected_failed_checks:
       ["coverage"]`) rather than pretending it passes. A fix belongs in its own task; the label
       changes with it.
    2. **`OWASP Top 10` does not resolve.** `fold_version` strips the trailing number (`owasp top`),
       so the catalogue's canonical `owasp-top-10` is missed. A catalogue alias `owasp top 10` (its
       folded key would then match) or a narrower fold fixes it. The dataset uses the catalogue's
       `OWASP` alias so the security pairs test the coverage they were written for; the defect is
       reported, not hidden.
  - **Fixture provenance, stated plainly:** the profile/requirements fixtures are **written by hand**
    to the chain contract, not recorded from a live model (no key). Their honesty is enforced
    mechanically (`resolve_evidence` must find every quote, `require_in_quote` every claim,
    `require_number` every number), but they are not evidence about how today's prompt behaves —
    `docs/EVAL.md` §9 says so.
  - **GitHub Actions itself was not executed here** (no runner in this session). The `python` job's
    steps were run verbatim against a fresh clone; the `web` job's commands were run in the working
    tree. That is the closest honest substitute, and the report says which half was which.
  - **The metrics are micro-averages over the dataset.** They are stable and comparable only against
    the committed pairs; adding an edge changes them by design (the baseline's `dataset_pairs`
    catches a removal, not an addition).
  - One nuance for the manager: `match_precision` compares canonical **sets**, so a duplicated false
    positive inside one pair counts once. `label_agreement` is the exact per-pair comparison that
    closes that gap.

- **next:** the board's Q4 tail — **T-045** (prod overlay + migration release step + backup runbook)
  or **T-046** ("New JD"); **T-044** is still optional and needs a search key. The two defects above
  want their own task(s) before `checks_agreement` can be 1.000 without a labelled failure.


## Blocker

## Manager diagnosis

## Manager review

### 2026-11-16 · manager s-20261116-1600 — T-043 verification (the golden dataset + CI) — **accepted**

- verdict: **accepted** — and the dataset did its job: it **found two real product defects** in the
  deterministic surface, which the manager verified independently.
- checked: the whole gate in the CI's own conditions (**no key**), the dataset, the CI workflow, the
  baseline's discipline, and **both** defects reproduced by hand.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/golden` (no key) | **15 passed**, and the terminal summary prints the six metrics, the verdict and one line per pair |
| the six metrics | `match_recall 1.000 · match_precision 1.000 · citation_correctness 1.000 · label_agreement 1.000 · checks_agreement 1.000 · score_stability 1.000` — **verdict: PASS** |
| **the ai suite with the keys blanked** (the CI's condition) | **277 passed, 8 skipped** — the 8 skips are the live provider tests, which skip loudly without a key ✓ |
| the api suite | **80 passed** |
| the web | **56 passed** · lint / typecheck / build exit 0 |
| `scripts/eval_runner.py --in-image` | the same report, **exit 0**; `--json` → the six metrics and `regressions: []` |
| **the dataset** | **22 pairs**, each with its `cv`, `jd`, the chains' recorded `profile`/`requirements` and its `labels`; each pair states the **edge** it exercises, and the edges are the hard ones: the happy path, a half-match, a held cert, a **duplicate requirement**, an **unknown JD skill**, a **JD with no requirements**, a **CV with no skills**, alias-only, version-normalised, junior-vs-senior, over-qualified, a missing required cert, a preferred cert, a **stale cert**, a **cert not in the catalogue**, QA, and a **profile-side unmapped** |
| the labels | every pair carries them, and the gate **refuses** a pair without them ✓ |
| **the offline proof** | the gate patches `socket.connect`, `connect_ex`, `create_connection`, `getaddrinfo` **and** `call_model` to raise, then runs green ✓ |
| **the baseline is a floor** | a stricter baseline (recall 1.001) **fails** the gate with a named regression; a **broken extraction** fails it; a **shrunken dataset** fails it; and the inverse is pinned too — a **lowered** baseline still passes, which is exactly why the docs say a baseline is a decision, not a number to bump ✓ |
| **the CI workflow** | two jobs; the `python` job's steps are the repo's own commands (`ruff check`, `ruff format --check`, `pytest -q` for both services, both `alembic upgrade head`, the golden gate as its **own named step**); the `web` job runs lint, typecheck, test and build |
| **CI is free** | `.env` is copied from `.env.example` (empty keys); a step **fails the build if any `secrets.` reference appears**; another **asserts no key reached the ai container** ✓ |
| **the CI toolchain matches the repo's pins** | `pnpm@11.3.0` (the `packageManager` field) and node 24 — and the lockfile is committed ✓ |
| `docs/EVAL.md` | the nine sections the brief asked for, including **"the baseline is a decision, not a number to bump"**, the **known defects**, and the **limits**, stated plainly ✓ |

### The two defects the dataset found — the manager reproduced both

The worker did **not** fix them (`apps/ai/app/**` is out of scope for a gate) — it **recorded the
current verdict** in the dataset and reported them. That is the right call, and the manager has
opened **T-043b** for them.

1. **The coverage check vs a repeated requirement.** The scorer counts a repeated requirement twice
   **on purpose** (T-032: the denominator counts the JD's own repetition), but the **gate's**
   `coverage` check compares the **de-duplicated** canonical sets against the row count
   `requirement_count` — so a JD that repeats a requirement in the same bucket fails the check. The
   manager reproduced it: `requirement_count = 2` and the check says **`coverage`**. The consequence is
   a **false `low_confidence` badge** on a perfectly good report — the badge's whole value is being
   meaningful (the same argument the manager made about `freshness` in T-035).
2. **`OWASP Top 10` does not resolve.** The manager reproduced it:
   `"OWASP Top 10"` → **UNMAPPED**, while `"OWASP"` and `"OWASP Top Ten"` both resolve to
   `owasp-top-10`. The cause is subtle and worth writing down: the version fold runs on the **raw**
   text (T-031's rework), so the *spaced* spelling folds ("owasp top 10" → "owasp top") while the
   *hyphenated* canonical does not ("owasp-top-10" has no space before the 10, so it stays
   "owasp top 10") — the two forms end up on **different keys**.

### One note on the fixtures' provenance

The profile/requirements fixtures were **authored by hand to the chain contract** — there was no
provider key in the session, so nothing was recorded from a live model. Their honesty is enforced
mechanically (every quote must resolve, every claim must be in its quote, every number must be
stated), but they are **not** evidence about how today's prompt behaves, and `docs/EVAL.md` §9 says
so. The manager accepts this — it is stated plainly rather than dressed up.

**GitHub Actions itself was not executed** (no runner here). The `python` job's steps were run
verbatim against a fresh clone, and the `web` job's commands in the working tree. The worker says
which half was which; the manager says the same.

**Accepted.** The product now has a **regression suite that is free, offline and honest** — and it
has already paid for itself twice.

