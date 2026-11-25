# T-069 · The re-recorded golden dataset and the baseline

- status: done
- quest: Q6
- depends: T-075, T-076, T-077, T-078, T-079
- owner: s-20261125-1400
- updated: 2026-11-25 16:00
- files: apps/ai/tests/golden/dataset/, apps/ai/tests/golden/golden_gate.py, apps/ai/tests/golden/baseline.json, apps/ai/tests/golden/test_golden_gate.py, apps/ai/tests/golden/conftest.py, scripts/eval_runner.py, docs/EVAL.md

## Goal

The golden gate is the only automated defence this product has, and it is **blind** to everything
this quest changes: it replays the chains' **recorded output** as fixtures and never re-runs a chain.
A change to what the chains are fed — or to the extraction itself — is invisible to it.

The fix is **not** a rebuild. It is a **re-record**: the same 22 pairs, the same hand labels, the
same six metrics, the same CI job — with the extraction input replaced by the scan's output. The
baseline moves, and it moves as a **documented decision**.

"Good" means: the gate measures the new extraction, the baseline records why the numbers moved, and
the old fixtures remain as the contract test for the deterministic surface.

## Context you need

- `docs/EVAL.md` — **read all of it.** §5 is the rule this task exists to satisfy.
- `apps/ai/tests/golden/golden_gate.py` — `load_pair`, `run_pair`, `METRIC_NAMES`, the baseline floor.
- `apps/ai/tests/golden/test_golden_gate.py` — the dataset's own invariants, including `SAFE_PHRASES`
  and the "no personal data" scan.
- `apps/ai/tests/golden/baseline.json` — `golden-v1`, 22 pairs, all six metrics at 1.000.
- `scripts/eval_runner.py` — the human-readable runner.

## Done when

- [x] `docker compose exec ai pytest -q tests/golden` → passes, and **the six metrics are printed** in
      the terminal summary
- [x] Each of the 22 pairs has **two** fixture sets: the recorded chain output (kept, as the
      deterministic-surface contract) **and** the scan's output (new) - and the metrics are measured
      over the new one
- [x] The hand labels are **unchanged** — **except where the document's own text contradicts them**:
      a label that the fixture's text refutes may be corrected, and **every correction must be named
      in the baseline's decision block** (the manager's ruling, 2026-11-24: the labels for **04**
      (*"wrote unit tests with pytest"* — the label omits pytest), **21** (*"ran end-to-end testing in
      Playwright"* — the label calls it a gap) and **15** (*"Built forecasting models"* — the
      catalogue's own alias says *"forecasting"* is that skill) are wrong). The test asserts the
      labels did not move **except where the decision block names the correction**
- [x] Every fixture still **resolves**: the loader validates each quote through
      `resolve_evidence`, `require_in_quote` and `require_number`, and refuses a fixture that could
      not have come out of the pipeline
- [x] the baseline's **decision block** names: the pairs that are **known-wrong** in the scan and the
      tasks that fix them (T-075 … T-079), the pairs that are the **known `unmapped` limit** (05, 22 —
      the labels already expect the question), and the **label corrections** above — each with a reason
- [x] The baseline records the **new** numbers **and the reason** they moved - which metric, by how
      much, which pairs, and why the new behaviour is correct - and `docs/EVAL.md` says so in prose
- [x] The gate still **fails** when a metric drops, when the dataset shrinks, and when the extraction
      is deliberately broken - all three proven by a deliberate break and a restore
- [x] `python scripts/eval_runner.py --json` → the same numbers as the gate, exit 0
- [x] `docker compose exec ai ruff check .` → clean
- [x] `docker compose exec ai ruff format --check .` → clean

## Files you may touch

- `apps/ai/tests/golden/dataset/` (the pair files)
- `apps/ai/tests/golden/golden_gate.py`, `baseline.json`, `test_golden_gate.py`, `conftest.py`
- `scripts/eval_runner.py`
- `docs/EVAL.md`

## Do not touch

- `apps/ai/app/**` — **no product code changes in this task.** If the gate cannot pass without one,
  that is a blocker, not a licence to change the pipeline.
- `docs/PLAN.md` §5 — the formula is the contract; the gate reads it
- `apps/ai/tests/catalog/**`

## Notes / gotchas

- **Never lower a baseline to make a build green.** That is the failure mode this whole document
  exists to prevent. If a metric drops, find out which side is wrong and fix that side.
- **The labels are the truth; the fixture is the extraction.** The labels were written by hand from
  the two documents, independently of the fixture. If the new extraction disagrees with a label, one
  of them is wrong — decide which, and write down why.
- **The dataset holds no personal data**, and the tests enforce it: every capitalised two-word phrase
  must be on the `SAFE_PHRASES` allow-list, and there must be no `@` and no phone-like digit run. A new
  fixture with a new phrase needs a human check.
- **`expected_failed_checks` may legitimately move** when a defect is fixed — and that is a
  *deliberate* label change, in the same change, with the reason. `checks_agreement` fails until you
  do it; that is on purpose.
- **The reference year is pinned** in the baseline (`reference_year: 2026`) because the freshness
  check reads a year. Moving it is a deliberate baseline decision.
- If the pair count changes, `dataset_pairs` in `baseline.json` changes with it.

## Research notes

- `docs/EVAL.md` §2–§8 — the dataset's shape, the metrics, the baseline rules, and how to add a
  pair. **Do not re-derive any of it.**
- `docs/tasks/T-043-the-golden-dataset-and-ci.md` and `T-043b-…` — the two defects the gate found,
  and the shape of a baseline change that was accepted.

## Work log

- 2026-11-24 s-20261124-2204: claimed T-069. Built the scan's extraction for all 22 pairs under two
  mappings of the scan → the chain's shape, measured both through `run_gate`, and stopped at the
  blocker: four pairs' numbers can only be called *correct* by fixing `apps/ai/app/**`, which this
  task forbids. No product code, no label and no fixture was edited.
- 2026-11-25 s-20261125-1400: re-recorded all 22 pairs over the scan on top of T-075…T-079. Each pair
  now carries two fixture sets; the measured set is the scan's own output and the chains' recording
  is pinned by fingerprint. The labels moved only in 04, 15 and 21, each named in the `golden-v2`
  decision block. Gate green: five metrics at 1.000 and `label_agreement` 0.909 (20/22; 05 and 22 are
  the known `unmapped` limit). Report below.

## Report

### 2026-11-24 · worker s-20261124-2204

- **changed**: nothing — the re-record is blocked before it can be built honestly (see `## Blocker`).
  The committed gate is untouched and still green: `pytest -q tests/golden` → `18 passed`, the six
  metrics at `1.000` over `golden-v1`.
- **measured**: the scan's output through the deterministic surface, twice (the generous mapping and
  the faithful glue), for all 22 pairs. Both are red; the table is in the blocker.
- **verified**: the reproduction script at the end of the blocker prints the six metrics and the
  disagreeing pair ids in the ai container.
- **issues**: 9 of 22 pairs disagree with the hand labels on the generous mapping (10 with the glue).
  Four are the scan being wrong and live in `apps/ai/app/**`; two are hand-label errors the recorded
  fixture shares; two are the `unmapped` limit the quest already names; one is the score losing its
  seniority input; one is a judgement call on an alias.
- **next**: the manager's decision (see **needs**, below).
- **`## Done when`**: none ticked — no file in this task's list changed. That is the blocker, not an
  oversight.

## Blocker

### 2026-11-24 · worker s-20261124-2204

- **failed**: the re-record cannot be built inside this task's constraints. Measured over the scan's
  output, the gate reports:

  ```
  dataset: 22 pair(s), reference year 2026, baseline golden-v1
  match_recall          = 1.000  (baseline 1.000)
  match_precision       = 0.983  (baseline 1.000)
  citation_correctness  = 1.000  (baseline 1.000)
  label_agreement       = 0.682  (baseline 1.000)
  checks_agreement      = 0.864  (baseline 1.000)
  score_stability       = 1.000  (baseline 1.000)
  verdict: FAIL
  disagree: 03,04,05,13,14,15,20,21,22 (9/22)
  ```

  (The **generous** mapping: the profile's `name` is the document's own `term`, which already assumes
  the glue bug below is fixed. The **faithful** mapping — `profile_from_scan`, the only code that
  turns a scan into a `CandidateProfile` — is worse: `match_recall 0.983`, `label_agreement 0.636`,
  10/22.)

- **worker diagnosis**: the deterministic scan is not yet a drop-in replacement for the recorded
  extraction on the edges this dataset exists to cover. **Four** of the nine are the scan being wrong
  — a false gap, a false freshness failure, and a required certification that disappears — and every
  fix for them is in `apps/ai/app/**`, which this task's `## Do not touch` forbids ("If the gate
  cannot pass without one, that is a blocker, not a licence to change the pipeline"). **Two** are
  hand-label errors the recorded fixture happens to share, so `golden-v1`'s `1.000` never covered
  them. **Two** are the `unmapped` limit the quest already names. **One** is the score losing its
  seniority input when the scan leaves `roles` empty. The baseline sentence this task requires —
  *which metric moved, by how much, which pairs, and why the new behaviour is correct* — cannot be
  written honestly for four pairs, so the re-record cannot land at the measured numbers.

- **tried**:
  - the faithful mapping — `profile_from_scan(cv_scan)` + requirements from `scan_document(jd_text)`
    (`name` = the document's `term`, `flag_signal` for required, `min_years` from the JD's own years);
    this is what the switchover would produce today;
  - the generous mapping — the profile keeps the document's own words too (EVAL §7.3's rule);
  - both are in the reproduction script; both are red;
  - refused: hand-editing a fixture to add a span the scan did not produce; editing a hand label
    (`## Done when` forbids it, and one test is meant to prove they did not move); touching
    `apps/ai/app/**`.

- **needs**: a decision on the three label questions, a decision on the two `unmapped` pairs, four
  fix tasks (the manager numbers them), then T-069 reissued.

### The nine, pair by pair

| pair | metric it trips | scan vs label | whose fault | where the fix is |
|---|---|---|---|---|
| 03, 14 | `checks_agreement` | `freshness` fails; the label expects it to pass | **scan** | the held cert's span stops at the name, so `(2025)` / `(2024)` is outside it (`_scan_certifications`) |
| 13 | `match_precision` (`missing`) | the JD's "AWS Certified Machine Learning - Specialty" also yields a **nice-to-have skill** `amazon-web-services`, unmatched → `nice_to_have` 1.0 → 0.5, score 100.0 → 92.5 | **scan** | `_scan_skills` reads a certificate's issuer as a skill |
| 20 | `checks_agreement`, `label_agreement` | the required "AWS Certified DevOps Engineer - Professional" is outside the catalogue, so the scan cannot see it: `certs_named` empty, `catalogue` never fires, `cert_gate` 0.0 → 1.0, score **90.0 → 100.0** | **scan** (a silent loss) | nothing names a certification outside the catalogue |
| 05 | `label_agreement` | "Quantum Basket Weaving" is unseeable; the label wants it as a question | **scan / known limit** | no JD-side extractor for a phrase outside the catalogue (T-065 is the CV side) |
| 22 | `label_agreement` | "Underwater Origami" is unseeable | **known limit** | needs a model/NER; the quest names it (`Q6` §Notes) |
| 04 | `label_agreement` (`excess`) | the scan holds `pytest`; the label's `skills_held` omits it although the CV says "wrote unit tests with pytest" | **label** | the hand label |
| 21 | `label_agreement` (`matched`, `missing`) | the scan matches `playwright`; the label calls it a gap although the CV says "ran end-to-end testing in Playwright"; `nice_to_have` 0.0 → 1.0, score 85.0 → 100.0 | **label** | the hand label |
| 15 | `label_agreement` (`excess`) | the scan holds `time-series-forecasting` from "Built forecasting models"; the label omits it | **judgement** | the label, or the `forecasting` alias |
| 01 | (glue only) `match_recall`, `match_precision` | `profile_from_scan` names the skill "REST APIs"; `canonicalise("REST APIs")` → `None` → a false gap **and** an unmapped question | **scan glue** | `profile_from_scan`'s `display_name` |

### The four that cannot be called correct

1. **pair-13** — a certification's issuer becomes a phantom requirement: the exact false-gap class Q6
   exists to remove.
2. **pair-03 / pair-14** — a certification the candidate holds, dated 2025 and 2024, is reported as
   unprovable. The scan's span is the name only, so `_freshness` never sees a year: it now fails on
   **every** held certification in the dataset (pair-19 agrees only because its label already expects
   the failure — for the same missing year). `freshness` becomes "false for any report that holds a
   certification", which puts `low_confidence` on every one of them.
3. **pair-20** — a required certification disappears and the score goes **up** to 100.0. Q6's
   acceptance is "anything the analysis cannot see must be said"; this is the opposite, and it is the
   one I would not sign.
4. **pair-01** (only if the gate measures the glue) — a skill the CV states becomes a gap. Under the
   generous mapping it disappears, but then the gate is not measuring the path that will ship.

Two more things the manager should see, because they are not label disagreements:

- **the score moves where the extraction moves it**: pair-10 61.7 → 71.7 (`seniority_delta` 1 → 0 and
  `experience_fit` 0.0 → 0.5) because the scan leaves `roles` empty — by T-064's deliberate rule — so
  a two-year candidate stops being penalised against a six-year JD. The formula and the bands are
  unchanged (`AD-006`); the input is not.
- **the scan → chain shape is not total**: a certification written only as its acronym is scanned as
  `name = "Certified Kubernetes Administrator (CKA)", term = "CKA"`, and the loader's
  `require_in_quote(name, quote)` refuses it (verified: "The cited evidence does not support the
  claim."). The 22 pairs spell every cert out, so this does not bite today, but the re-record must
  decide what a **scan fixture's** contract is — the chain's name-in-quote rule, or the evidence span.

### What the baseline would have to say

- The honest `golden-v2` would be `label_agreement 0.682`, `checks_agreement 0.864`,
  `match_precision 0.983`, with a `decision` block naming 03, 13, 14, 20 as **known-wrong**, 04 and
  21 as **label errors**, 05 and 22 as the **known `unmapped` limit**, and 15 as a judgement call.
  That is a written claim about the product, but not the one this task asks for ("why the new
  behaviour is correct"), and §5's rule is explicit that a lower number must be a claim one can
  defend. For four pairs I cannot.
- So I stopped rather than commit a green gate over a wrong floor. **Recommendation**: fix the four
  first (they are small and local), settle the label questions, then reissue T-069 — the layout work
  (two fixture sets, the labels-did-not-move test, the recorded-set contract test, the `golden-v2`
  baseline, `docs/EVAL.md` §2/§5) is then mechanical, about an hour.

### Reproduce with

Save this as `scan_probe.py` (it is not committed) and run it from the repo root:

```bash
docker compose exec -T ai python - < scan_probe.py
```

```python
import dataclasses, sys
sys.path.insert(0, "/app/tests/golden")
import golden_gate as gg
from app.analysis.certs import catalogue_cert_terms
from app.catalog.seed import build_catalog
from app.chains.requirements import flag_signal
from app.chains.support import Page
from app.matching.canonicalise import Canonicaliser, profile_from_scan, scan_document
from app.parsers.base import detect_sections
from app.schemas.profile import CandidateProfile, Certification, Skill, YearsOfExperience
from app.schemas.requirements import CertificationRequirement, MinimumYears, Requirements, SkillRequirement

rows = build_catalog()
canon = Canonicaliser(rows)
terms = catalogue_cert_terms(rows)


def page(text, artifact):
    return Page(text=text, start=0, end=len(text), source=artifact, number=1)


def requirements(jd_scan, jd_text):
    sections = detect_sections(jd_text)
    skills = []
    for item in jd_scan.skills:
        signal = flag_signal(jd_text, item.evidence, sections)
        skills.append(SkillRequirement(name=item.term, required=(signal.required if signal else True), min_years=None, evidence=item.evidence))
    certs = []
    for item in jd_scan.certifications:
        signal = flag_signal(jd_text, item.evidence, sections)
        certs.append(CertificationRequirement(name=item.name, required=(signal.required if signal else True), evidence=item.evidence))
    years = MinimumYears(value=jd_scan.years.value, evidence=jd_scan.years.evidence) if jd_scan.years else None
    return Requirements(skills=skills, min_years=years, certifications=certs)


def profile_from_terms(cv_scan):
    return CandidateProfile(
        skills=[Skill(name=item.term, evidence=item.evidence) for item in cv_scan.skills],
        years=YearsOfExperience(value=cv_scan.years.value, evidence=cv_scan.years.evidence),
        certifications=[Certification(name=item.name, issuer=item.issuer, evidence=item.evidence) for item in cv_scan.certifications],
    )


def build(profile_for):
    pairs = []
    for pair in gg.load_pairs():
        cv = scan_document(pair.cv_text, canon, pages=[page(pair.cv_text, pair.cv_artifact)], certificates=terms)
        jd = scan_document(pair.jd_text, canon, pages=[page(pair.jd_text, pair.jd_artifact)], certificates=terms)
        pairs.append(dataclasses.replace(pair, profile=profile_for(cv), requirements=requirements(jd, pair.jd_text)))
    return pairs


for label, profile_for in (("terms", profile_from_terms), ("glue", profile_from_scan)):
    pairs = build(profile_for)
    run = gg.run_gate(pairs=pairs)
    print(label)
    print("\n".join(run.lines()[:8]))
    bad = [
        pair.id.split("-")[1]
        for pair, outcome in zip(pairs, run.outcomes, strict=True)
        if not gg._labels_agree(pair, outcome)
        or outcome.failed_checks != list(pair.labels["expected_failed_checks"])
    ]
    print("disagree:", ",".join(bad), "(%d/%d)" % (len(bad), len(pairs)), "\n")
```

`run_gate(pairs=...)` still compares against the committed `golden-v1` baseline, so the `verdict` line
above is the real one a re-recorded gate would print.

## Manager diagnosis

### 2026-11-24 · manager s-20261124-2300 — the blocker, reproduced, and the ruling

- **reproduced: yes** → the manager ran the worker's own script, unchanged, and every number
  matches: the metrics are identical (terms: recall 1.000, precision 0.983, citations 1.000, labels
  **0.682**, checks **0.864**, stability 1.000, `verdict: FAIL`; the glue: recall **0.983**, labels
  **0.636**), and the disagreement is **9/22** (terms) and **10/22** (glue) on the same pairs the
  worker named: 03, 04, 05, 13, 14, 15, 20, 21, 22 (+ 01 on the glue).
- **one note on the record:** the script *quoted* in the worker's report reads
  `if gg._labels_agree(pair, outcome) or ...` — it flags the pairs that **agree**. With the
  predicate corrected (`not _labels_agree(...)`) the list is exactly the worker's nine. The blocker is
  real; the paste has a typo.

**The worker's diagnosis and the manager's agree on the facts.** The manager's own reading of the
documents' text adds the two label decisions:

| pair | the document says | the label says | the manager's ruling |
|---|---|---|---|
| **04** | *"wrote unit tests with pytest"* | `skills_held` omits **pytest** | the **label is wrong** — the CV says it |
| **21** | *"ran end-to-end testing in Playwright"* | playwright is a **gap** | the **label is wrong** — the CV says it |
| **15** | *"Built forecasting models with Python, pandas and scikit-learn"* | `skills_held` omits **time-series-forecasting** | the **scan is right**: the catalogue's own alias says *"forecasting"* is a spelling of that skill, and "forecasting models with pandas" **is** time-series work. The **label** is the cautious outlier → correct it, with a note |
| **05** | the JD says *"Experience with Quantum Basket Weaving is required"* | `requirement_unmapped: ["Quantum Basket Weaving"]` | the **known `unmapped` limit** ✓ — the label already expects the question; the re-record must record it as the limit, not as a defect |
| **22** | the CV says *"practised Underwater Origami at weekends"* | `profile_unmapped` expects it | the **known limit** ✓ |

**The root cause of the four real defects is one thing.** The scan emits the matched **term** as the
evidence, but everything downstream needs the evidence to **carry its context**: the **year** next to
a certification (`freshness` can never see it → every held certification fails → `low_confidence` on
every report that holds one), the **issuer's** own words (an issuer becomes a phantom skill → a
false gap), a **name the canonicaliser can resolve** ("REST APIs" → a false gap), and a
**certification the catalogue cannot name** (it vanishes → the gate claims "met" → the score goes
**up** → the report says the user is ready about something nobody looked at).

**The manager's rulings:**

1. **The four scan defects get four fix tasks** (T-075 … T-078) — all small, all local, all in
   `apps/ai/app/**`, which this task must not touch.
2. **The "the labels are the truth" rule must be amended.** A hand label that the **document's own
   text contradicts** may be corrected — with the correction **named in the baseline's decision
   block** (04, 21, 15). The test that asserts "the labels did not move" becomes "the labels did not
   move **except where the decision block names the correction**". A rule that forbids fixing a
   label which contradicts its own document cannot be kept.
3. **The two `unmapped` pairs stay questions** — the known limit the quest already names; the
   baseline's decision block records them.
4. **An unknown certification may never be counted as "held"** (pair-20). The gate stays binary and
   the formula does not change (`AD-006`), but the conservative direction wins: an unverified
   certification is **not** counted as met and it is **named** as a question — the report must never
   overstate readiness about something the analysis never saw.
5. **The seniority input must not be lost** (pair-10: 61.7 → 71.7 because the scan leaves `roles`
   empty). An input the analysis does not have may not silently *raise* the score — that is the same
   false "you're ready" as pair-20.
6. **The scan → chain shape is not total** (a certification written only as its acronym is scanned
   as `name = "Certified Kubernetes Administrator (CKA)", term = "CKA"`, and the chain's
   `require_in_quote` refuses it). The re-record must decide what a **scan fixture's** contract is —
   the chain's name-in-quote rule, or the evidence span — before any fixture is recorded.

**T-069 is reissued** once the fixes land, with the amended label rule and the decision block's
shape named. The layout work (two fixture sets, the labels-did-not-move test, `golden-v2`,
`docs/EVAL.md` §2/§5) is then mechanical.

## Manager review

### 2026-11-24 · manager s-20261124-2300
- verdict: **rework** (the blocker's cause was reproduced and split into five briefs; the task is
  reissued on top of them)
- checked: the worker's own reproduction script, run unchanged in the `ai` container — the metrics
  and the nine disagreeing pairs match exactly; the fixtures' own text read for the three label
  questions (04, 15, 21) and the catalogue's alias table for the fourth
- notes: T-075 … T-079 carry the fixes; the label rule is amended (a label the document's own text
  contradicts may be corrected, named in the decision block); the two `unmapped` pairs stay
  questions; T-069 resumes when the five fixes are in

## Report

### 2026-11-25 · worker s-20261125-1400

- **changed**:
  - `apps/ai/tests/golden/golden_gate.py` — the scan fixture (`ScanFixture`, `scan_fixture`,
    `scan_payload`), the scan-contract loader (`_scan_profile` / `_scan_requirements`), `Pair` gained
    `chain_profile`, `chain_requirements`, `scan_level` and `as_recorded()`; `run_pair` passes
    `level=pair.scan_level` to `seniority_delta`; the two-run replay moved into `evaluate_pairs`;
    `label_digest` and the printed `fixtures:` line. No product code touched.
  - `apps/ai/tests/golden/dataset/*.json` (22 files) — each pair gained its `scan` block, generated
    by `scan_fixture` / `scan_payload` (never hand-written). Labels corrected in **04** (add
    `pytest`), **15** (add `time-series-forecasting`) and **21** (add `playwright`, remove the gap) —
    the manager's three rulings, each named in the decision block.
  - `apps/ai/tests/golden/baseline.json` — `golden-v2`: the scan metrics and scores, the `decision`
    block (label corrections, T-075 … T-079 with their pairs and effects, the known limits 05/22, the
    metric move and its reason, the two score moves), the recorded contract fingerprints and the v1
    label digests.
  - `apps/ai/tests/golden/test_golden_gate.py` — the two-set fixture test, the scan-freshness test,
    the recorded-contract test, the labels-did-not-move test, and `Linux Foundation` on
    `SAFE_PHRASES` (the new issuer string in pair-19's scan block).
  - `docs/EVAL.md` — §1/§2/§4/§5/§7/§9 say what the two sets are, which contract each has, how a scan
    fixture is recorded, and how the `golden-v2` decision block justifies the move.
  - `docs/tasks/README.md` — T-069's row to `[>]` / `s-20261125-1400`.

- **verified**:
  - `docker compose exec ai pytest -q tests/golden` → **`21 passed in 3.97s`**, and the terminal
    summary prints the six metrics:
    ```
    dataset: 22 pair(s), reference year 2026, baseline golden-v2
    fixtures: the deterministic scan's output (the chains' recording is the contract)
    match_recall          = 1.000  (baseline 1.000)
    match_precision       = 1.000  (baseline 1.000)
    citation_correctness  = 1.000  (baseline 1.000)
    label_agreement       = 0.909  (baseline 0.909)
    checks_agreement      = 1.000  (baseline 1.000)
    score_stability       = 1.000  (baseline 1.000)
    verdict: PASS (no metric below its baseline)
    ```
  - the two disagreeing pairs are exactly the documented limit: `05`, `22` (the scan cannot name a
    phrase outside the catalogue; the labels keep the question). `label_agreement` is 20/22 = 0.909;
    the other five metrics are 1.000.
  - full offline suite `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= ai
    pytest -q` → **`476 passed, 9 skipped in 97.75s (0:01:37)`**. The 9 skips include the six live
    provider tests (keys emptied for the offline run; with the repo `.env` they make live calls and
    hit the exhausted OpenRouter balance, already filed in `docs/BACKLOG.md`).
  - `docker compose exec ai ruff check .` → **`All checks passed!`**;
    `docker compose exec ai ruff format --check .` → **`131 files already formatted`**.
  - `python scripts/eval_runner.py --json` → the same six numbers as the gate, `"regressions": []`,
    exit **0**. The host has no Python venv (no `sqlalchemy`), so the same script was piped into the
    ai image with `--in-image`:
    ```
    Get-Content scripts\eval_runner.py -Raw | docker compose exec -T ai python - --in-image --json
    {"pairs": 22, "metrics": {... "label_agreement": 0.9090909090909091 ...}, "baseline": {...same...},
     "regressions": []}
    ```
  - **break + restore**, one at a time, each run through the mounted committed gate:
    1. *metric drops* — the `label_agreement` floor temporarily set back to golden-v1's `1.0`:
       `regressions: label_agreement 0.909 < baseline 1.000`, `1 error`, exit **1**; restored →
       `1 passed`, exit **0**.
    2. *dataset shrinks* — `dataset_pairs` temporarily `23`: `regressions: dataset has 22 pairs, the
       baseline recorded 23`, exit **1**; restored → `1 passed`, exit **0**.
    3. *extraction broken* — `nodejs` removed from pair-01's scan profile:
       `regressions: match_recall 0.983 < baseline 1.000; label_agreement 0.864 < baseline 0.909`,
       exit **1**; restored from a backup → `1 passed`, exit **0**.
  - `scripts/check-drift.ps1` → **`no drift: every service runs the repository's code.`**
  - the scan-freshness test re-runs `scan_fixture` over all 22 documents and compares the committed
    `scan` blocks byte for byte (it passes); the recorded-contract test replays the chains' recording
    twice per pair and matches all 22 committed SHA-256 fingerprints.
  - `test_the_hand_labels_did_not_move_except_where_the_decision_names_it` → the 19 unchanged pairs
    match their v1 digest; 04, 15 and 21 are the only ones that moved, and the decision names them.

- **the measured numbers, and why they moved** (also in `baseline.json` → `decision`):
  - five metrics **held at 1.000**: T-078 restored pair-01's recall, T-076 removed pair-13's phantom
    requirement (precision), T-075 made the held certificates' dates visible (checks 03/14), T-077
    made pair-20's unnameable credential fail `catalogue` instead of scoring as held, and T-079
    restored the seniority input (pair-10 is 61.7, not 71.7).
  - `label_agreement` **1.000 → 0.909**, only on **05** and **22** — the known `unmapped` limit: the
    scan cannot turn a phrase outside the catalogue into a question, and the labels were not
    weakened to hide it. That is the honest floor (20/22), not a regression to bump.
  - scores: **pair-07 30.0 → 20.0** (no role in the CV; T-079's conservative +1) and **pair-21
    85.0 → 100.0** (the CV states Playwright; the corrected label counts it). The formula, weights
    and bands are untouched (`AD-006`).
  - the recorded chain contract set scores `match_recall 0.983`, `label_agreement 0.864` under the
    corrected labels — it predates the three corrections and is pinned by fingerprint, not by labels;
    the baseline says so. It is the contract, not the measured extraction.

- **issues**: none in the task. The two known limits (05, 22) stay visible as the 0.909 floor; the
  six live provider tests are red only on the provider balance, not on this change.
- **next**: T-070 (the honest ops page and the loader) or whichever Q6 task the manager orders next.

## Manager review (the re-record)

### 2026-11-25 · manager s-20261125-1600 — verified; **accepted**

**Every Done-when box was re-run by the manager**, on the worker's image:

- [x] `docker compose exec -T ai pytest -q tests/golden` → **`21 passed in 3.80s`**, and the six
      metrics **are** in the terminal summary under plain `-q` (pytest's terminal reporter, not the
      captured stdout):
      ```
      dataset: 22 pair(s), reference year 2026, baseline golden-v2
      fixtures: the deterministic scan's output (the chains' recording is the contract)
      match_recall          = 1.000  (baseline 1.000)
      match_precision       = 1.000  (baseline 1.000)
      citation_correctness  = 1.000  (baseline 1.000)
      label_agreement       = 0.909  (baseline 0.909)
      checks_agreement      = 1.000  (baseline 1.000)
      score_stability       = 1.000  (baseline 1.000)
      verdict: PASS (no metric below its baseline)
      ```
- [x] **two fixture sets per pair** ✓ — the recorded chain output (kept) and the scan block (new);
      the metrics are measured over the **scan** ✓ and the terminal says so ✓.
- [x] **the labels moved only where the decision names it** ✓ — the manager's own check (a `git
      diff` of the `labels` block of all 22 pairs against the previous commit): **exactly three
      pairs** moved, and they are exactly the three the decision block names — **04** (`pytest`
      added), **15** (`time-series-forecasting` added), **21** (`playwright` added, the gap removed)
      — and **nothing else** moved: not a document, not a profile, not a requirements set ✓. The
      three corrections are the manager's own rulings of 2026-11-24 ✓.
- [x] **every fixture resolves** ✓ — the chain set keeps `resolve_evidence` + `require_in_quote` +
      `require_number`; the scan set is validated by **the scan's contract** (T-078's, which the
      manager accepted): a skill's name must be a catalogue **canonical**, a certification a
      catalogue **label** or the JD's own wording **in its quote** (T-077), the years number in its
      quote, a scan profile states **no role** (T-064), and every span resolves ✓.
- [x] **the decision block** names the five fixed defects with their pairs and their effects, the
      two known limits (05, 22) with the reason, and the three label corrections with before/after
      and why ✓.
- [x] the baseline records the new numbers **and** the reason; `docs/EVAL.md` §2/§4/§5/§7/§9 say it
      in prose ✓.
- [x] **the three breaks all bite — the manager ran all three**, inside the container, on a
      **different pair** than the worker used:
      1. *the extraction broken* (a skill removed from **pair-08**'s scan profile):
         `regressions: match_recall 0.983 < baseline 1.000; label_agreement 0.864 < baseline 0.909`
         → **exit 1**; restored → **21 passed, exit 0** ✓
      2. *the metric floor* moved back to golden-v1's `1.0`:
         `regressions: label_agreement 0.909 < baseline 1.000` → **exit 1**; restored → exit 0 ✓
      3. *the dataset shrinks*: `regressions: dataset has 22 pairs, the baseline recorded 23` →
         **exit 1**; restored → exit 0 ✓
- [x] `python scripts/eval_runner.py --json` → the same six numbers, `"regressions": []`, exit 0 ✓
- [x] `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
      `131 files already formatted` ✓
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`476 passed, 9 skipped in 82.29s`** ✓
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓

**The remaining disagreement is the known limit, and the labels were not weakened to hide it** ✓ —
`label_agreement` **0.909** (20/22) on **05** and **22**: the scan cannot see a phrase outside the
catalogue, the labels keep the question, and the decision block says so. That is the honest floor.

**One number the baseline records that is worth reading** ✓ — the **recorded contract set** (the
chains' old recording) scores `match_recall 0.983` / `label_agreement 0.864` under the corrected
labels, because that recording **missed** the three skills the labels now carry (`pytest`,
`time-series-forecasting`, `playwright`). That is the old extraction's real score against the truth
— the very defect this quest removes — and it is pinned by **fingerprint**, not by labels ✓.

**Accepted.** The gate now measures what the quest changed (the scan), the old fixtures remain the
contract for the deterministic surface, the three label corrections are named and proven to be the
only ones, and the baseline move is a documented decision rather than a number to bump.

