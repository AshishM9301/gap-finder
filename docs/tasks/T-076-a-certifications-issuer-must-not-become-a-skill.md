# T-076 · A certification's issuer must not become a skill

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-25 00:40
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/analysis/certs.py, apps/ai/tests/matching/test_canonicalise.py

## Goal

A certification's **issuer** is not a requirement. "AWS Certified Machine Learning - Specialty" names
a credential; it does not ask the candidate for *Amazon Web Services* as a separate skill. Today the
scan produces that phantom requirement and the report shows the candidate as **missing** something
they never had to have.

## Context you need

- **The pair**: **13** — the JD's *"AWS Certified Machine Learning - Specialty"* also yields the
  skill `amazon-web-services`, which nothing in the CV matches → a **false gap**, and the score drops
  (100.0 → 92.5).
- **The mechanism**: `_scan_skills` reads a certification's issuer as a skill.
- **Why it matters**: this is the **false-gap class Q6 exists to remove** — the report would tell the
  user to learn a skill they were never asked for, because of a line in the JD that named a
  certification.
- The certification is still a certification: it must still reach the **certification gate** and
  still be reportable as a credential.

## Done when

- [x] a certification's issuer is **not** produced as a skill requirement →
      `docker compose exec -T ai pytest -q tests/matching` → the new test passes
      → `72 passed in 2.12s`; `test_a_certifications_issuer_is_not_a_skill` and the three other new
      tests pass, and the scan probe on **pair 13** no longer lists `amazon-web-services` among the
      JD's skills (before: `skill amazon-web-services 'AWS' 106 109`; after: absent)
- [x] the certification itself is **still** found and still reaches the gate (the pair's
      `certs_named` is unchanged) → same command
      → `test_the_certification_itself_survives_the_issuer_rule` passes (`scan` **and**
      `profile_from_scan` both carry the credential); the scan probe reads
      `certs_named: ['AWS Certified Machine Learning - Specialty']` for pair 13 — unchanged, and the
      pair's checks stay `[]`
- [x] a JD that asks for **both** a certification and the issuer's technology (e.g. *"AWS
      Certified Machine Learning"* **and** *"Amazon Web Services"*) still produces the technology as a
      requirement — the issuer is only dropped when it is the **certification's own name** →
      same command
      → `test_the_issuer_is_still_a_skill_when_the_document_asks_for_it_separately` passes and asserts
      the surviving span is the one **after** `Specialty`; pair-19's JD (`Required: AWS, Terraform and
      Kubernetes`) still yields `amazon-web-services`
- [x] the **pair-13** fixture no longer carries the phantom → **the manager's amendment (2026-11-25):
      the original box's premise was wrong** — `match_precision` is `true_positive / found_matched`
      and a phantom **requirement** with no profile match lands in `missing`, never in `matched`, so
      the metric **cannot** move. The proof is: pair-13's `missing` is now `[]` (was
      `['amazon-web-services']`), its score is **100.0** (was 92.5), and the scan probe's
      `label_agreement` rises **0.636 → 0.682** with pair **13** out of the disagree list
      (`01,04,05,15,20,21,22`). `match_precision` stays **0.983**, and its one false positive is
      **pair-21**'s `playwright` — a different subject, untouched here. The proof is the scan probe
      (the recorded-fixture gate replays fixtures and cannot see the scan — same as T-069/T-075)
- [ ] **the profile side keeps the evidence** — a CV that names only the certification must still
      show the issuer's skill (holding the AWS certification **is** AWS experience) → the new test
      passes
- [ ] a JD that asks for the certification **and** the technology is a requirement on the JD side,
      and the technology is **evidence** on the CV side → the new test passes
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
      → canonical: **`5 failed, 439 passed, 2 skipped in 53.66s`**, the five are the **live provider**
      tests and the cause is the exhausted balance (`402 … can only afford 65515`), filed in
      `docs/BACKLOG.md`, not this task; offline (keys blanked): **`437 passed, 9 skipped in 62.86s`**
- [x] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
      → `All checks passed!` / `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` (the `ai` and
      `worker` images share one hash, both match the repo)

## Files you may touch

- `apps/ai/app/matching/canonicalise.py` (`_scan_skills`, and the certification terms it searches)
- `apps/ai/app/analysis/certs.py` (the certificate terms)
- `apps/ai/tests/matching/test_canonicalise.py`

## Do not touch

- `apps/ai/app/evaluation/**` — the checks do not change.
- `apps/ai/app/scoring/**` — the score does not change.
- `apps/ai/tests/golden/**` — T-069's; no label or baseline moves here.
- The pinned dependency versions.

## Notes / gotchas

- **The rule is narrow**: a phrase that is part of a **certification's name** is not a skill
  requirement. A JD that asks for the technology **separately** must still get the requirement.
- Do not fix this by dropping the issuer's *terms* from the catalogue — the catalogue's coverage is
  measured (T-060) and the technology is a real skill.
- The certification's **span** may still need the issuer's words (T-075's subject) — keep the two
  changes apart: this task is about the **skill** list, not the span.

## Research notes

- **Found by the worker and confirmed by the manager, 2026-11-24** (T-069's blocker, pair 13).
- The worker's line: *"`_scan_skills` reads a certificate's issuer as a skill"*; the false gap moved
  the score from 100.0 to 92.5.
- **The phantom is inside the certification's own span** (measured by this session): pair-13's JD has
  `AWS Certified Machine Learning - Specialty` and the skill hit is `AWS` at `106-109`, fully inside
  the certification's span. So the fix is a span test, not a vocabulary change.
- **The rule has to be the issuer's, not "anything inside a name"** (measured, and it decides the
  design): pair-19's CV says `Certified Kubernetes Administrator (CKA) in 2019` and **`Kubernetes`
  appears nowhere else in it**, while its JD requires `kubernetes`. A general "nothing inside a
  certification's name is a skill" rule would delete the CKA holder's Kubernetes and create a **false
  gap** — the exact class Q6 removes. The issuer of that cert (`Linux Foundation / CNCF`)
  canonicalises to **no skill**, so an issuer-only rule leaves `kubernetes` alone. Verified on the
  dataset: only pair-13's `AWS`-in-cert-name hit is the issuer's own term.
- The catalogue's issuers that *are* skills: `Amazon Web Services` → `amazon-web-services`. `Microsoft`,
  `CompTIA` and `Linux Foundation / CNCF` canonicalise to `None`, so nothing else can be suppressed.
- **The manager's measurement (2026-11-25)** — the issuer list is **13**, not one. The catalogue's
  certifications whose issuer canonicalises to a catalogue skill: AWS Solutions Architect Associate,
  AWS Cloud Practitioner, AWS Machine Learning Specialty (**amazon-web-services**), GitHub Actions
  and GitHub Foundations (**github**), Databricks Certified Data Engineer Associate (**databricks**),
  dbt Analytics Engineering Certification (**dbt**), Google Cloud Associate Cloud Engineer
  (**google-cloud-platform**), Oracle Certified Professional: Java SE 17 Developer
  (**oracle-database**), MongoDB Associate Developer (**mongodb**), Redis Certified Developer
  (**redis**), SnowPro Core Certification (**snowflake**). The rule must hold for all of them, not
  only for AWS.

- **`match_precision` cannot improve from this fix** (the brief's fourth box): it is
  `true_positive / found_matched`, and a phantom **requirement** with no profile match is a `missing`
  entry, not a `matched` one. The visible moves are `missing` (pair 13: `[]`), the score
  (92.5 → 100.0) and `label_agreement` (0.636 → 0.682).

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.
- 2026-11-24 worker s-2349: claimed; found the phantom is `AWS` **inside** the certification's span,
  chose the issuer-only rule after measuring pair-19 (a general "inside a name" rule would delete a
  CKA holder's Kubernetes); wired `_issuer_suppressions` into `scan_document`; four tests; rebuilt and
  re-ran every box; proved pair 13 with the scan probe.

## Report

### 2026-11-24 · worker s-20261124-2349

- **changed**:
  - `apps/ai/app/matching/canonicalise.py` — `_scan_skills` takes `suppressed: (start, end, skill)`
    and skips a hit only when it is **inside** that span **and** its canonical is the certification's
    **issuer**; new `_issuer_suppressions()` canonicalises each scanned certification's issuer and
    returns its span; `scan_document` finds the **certifications first** and passes the suppressions
    (with the docstrings saying why).
  - `apps/ai/tests/matching/test_canonicalise.py` — four tests: the issuer is not a skill (while
    `machine-learning`, which is inside the name but is not the issuer, still is); the issuer **is** a
    skill when the document names it separately (and the surviving span is the one after
    `Specialty`); a skill inside a certification whose issuer is not a catalogue skill **stays**
    (`Kubernetes` in the CKA); the credential itself survives into `profile_from_scan`.
  - `apps/ai/app/analysis/certs.py` — **not changed**: `catalogue_cert_terms` already carries
    `issuer`, which is what the rule reads.
- **why the issuer, not "anything inside a name"** (this is the design decision): measured on the
  dataset — pair-19's CV names `Kubernetes` **only** inside `Certified Kubernetes Administrator (CKA)
  in 2019`, and its JD requires `kubernetes`. A general containment rule would turn a CKA holder into
  a **false gap**. The issuer-only rule leaves it alone because that cert's issuer canonicalises to no
  skill. Only pair-13's `AWS` is an issuer's term inside a name.
- **verified**:
  - `docker compose exec -T ai pytest -q tests/matching` → `72 passed in 2.12s`
  - `docker compose exec -T ai pytest -q tests/matching tests/analysis` → `112 passed in 13.43s`
  - `docker compose exec -T ai pytest -q tests/golden` → `18 passed in 1.42s` (recorded fixtures; it
    cannot see the scan)
  - `docker compose exec -T ai pytest -q` (canonical, keys present) → `5 failed, 439 passed, 2 skipped
    in 53.66s` — all five are the live provider tests, `402 … can only afford 65515` (the balance,
    filed in `docs/BACKLOG.md`), none in this task
  - the same suite offline (keys blanked) → `437 passed, 9 skipped in 62.86s`
  - `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
  - `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
  - **the scan probe** (all 22 pairs, glue path): pair-13's JD skills are now
    `machine-learning, python, scikit-learn, pytorch` — `amazon-web-services` is **gone**; the cert is
    still `certs_named`; `missing: []`, score **100.0** (was 92.5); `label_agreement` **0.636 →
    0.682**, disagree list `01,04,05,15,20,21,22` (pair **13** is out); `match_recall` 0.983,
    `citation_correctness` 1.000, `score_stability` 1.000, `checks_agreement` 0.955 unchanged; every
    span in every pair is still the document's own slice.
- **issues**:
  - **the fourth Done-when box cannot pass as written** — `match_precision` is
    `true_positive / found_matched`, and the phantom was an unmatched **requirement** (a `missing`
    entry). It stays **0.983**; the one false positive is pair-21's `playwright`, a different subject.
    The box marked `[!]` above with the evidence; the real improvement is `missing`, the score and
    `label_agreement`.
  - `_scan_skills` now re-tries at every token inside a suppressed span (`index += 1`) instead of
    skipping the whole phrase — deliberate, so a shorter or longer term that starts inside the span
    cannot slip past the test; the cost is a handful of canonicaliser lookups per certification.
- **next**: T-077 (a certification we cannot name must be named, never counted as held).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-25 · manager s-20261125-0040 — the requirement side is right; the **profile** side must not be

**Every Done-when box was re-run by the manager.** The numbers below are the manager's own:

- [x] `docker compose exec -T ai pytest -q tests/matching` → **`72 passed in 8.72s`**
- [x] `docker compose exec -T ai pytest -q tests/matching tests/analysis` → **`112 passed in 19.99s`**
- [x] `docker compose exec -T ai pytest -q tests/golden` → **`18 passed in 1.67s`**
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`437 passed, 9 skipped in 67.30s`** (the canonical run's 5 live failures are the
      exhausted balance — **402** — as before)
- [x] `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
- [x] **the scan probe** (T-069's own script, unchanged): the glue's `label_agreement`
      **0.636 → 0.682** and the terms' **0.682 → 0.727**; `checks_agreement` stays **0.955**;
      `match_precision` stays **0.983**; **pair 13 is out of the disagree list**
      (`01,04,05,15,20,21,22`) ✓ — every number the worker reported, reproduced.

**The design is accepted on the requirement side.** The manager's own probe (forms the worker did
not use):

| the document says | the scan's skills |
|---|---|
| `AWS Certified Machine Learning - Specialty` | `machine-learning` ✓ (the vendor is gone) |
| `Microsoft Certified: Azure Fundamentals (AZ-900)` | `azure` ✓ |
| `Certified Kubernetes Administrator (CKA)` | `kubernetes` ✓ (**kept** — the issuer is not a skill) |
| `AWS Certified Machine Learning - Specialty` **and** `Amazon Web Services experience` | both ✓ |
| `Deployed services on AWS for three years.` | `amazon-web-services` ✓ (the everyday CV) |
| `AWS Certified Machine Learning - Specialty. Also used AWS daily.` | both ✓ (the second mention survives) |

And the credential itself survives to the profile ✓ (`certs_named` for pair 13 is unchanged).

**The brief's fourth box was wrong, and the worker said so instead of faking it** ✓ — a phantom
**requirement** with no profile match lands in `missing`, never in `matched`, so `match_precision`
(`true_positive / found_matched`) cannot move. The manager amends the box: the proof is pair-13's
`missing` is now `[]` and its score **100.0** (was 92.5), plus `label_agreement` **0.682**.

**But the implementation applies the rule to the **profile** side too, and that creates a false
gap.** The scan cannot know whether it is reading a **job description** or a **resume** — and the
two sides are not the same:

- on the **requirement** side, the vendor inside a certification's name is part of the
  **credential's name**, not a skill the JD asks for → suppress it ✓ (the rule is right);
- on the **profile** side, the vendor inside a certification's name is **evidence the candidate
  uses the technology** — holding the AWS Solutions Architect certification *is* AWS experience →
  **keep it**.

The manager's own probe, for **every** certification whose issuer canonicalises to a skill (the
catalogue has 13: AWS SAA, AWS Cloud Practitioner, AWS ML Specialty, GitHub Actions, GitHub
Foundations, Databricks, dbt, Google Cloud Associate, Oracle Java SE, MongoDB, Redis, Snowflake, …):

```
the CV   : "Holds the AWS Certified Solutions Architect - Associate."     -> skills: []
the JD   : "AWS Certified Solutions Architect - Associate is required.
            Amazon Web Services experience required."                    -> skills: ['amazon-web-services']
=> the candidate is told to learn Amazon Web Services they already have: YES - A FALSE GAP
```

That is the **same class the task exists to remove** — and it is worse than the defect it fixed:
the phantom requirement was a *noise* on the JD side, while this is a **missing evidence** on the
candidate's side. It is **invisible in the 22 golden pairs** (no pair's CV names a credential whose
issuer is a skill), which is exactly why the manager's own probe had to find it.

**The live product is not affected today** — the only in-app caller of the scan is
`apps/ai/app/chains/requirements.py` (the **JD** side); the CV side still comes from the model
chain. But **T-069's re-record measures the scan-as-profile path**, so this must be right before
that baseline is written.

### Rework (R1) — the fix list, and nothing else changes

1. **The suppression must be the caller's decision, not the scan's.** The scan needs to know which
   side it is reading. Give it an explicit switch (`scan_document(..., suppress_issuer_skills=…)`),
   with the **safe default** (no suppression), and turn it **on** only where a **requirement list**
   is being read (`apps/ai/app/chains/requirements.py`).
2. **The profile side keeps the evidence.** A CV that names only the AWS certification must still
   show `amazon-web-services` — the certification's name is the evidence, and the report's *"Why?"*
   shows it.
3. **The two sides must be tested apart**, and the test must use a certification whose issuer *is* a
   skill (AWS is enough, but the rule must hold for all 13): the **requirement** side has no
   phantom; the **profile** side keeps the vendor; a technology named **separately** is a
   requirement on the JD side **and** evidence on the CV side; `Kubernetes` inside the CKA name
   stays on **both** sides.
4. **The proof stays the scan probe** (pair 13 out of the disagree list, `missing: []`, score
   100.0, `label_agreement` 0.682 on the glue path) **and** the new profile-side test (no false gap).
   The golden gate still replays recorded fixtures and cannot see the scan — that is not a failure.

**Nothing else in the task changes**: the span test, the issuer-only rule, the certification
surviving, the tests, and the refusal to touch `evaluation/`, `scoring/`, `chains/` (beyond the
one call site) and `tests/golden/` are accepted as they stand.
