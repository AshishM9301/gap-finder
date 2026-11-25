# T-077 · A certification we cannot name must be named, never counted as held

- status: done
- quest: Q6
- depends: T-064, T-065
- owner: s-20261125-0636
- updated: 2026-11-25 08:10
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/matching/matcher.py, apps/ai/app/analysis/certs.py, apps/ai/app/analysis/report.py, apps/ai/app/services/pipeline.py, apps/ai/tests/matching/test_matcher.py, apps/ai/tests/analysis/test_report.py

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
      asserts `entry["held"] is False` and `scored.factors.cert_gate == 0.0`; the pipeline now feeds
      the scorer from that same report (R1), and the manager's own probe (CV claims the credential)
      reads `profile claims: ['AWS Certified DevOps Engineer - Professional'] | report held: []`,
      `report entry held: False`, `pipeline-order cert_gate: 0.0 score: 90.0 band: moderate`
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
      and the full recorded gate (`18 passed in 1.68s`, `label_agreement 1.000` baseline) all pass;
      the word detector skips any phrase the catalogue resolves (including its plural), and
      overlapping spans are skipped (the `dbt Analytics Engineering Certification` false
      sub-phrase found during the work)
- [x] the **pair-20** fixture no longer scores 100.0 by accident, and it is listed in the unmapped
      bucket → `docker compose exec -T ai pytest -q tests/golden` → the gate's numbers improve on
      that pair
      → the recorded-fixture gate cannot see the scan and stays `18 passed in 1.60s` — not a failure.
      The scan probe is the proof: pair-20 `score: 90.0`, `certs_named` carries the JD's own name,
      `certs_held: set()`, `unmapped` and `warnings` name it, `catalogue` fires; `checks_agreement`
      **0.955 → 1.000** (22/22), glue `label_agreement` **0.682 → 0.727**, and pair 20 leaves the
      disagree list (`01,04,05,15,21,22`)
- [x] `docker compose exec -T ai pytest -q` → all pass, no new skips
      → canonical: `5 failed, 467 passed, 2 skipped in 78.13s` — the five live provider tests
      (balance `402`, filed); offline, serial: `1 failed, 464 passed, 9 skipped in 72.83s` — the
      known flaky queue-lease test, which passes as a suite (`tests/queue`: `35 passed, 1 skipped`).
      (The first worker run also hit three `test_lost_jobs` failures from running two suites in
      parallel against one database; they passed on re-run.)
- [x] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
      → `All checks passed!` / `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`

## Files you may touch

- `apps/ai/app/matching/canonicalise.py` (the certification scan and the wording path)
- `apps/ai/app/matching/matcher.py` (only to carry a wording certification into the table)
- `apps/ai/app/analysis/certs.py`, `apps/ai/app/analysis/report.py`
- `apps/ai/app/services/pipeline.py` — **one call site** (the `score_match_table(...)` call), added
  by the manager on 2026-11-25: the brief's second box cannot be met without it, and the file was
  in neither list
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
- **The manager's measurement (2026-11-25)** — the detector fires **exactly once** across the 22
  pairs (pair-20's JD, the genuine one) and **four times on ordinary prose**: *"This certificate is
  required for the role."* → `This certificate`; *"Our Certificate of Completion must be current."* →
  `Our Certificate`; *"Her certification expired last year."* → `Her certification`; *"Candidates
  should be Certified Kubernetes Administrators."* → `Certified Kubernetes Administrators` (the
  catalogue's CKA is the **singular** and its `cert_key` carries the acronym, so the name-or-prefix
  test cannot see it). The cost, measured on the scan-as-requirements path: `Python experience
  required.` alone scores **100.0** (band *strong*); with *"This certificate is required"* it scores
  **90.0** (*moderate*); with *"Her certification expired last year"* **90.0**; with *"Certified
  Kubernetes Administrators"* **62.5**. An invented credential is a requirement that can never be
  held.
- **The manager's measurement (2026-11-25)** — the **scoring** path still reads "met" for an
  unverifiable credential: `apps/ai/app/services/pipeline.py` passes
  `held_certifications=[cert.name for cert in profile.certifications]` straight to
  `score_match_table`, so a profile that **claims** a credential the catalogue cannot name makes
  `cert_gate = 1.0` (measured: **1.0**, score 81.7) while the report's entry says `held: False`.
  The two now contradict each other. The fix is at the call site: only the **verified**
  certifications may be passed as held.
- **Wording certification rows are emitted only on the requirement side**, gated by the existing
  `suppress_issuer_skills=True` flag (T-076's "reading a requirement list"), so the profile side
  cannot manufacture a "held" claim it cannot verify.

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.
- 2026-11-25 worker s-0612: claimed; added the narrow wording-certification detector to the
  requirement-side scan; carried the question in `CertificationReport` and merged it into the
  report's `unmapped`/`warnings` after a reproduced golden regression ruled out the match-table
  route; four new tests; rebuilt and re-ran every box plus the scan probe.
- 2026-11-25 worker s-0636: rework R1 — the pipeline now feeds the scorer from the report's held
  entries (score and report agree); the wording detector rejects prose and recognises plurals of
  catalogue credentials; prose/score regression tests; rebuilt and re-ran every box and both probes.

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
    the report's warning and never `held` there. At the time of this entry the scorer still read
    `profile.certifications` directly, which the manager caught; **fixed in R1 below** at the
    pipeline call site. No dataset pair claimed an unverifiable credential, and the scan-as-profile
    path cannot produce wording certs.
- **next**: T-078 (the scan's glue must produce a name the catalogue can resolve), then T-079 and
  T-069's re-record.

### 2026-11-25 · worker s-20261125-0636 — rework R1

The manager's two findings, and nothing else:

1. **The score now says what the report says.** `apps/ai/app/services/pipeline.py` builds the
   `certification_report` **before** the scorer and passes
   `held_certifications=[entry["name"] for entry in certifications.entries if entry["held"]]` —
   the report's held flag is the single source of truth. A CV that claims an unverifiable credential
   no longer makes `cert_gate` read met. The scorer, its formula, its weights and its bands were not
   touched; only the input changed (`AD-006`). My own probe in the pipeline's order:
   `profile claims: ['AWS Certified DevOps Engineer - Professional'] | report held: []`,
   `report entry held: False`, `pipeline-order cert_gate: 0.0 score: 90.0 band: moderate`.
2. **Prose no longer invents a credential.** `_WORDING_LEAD` now excludes determiners and pronouns
   (`This`, `Our`, `Her`, `His`, `Their`, `These`, …) both in the regex and in a name check, and a
   phrase must contain at least one **proper-name token besides** the credential word. A plural of a
   catalogue credential is recognised as that credential (`_catalogue_names_cert` tries the singular
   key as well as the phrase key). The manager's four sentences now read `[]` from the requirement
   scan, while `AWS Certified DevOps Engineer - Professional is required.` still yields the genuine
   wording credential. `test_prose_and_plurals_never_invent_a_credential`,
   `test_invented_credentials_cost_the_candidate_nothing` and
   `test_a_plural_of_a_catalogue_credential_costs_no_certificate_gate` lock this down.
   - **One nuance, reported honestly:** the plural sentence *"Candidates should be Certified
     Kubernetes Administrators."* still adds a **`kubernetes` skill** requirement from the JD scan
     (T-076 deliberately keeps skills inside a certification's name; dropping it would hide a real
     skill). So the **certificate gate** stays at 1.0 and no credential is invented, but the overall
     score can still move for that sentence because of the skill gap. The three pure-prose sentences
     leave both the score and the band unchanged, as probed.

**Every box re-run on this image**:
- `pytest -q tests/matching tests/analysis` → `140 passed in 15.94s`
- `pytest -q tests/golden` → `18 passed in 1.68s`
- `pytest -q` canonical → `5 failed, 467 passed, 2 skipped in 78.13s` (five live `402`s);
  offline → `1 failed, 464 passed, 9 skipped in 72.83s` (the known flaky lease test), and
  `tests/queue` alone → `35 passed, 1 skipped`
- `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
- `check-drift.ps1` → `no drift: every service runs the repository's code`
- **scan probe, unchanged numbers**: `checks_agreement` **1.000**, glue `label_agreement` **0.727**,
  disagree list `01,04,05,15,21,22` (pair 20 out), `03`/`14` agree, pair 19 `['freshness']`, and
  every span in every pair is still the document's own slice. A separate corpus probe found **exactly
  one** wording credential across all 22 pairs — pair-20's genuine one.

**files changed in the rework**: `apps/ai/app/services/pipeline.py` (the one call site and the
reordering it needs), `apps/ai/app/matching/canonicalise.py` (lead words, proper-name test, plural
catalogue lookup), `apps/ai/tests/matching/test_matcher.py` (the four prose cases, the score and gate
regressions). `certs.py`, `report.py`, `matcher.py`, `tests/analysis/test_report.py` and all golden
files are untouched in this rework; no label or baseline moved.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-25 · manager s-20261125-0810 — rework R1 verified; **accepted**

**Every Done-when box was re-run by the manager**, on the worker's image:

- [x] `docker compose exec -T ai pytest -q tests/matching tests/analysis` → **`140 passed in 17.89s`**
- [x] `docker compose exec -T ai pytest -q tests/golden` → **`18 passed in 1.72s`**
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`465 passed, 9 skipped in 78.75s`** ✓ (the flaky lease test passed on this run)
- [x] the canonical run (keys present) → **`5 failed, 467 passed, 2 skipped in 85.04s`** — the same
      five live provider tests, the **402** of the exhausted balance ✓ (not this task)
- [x] `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
- [x] **the scan probe** (the manager's own, wired the way the live code wires it): **no
      regression** — `checks_agreement` **1.000** on both variants, glue `label_agreement` **0.727**,
      terms **0.773**, the disagree list `01,04,05,15,21,22` (pair 20 out), 03/14 agree, 19 still
      `['freshness']`, and **all 93 spans** are the document's own slice ✓

**The two rework items, checked with the manager's own probes:**

1. **The score says what the report says** ✓ — `apps/ai/app/services/pipeline.py` builds the
   `certification_report` **before** the scorer and passes
   `held_certifications=[entry["name"] for entry in certifications.entries if entry["held"]]`.
   The manager's probe, in the pipeline's own order:

   ```
   the report's entries: [('AWS Certified DevOps Engineer - Professional', False)]
   -> the live path's cert_gate = 0.0   score = 71.7
   ```

   The **conservative** value, the score and the report **agree**, and the scorer, its formula, its
   weights and its bands were not touched (`AD-006`) — only the input ✓.
2. **Prose invents no credential** ✓ — the manager's four sentences now read `[]` from the
   requirement scan (*"This certificate"*, *"Our Certificate"*, *"Her certification"* and the plural
   *"Certified Kubernetes Administrators"*), and the corpus probe still finds **exactly one** wording
   credential across the 22 pairs — pair-20's genuine one ✓. The cost, measured on the
   scan-as-requirements path:

   | the JD says | before | now |
   |---|---|---|
   | `Python experience required.` | 100.0 (strong) | 100.0 (strong) |
   | `… This certificate is required for the role.` | 90.0 (moderate) | **100.0 (strong)** ✓ |
   | `… Her certification expired last year.` | 90.0 (moderate) | **100.0 (strong)** ✓ |
   | `… Certified Kubernetes Administrators.` | 62.5 (moderate) | **72.5 (moderate)** |

   The last row is the worker's honest nuance, and the manager agrees with it: that sentence still
   adds a **`kubernetes` skill** requirement — a JD that wants CKA holders wants Kubernetes people,
   and T-076 deliberately keeps a skill inside a certification's name. No credential is invented;
   the certificate gate stays **1.0**; the score moves for a **legitimate** skill gap.

**Accepted.** The credential the catalogue cannot name is named, never held, never scored as held,
and ordinary prose can no longer become a requirement. T-069's re-record can measure this path.

### 2026-11-25 · manager s-20261125-0720 — the report layer is right; the **score** still lies, and the wording scan invents credentials

**Every Done-when box was re-run by the manager**, on the worker's image:

- [x] `docker compose exec -T ai pytest -q tests/matching tests/analysis` → **`132 passed in 18.48s`**
- [x] `docker compose exec -T ai pytest -q tests/golden` → **`18 passed in 1.59s`**
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`456 passed, 9 skipped`** and one failure —
      `tests/queue/test_worker.py::test_a_long_handler_keeps_its_lease`. That test is a **clock
      test** (a 3-second lease, a 1-second heartbeat, a 2.2-second handler); it **passes alone**
      (`1 passed in 6.42s`) and **`tests/queue` passes on a re-run** (`35 passed, 1 skipped`). It is
      the known flake, not a regression.
- [x] `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
- [x] **the scan probe** (the manager's own, wired the way the live code wires it): `checks_agreement`
      **0.955 → 1.000** on both variants ✓, glue `label_agreement` **0.682 → 0.727** ✓, terms
      **0.727 → 0.773** ✓, the disagree list loses pair **20** (`01,04,05,15,21,22` glue) ✓, and
      **all 93 spans** are still the document's own slice ✓. Every number the worker reported,
      reproduced.

**The report layer is accepted.** The credential the catalogue cannot name is **named** (the
unmapped bucket and the warnings), it is **never held**, a catalogue credential behaves exactly as
before, and the worker's own regression — the first pass put the question in `MatchTable.unmapped`
and turned the recorded gate red — was found, reported and reverted. That was the right call: no
label moves in this task.

**But two things are not right, and the manager found both with its own probes.**

### 1 · The score still reads "met" for a credential nobody checked

The brief's second box — *"the certification gate does **not** read 'met' for an unverified
certification"* — holds in the **report layer** and fails in the **scoring path**. The scorer is
fed the raw lists (`apps/ai/app/services/pipeline.py:278-281`):

```
required_certifications=[cert.name for cert in requirements.certifications if cert.required],
held_certifications=[cert.name for cert in profile.certifications],
```

and `cert_gate = 1.0 if all(check.held ...)`. A profile that **claims** a credential the catalogue
cannot name therefore makes the gate read **met**. The manager's probe (the pipeline's own call):

```
the JD : "AWS Certified DevOps Engineer - Professional is required for this role. ..."
the CV : a profile that claims the same credential
-> the live path's cert_gate = 1.0   score = 81.7
   (the report's entry says held=False - the two would disagree)
```

So the product now **contradicts itself**: the report says *"not counted as held"* and the score says
the certification gate is met. Before this task both said "held" (wrongly); now they disagree.
**The fix belongs at the call site, not in `scoring/`** — the same "the caller decides" shape as
T-076: only the **verified** certifications may be passed as held.

**The brief's file list was the manager's defect.** `apps/ai/app/services/pipeline.py` was in
neither "may touch" nor "do not touch", so the worker could not close this hole without leaving the
scope. The list is amended below.

### 2 · The wording scan invents credentials out of ordinary prose

The scan's shape is right — it only fires on the **requirement** side, and only for a phrase the
catalogue cannot resolve — but the phrase test is too loose. The manager's probe:

| the document says | the scan invents |
|---|---|
| `This certificate is required for the role.` | **"This certificate"** |
| `Our Certificate of Completion must be current.` | **"Our Certificate"** |
| `Her certification expired last year.` | **"Her certification"** |
| `Candidates should be Certified Kubernetes Administrators.` | **"Certified Kubernetes Administrators"** (the catalogue's CKA is the singular, and its key carries the acronym) |

And it is **not** cosmetic. The manager's probe, scoring the scan-as-requirements path:

```
"Python experience required."                                   -> cert_gate 1.0   score 100.0   band strong
"Python experience required. This certificate is required ..."  -> cert_gate 0.0   score  90.0   band moderate
"Python experience required. Her certification expired ..."    -> cert_gate 0.0   score  90.0   band moderate
"Python experience required. Certified Kubernetes Administrators." -> cert_gate 0.0   score 62.5   band moderate
```

An invented credential is a requirement that can never be held → a **false gap**, a score penalty
and a band the candidate did not earn — the class this quest exists to remove. It is **dormant
today** (the only in-app caller of `scan.certifications` is nobody: the requirements chain uses
`scan.skills` only), which is why the corpus is clean: the manager's corpus probe finds **exactly
one** wording credential across the 22 pairs — pair-20's genuine one. The false rate only shows up
in prose — and in **T-069's re-record**, which measures this very path.

### Rework (R1) — the fix list, and nothing else changes

1. **The live scoring path must not count an unverifiable credential as held.** The call site
   (`apps/ai/app/services/pipeline.py`) passes only the **verified** certifications as held, so an
   unknown one leaves `cert_gate` at the **conservative** value (0.0) — and the report and the
   score say the **same** thing again. `scoring/**` stays untouched: the formula, the weights and
   the bands do not change (`AD-006`); only the **input** does.
2. **The wording scan must not invent a credential out of prose.** A wording credential must be a
   **name**, not an English phrase: the credential word must belong to a proper name (a capitalised
   word that is not a determiner, a pronoun or an adjective — *"This certificate"*, *"Our
   Certificate"*, *"Her certification"* are prose), and a **variant or plural** of a catalogue
   credential (*"Certified Kubernetes Administrators"*) must be recognised as **that** credential
   rather than as a new, unnameable one. The mechanism is the worker's choice; the **outcome** is
   fixed: **ordinary prose must never become a credential**.
3. **An invented credential must cost the candidate nothing** — the manager's four probe sentences
   above must leave the score and the band exactly as they are without them, and the corpus probe
   must still find **exactly one** wording credential (pair-20's).
4. The **tests must carry the prose probe**: the false-positive sentences above, and the plural of a
   catalogue credential, as regression cases.
5. Re-run every box. The scan probe's numbers must not regress
   (`checks_agreement` **1.000**, glue `label_agreement` **0.727**, pair 20 out of the disagree
   list, all 93 spans document slices).

**Nothing else in the task changes**: the report layer, the unmapped bucket, the warnings, the
"never held" rule, the requirement-side gate, the reverted matcher, and the refusal to move a
label or a baseline are all accepted as they stand.

### The brief's amendments (the manager's own defect)

- **Files you may touch** now also names `apps/ai/app/services/pipeline.py` — **one call site**, the
  `score_match_table(...)` call — because the second box cannot be met without it.
- The second box's wording is unchanged; its proof must be the **live path**, not only the report
  layer: the pipeline's own call must read `cert_gate == 0.0` for an unverifiable credential.
