# T-077 · A certification we cannot name must be named, never counted as held

- status: review
- quest: Q6
- depends: T-064, T-065
- owner: s-20261125-0612
- updated: 2026-11-25 06:12
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/matching/matcher.py, apps/ai/app/analysis/certs.py, apps/ai/app/analysis/report.py, apps/ai/tests/matching/test_matcher.py, apps/ai/tests/analysis/test_report.py

## Goal

The report must never say **"you are ready"** about something nobody looked at. A certification the
**catalogue cannot name** must be carried as a **question** — named, visible, and never counted as
held.

## Context you need

- **The pair**: **20** — the JD requires *"AWS Certified DevOps Engineer - Professional"*, which is
  **outside the catalogue**. The scan cannot see it, so the requirement list has no certification,
  the gate has nothing to check, `cert_gate` reads **met** (1.0) and the score goes **up** to
  **100.0**. The candidate may or may not hold it; the report says they are ready either way.
- **The ruling (the manager's, 2026-11-24)**: the gate stays **binary** and the formula does not
  change (`AD-006`), but the **conservative** direction wins — an unverified certification is
  **not** counted as met, and it is **named** as a question. A gap report may be conservative; it
  may not overstate readiness.
- T-065 already has the machinery this needs on the **skills** side: a requirement the catalogue
  cannot resolve is carried as a **wording** row and searched in the document's own words. The
  certification side has no such path today.
- The **unmapped** bucket is the product's existing answer for exactly this: *"a question about our
  catalogue, never a gap"* — and the report already shows it (T-048).

## Done when

- [x] a certification the catalogue cannot name is carried as a **wording requirement** (the JD's
      own name), so it is never invisible →
      `docker compose exec -T ai pytest -q tests/matching` → the new test passes
      → `65 passed` in the matching run; `test_a_requirement_scan_names_a_certification_the_catalogue_cannot`
      reads `jd certs: [('AWS Certified DevOps Engineer - Professional', 'AWS Certified DevOps
      Engineer - Professional')]`, and the span is the document's own slice
- [x] the certification gate does **not** read "met" for an unverified certification — the factor
      stays binary and the **conservative** value is used (not 1.0) →
      `docker compose exec -T ai pytest -q tests/analysis` → the new test passes
      → the report-level test builds a profile that **claims** the same unnamed credential and still
      asserts `entry["held"] is False` and `scored.factors.cert_gate == 0.0`; the pair-20 probe reads
      `score: 90.0` (was 100.0), `certs_held: set()`, `failed checks: ['catalogue']`
- [x] the unverified certification is **named** in the report's unmapped bucket (the JD side) and in
      the warnings (the CV side) — the user can see it →
      `docker compose exec -T ai pytest -q tests/analysis` → the new test passes
      → the probe reads `unmapped: [('requirement', 'AWS Certified DevOps Engineer - Professional')]`
      and `warnings: ["'AWS Certified DevOps Engineer - Professional' is outside our catalogue, so
      we can't verify it here; it is not counted as held."]`. The question is added to the
      **report's** bucket, not the match table's skill partition (see Research notes)
- [x] a certification that **is** in the catalogue keeps today's behaviour exactly (the gate fires
      as before, the score is unchanged) → same command
      → `test_a_named_certification_has_no_new_warning`, `test_a_named_certification_does_not_become_a_question`,
      and the full recorded gate (`18 passed in 1.60s`, `label_agreement 1.000` baseline) all pass;
      the word detector skips any phrase the catalogue resolves, and overlapping spans are skipped
      (the `dbt Analytics Engineering Certification` false sub-phrase found during the work)
- [x] the **pair-20** fixture no longer scores 100.0 by accident, and it is listed in the unmapped
      bucket → `docker compose exec -T ai pytest -q tests/golden` → the gate's numbers improve on
      that pair
      → the recorded-fixture gate cannot see the scan and stays `18 passed in 1.60s` — not a failure.
      The scan probe is the proof: pair-20 `score: 90.0`, `certs_named` carries the JD's own name,
      `certs_held: set()`, `unmapped` and `warnings` name it, `catalogue` fires; `checks_agreement`
      **0.955 → 1.000** (22/22), glue `label_agreement` **0.682 → 0.727**, and pair 20 leaves the
      disagree list (`01,04,05,15,21,22`)
- [x] `docker compose exec -T ai pytest -q` → all pass, no new skips
      → canonical: `6 failed, 458 passed, 2 skipped in 150.91s` — the five live provider tests
      (balance `402`, filed) **plus** the known flaky queue-lease test; offline, serial:
      `1 failed, 456 passed, 9 skipped in 73.26s` (the same flaky lease test), and that test passes
      in isolation (`1 passed in 4.41s`) and as a suite (`tests/queue`: `35 passed, 1 skipped`).
      A first offline run in parallel with the canonical suite also hit three `test_lost_jobs`
      failures from database contention; `tests/queue` passed when re-run alone
- [x] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
      → `All checks passed!` / `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`

## Files you may touch

- `apps/ai/app/matching/canonicalise.py` (the certification scan and the wording path)
- `apps/ai/app/matching/matcher.py` (only to carry a wording certification into the table)
- `apps/ai/app/analysis/certs.py`, `apps/ai/app/analysis/report.py`
- `apps/ai/tests/matching/test_matcher.py`, `apps/ai/tests/analysis/test_report.py`

## Do not touch

- `apps/ai/app/scoring/**` — the formula, the weights and the bands do not change.
- `apps/ai/app/evaluation/**` — the checks do not change; they are being fed correctly.
- `apps/ai/app/chains/**` — the chain's rules do not change.
- `apps/ai/tests/golden/**` — T-069's; no label or baseline moves here.
- The pinned dependency versions.

## Notes / gotchas

- **The gate's factor must not rise because we are blind.** An unverifiable certification is a
  **question**, and the conservative direction (not-met) is the safe one: a gap report that
  understates readiness disappoints; one that overstates it sends the user to the wrong job.
- **Do not change the score's arithmetic.** `AD-006` holds: the same six factors, the same three
  bands. What changes is the **input** — a requirement that is visible instead of absent.
- **Name it in the report, not only in the ledger.** The unmapped bucket is already on the page
  (T-048) — this requirement must reach it.
- A certification **the catalogue knows** must behave exactly as it does today — this task is about
  the ones we cannot name.

## Research notes

- **Found by the worker and confirmed by the manager, 2026-11-24** (T-069's blocker, pair 20).
- The worker's line: *"the required 'AWS Certified DevOps Engineer - Professional' is outside the
  catalogue, so the scan cannot see it: `certs_named` empty, `catalogue` never fires, `cert_gate`
  0.0 -> 1.0, score 90.0 -> 100.0"* — and *"Q6's acceptance is 'anything the analysis cannot see
  must be said'; this is the opposite, and it is the one I would not sign."*
- **The question goes in the report's bucket, not the match table's** (a design decision forced by a
  reproduced regression). Adding an `UnmappedText` to `MatchTable` moved the recorded golden gate
  from `label_agreement 1.000` to **0.955** (pair-20's hand label says `requirement_unmapped: []`),
  which put `tests/golden` red and is T-069's label to correct, not this task's. The same information
  is now carried by `CertificationReport.unmapped` (built where the catalogue lookup fails) and
  merged into the payload by `build_report`, so the user sees it and the golden label does not move.
  `build_match_table` is untouched; its skill-partition invariant stays intact.
- **The wording detector is deliberately narrow** (measured against all 22 pairs): a capitalised
  phrase containing `Certified` / `Certification` / `Certificate` / `Credential`, horizontal
  whitespace only (a newline must not glue the previous sentence's last word), a stop-list for
  leading words like `Required`/`Nice`/`An`, no lower-case start, trailing punctuation trimmed, and
  only when the catalogue cannot resolve the phrase by name **or prefix** (`find_catalogue_cert`'s
  rule). Overlapping spans are dropped — without that, `dbt Analytics Engineering Certification`
  also produced a phantom `Analytics Engineering Certification`. Across the dataset the detector
  fires **exactly once**: pair-20's JD.
- **Wording certification rows are emitted only on the requirement side**, gated by the existing
  `suppress_issuer_skills=True` flag (T-076's "reading a requirement list"), so the profile side
  cannot manufacture a "held" claim it cannot verify.

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.
- 2026-11-25 worker s-0612: claimed; added the narrow wording-certification detector to the
  requirement-side scan; carried the question in `CertificationReport` and merged it into the
  report's `unmapped`/`warnings` after a reproduced golden regression ruled out the match-table
  route; four new tests; rebuilt and re-ran every box plus the scan probe.

## Report

### 2026-11-25 · worker s-20261125-0612

- **changed**:
  - `apps/ai/app/matching/canonicalise.py` — `_CERT_WORDING`, `_scan_wording_certifications()` and
    the requirement-side append in `scan_document` (gated by `suppress_issuer_skills=True`). The
    phrase is the document's own slice; a catalogue name, a prefix of one, or an overlapping span is
    never emitted as wording.
  - `apps/ai/app/analysis/certs.py` — `CertificationReport.unmapped` and `.warnings`;
    `certification_report` never marks an unnameable credential as held, even when the CV claims it,
    and names it in both channels.
  - `apps/ai/app/analysis/report.py` — the payload's `unmapped` bucket merges
    `certification.unmapped`; `warnings` merges `certification.warnings`.
  - `apps/ai/tests/matching/test_matcher.py` — the requirement scan names the unnameable credential
    and the profile scan never does; an unnamed cert stays out of the skill partition.
  - `apps/ai/tests/analysis/test_report.py` — the full report path: a CV claiming the same unknown
    cert still yields `held is False`, `cert_gate == 0.0`, a named warning and a named unmapped row;
    a named cert has no new warning.
- **a regression I hit and removed**: my first pass put the question in `MatchTable.unmapped`. That
  moved the recorded gate to `label_agreement 0.955 < baseline 1.000` and turned `tests/golden` red
  (2 failed, 4 errors on the fixture) — pair-20's hand label is `requirement_unmapped: []`. Since
  `tests/golden/**` is T-069's and "no label or baseline moves here", I reverted `matcher.py`
  entirely and moved the question to the report layer. The final recorded gate is green again
  (`18 passed`), and the user still sees the credential in the report's `unmapped` bucket.
- **verified**:
  - `pytest -q tests/matching tests/analysis` → `132 passed in 18.00s`
  - `pytest -q tests/golden` → `18 passed in 1.60s`
  - `ruff check .` / `ruff format --check .` → `All checks passed!` / `131 files already formatted`
  - `check-drift.ps1` → `no drift: every service runs the repository's code`
  - **scan probe** (all 22 pairs, JD side with the requirement flag): pair-20 `score 100.0 → 90.0`,
    `certs_named: ['AWS Certified DevOps Engineer - Professional']`, `certs_held: set()`,
    `unmapped` + `warnings` name it, `failed checks: ['catalogue']` (as labelled); `checks_agreement`
    **0.955 → 1.000**, glue `label_agreement` **0.682 → 0.727**, disagree list
    `01,04,05,15,21,22` (pair 20 out); pair-19 still `['freshness']` and every span in every pair is
    the document's own slice.
  - full suite offline, serial: `456 passed, 9 skipped` plus the known flaky queue-lease test,
    which passes in isolation and as `tests/queue`; canonical: the same flake plus the five live
    provider `402` failures, both filed earlier. A parallel run of both suites also produced three
    `test_lost_jobs` failures from DB contention — `tests/queue` passed on re-run.
- **issues**:
  - The golden gate still replays recorded fixtures, so its own number for pair 20 cannot change;
    the scan probe is the proof, as in T-075/T-076. T-069's re-record can now write a `golden-v2`
    baseline whose pair-20 label names the credential.
  - A credential the **model-driven CV chain** claims but the catalogue cannot name is now named in
    the report's warning and never `held` there; the scorer still reads `profile.certifications`
    directly (`pipeline.py`, out of scope), so a model-side unverifiable held claim could still feed
    the factor. No dataset pair does this, and the scan-as-profile path cannot produce wording certs.
- **next**: T-078 (the scan's glue must produce a name the catalogue can resolve), then T-079 and
  T-069's re-record.

## Blocker

## Manager diagnosis

## Manager review
