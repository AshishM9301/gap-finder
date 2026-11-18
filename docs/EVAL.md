# The golden gate

A change to a prompt, a model slug or the matcher must **not** make the product worse — and the
build has to say so. This document describes the measurement that does: a hand-labelled dataset, a
pytest gate over the deterministic surface, a committed baseline, and the CI job that fails when a
number drops.

Everything here is **free and offline**. The gate reads committed fixtures and the committed
catalogue; it opens no socket, calls no model and needs no API key. A check that needs a provider
is a nightly job, not a build gate.

---

## 1. What the gate measures, and what it replays

The product has two halves:

| Half | Deterministic? | In the gate? |
|---|---|---|
| The chains (profile + requirements extraction) | **no** — a model turn varies | replayed as **fixtures** |
| Canonicaliser, matcher, scorer, certification report, learning plan, report builder, the six checks | **yes** — pure code | **measured** |

The chains are therefore not called. Each pair stores the chains' **recorded output** — a candidate
profile and a requirements set in the chains' own shape — and the gate replays it. The fixtures were
written by hand to the chain contract, and the chains' own resolver validates them on load:
`resolve_evidence` must find every quote in its document, `require_in_quote` must find the claim in
the quote, and `require_number` must find a numeric claim's number. A fixture that could not have
come out of the chain is therefore refused before it is measured.

The four bucket invariants the matcher guarantees are the labels' vocabulary: `matched`, `missing`,
`unmapped` (a question, not a gap) and `excess`.

---

## 2. The dataset

`apps/ai/tests/golden/dataset/*.json` — one file per pair, sorted by id. **22 pairs** today.

```json
{
  "id": "pair-08-alias-only",
  "edge": "why this pair exists — the edge it covers",
  "cv": { "artifact": "cv.txt", "text": "..." },
  "jd": { "artifact": "jd.txt", "text": "..." },
  "profile": {
    "skills": [ { "name": "node", "quote": "node" } ],
    "roles":  [ { "title": "Full stack developer", "quote": "..." } ],
    "years":  { "value": 3, "quote": "three years" },
    "education": [],
    "certifications": [ { "name": "...", "quote": "..." } ]
  },
  "requirements": {
    "skills": [ { "name": "Node.js", "required": true, "min_years": null, "quote": "Node.js" } ],
    "min_years": null,
    "certifications": [ { "name": "...", "required": true, "quote": "..." } ]
  },
  "labels": {
    "skills_held": ["nodejs", "postgresql", "react", "javascript"],
    "requirements": ["nodejs", "postgresql", "react", "javascript", "typescript"],
    "gaps": ["typescript"],
    "requirement_unmapped": [],
    "profile_unmapped": [],
    "certs_named": [],
    "certs_held": [],
    "expected_failed_checks": []
  }
}
```

**The labels are the truth; the fixtures are the extraction.** The labels are written by hand from
the two documents, independently of what the fixture contains:

- `skills_held` — the **canonical** skills the CV really evidences;
- `requirements` — the canonical skills the JD really names (resolvable ones only);
- `gaps` — `requirements - skills_held`, written out and asserted consistent on load;
- `requirement_unmapped` / `profile_unmapped` — the exact free text the catalogue cannot resolve;
- `certs_named` / `certs_held` — the certifications the JD names and the CV holds;
- `expected_failed_checks` — the six checks' verdict for this pair (see §6).

A fixture that misses a skill the labels say the CV has costs **recall**. A fixture that invents one
costs **precision**. A JD quote that does not contain its requirement costs **citation correctness**.
That is the whole design: the fixture can be wrong, and the gate finds it.

**No real personal data.** The CVs are fictional, carry no names, e-mail addresses or phone numbers,
and every capitalised two-word phrase in the dataset is on an allow-list in the test (a new one must
be checked by a human). A test scans every file for an address, a phone-like digit run and any
unlisted name-like phrase.

**The edges are the point.** The dataset covers a Node backend happy path, a data-engineering
half-match, a held and a stale certification, a duplicate requirement, a requirement the catalogue
does not know, a JD with no requirements, a CV with no extractable skill, alias-only and
version-normalised matches, junior-against-senior and over-qualified, a missing required cert, a
preferred cert, a weak ML fit, a frontend CV against a full-stack JD, soft-skill excess, punctuation
and case, a cert the catalogue does not carry, a QA profile, and a profile skill the catalogue cannot
resolve.

**The reference year** is fixed in the baseline (`reference_year: 2026`). The freshness check reads
a year, so pinning it keeps the gate deterministic across calendar years. Moving it forward is a
deliberate baseline decision (§5).

---

## 3. The metrics

One line per metric, printed by `pytest -q tests/golden` in the terminal summary (so `-q` cannot
swallow it). Micro-averaged over the pairs.

| Metric | Definition |
|---|---|
| `match_recall` | of the matches the labels expect (`skills_held ∩ requirements`), how many the matcher found |
| `match_precision` | of the matches the matcher reported, how many the labels expect |
| `citation_correctness` | of the gaps the report shows, how many carry a JD span that contains the requirement **and** comes from the JD text — the `evidence` check's rule, applied to the labels |
| `label_agreement` | pairs whose four buckets **and** certification labels match the run exactly |
| `checks_agreement` | pairs whose six-check verdict equals `expected_failed_checks` |
| `score_stability` | pairs whose second run is identical to the first (score, band, factors, buckets, certs, plan, checks) |

`label_agreement` and `match_*` are not redundant: recall/precision are aggregate counts over
matches, while `label_agreement` is an all-or-nothing per-pair comparison of every bucket — it
catches a wrong `excess`, a smuggled `unmapped`, or a certification flag that flipped.

`score_stability` is 1.0 by construction if the code is deterministic. It is measured anyway: a
"deterministic" score that changes between two runs is the bug this line exists to catch.

---

## 4. Running it

```bash
# the whole gate, in the ai container (the canonical place)
docker compose exec ai pytest -q tests/golden

# without pytest, from the repo root, with the project's virtualenv
python scripts/eval_runner.py            # human report, exit 1 on a regression
python scripts/eval_runner.py --json     # the same numbers for a script
```

The gate also runs as part of `docker compose exec ai pytest -q` — it is a normal test module in
`apps/ai/tests/golden/`.

Tests in `test_golden_gate.py` prove, independently of the numbers:

- the dataset has at least 20 labelled pairs, every label a real catalogue skill, every pair
  consistent;
- every fixture quote resolves to a real span of its own document;
- the dataset holds no personal data;
- the gate is deterministic (two runs, identical metrics and fingerprints);
- the gate opens **no socket** and calls **no model** (both are patched to raise during the run);
- the gate covers the deterministic surface — matcher (alias, normalised, unmapped, no
  requirements), scorer (including the certificate gate), planner, report builder and all six checks;
- a deliberately broken extraction and a deliberately broken canonicaliser both fail the gate;
- a stricter baseline and a shrunken dataset both fail it.

---

## 5. The baseline — a decision, not a number to bump

`apps/ai/tests/golden/baseline.json` records the metrics the committed dataset achieved, the per-pair
scores (informational: the gate compares metrics, the scores are there to make a diff readable), the
pair count and the reference year.

The gate fails when **any** metric is below its recorded value, or when the dataset has fewer pairs
than the baseline recorded. Both are deliberate: a deleted pair is a silently weakened suite.

### When the gate goes red

1. **Find out what changed.** A matcher, scorer or catalogue change that costs a match is a product
   regression — fix the product (in its own task), not the baseline.
2. **If the change is intended** (a rule genuinely changed and the old number is no longer the
   truth), update the baseline in the **same pull request** and say why in the PR: which metric
   moved, by how much, which pairs, and why the new behaviour is correct. Then re-take the numbers
   with `python scripts/eval_runner.py --json`.
3. **Never lower a baseline to make a build green.** That is the failure mode this whole document
   exists to prevent. A lower number is a claim about the product; make it a written one.

If a label's `expected_failed_checks` describes a known defect and the defect is fixed, update that
label in the same PR. `checks_agreement` will fail until you do — deliberately, because the product
changed.

---

## 6. Defects the dataset found (fixed in T-043b)

The gate measures the product; it does not fix it. On the day it landed it found two real defects
in the deterministic surface — and both are now fixed. The record is kept because it is the best
argument for the gate: neither defect was reachable from the unit tests that already existed.

1. **`coverage` failed on a repeated requirement.** The scorer counts a requirement the JD repeats
   twice, on purpose (`docs/PLAN.md` §5's denominator is the JD's own requirements, and a JD that
   says "Python" twice asked twice). The check compared **de-duplicated set sizes** against the row
   count `requirement_count`, so a correct report for such a JD failed `coverage` and carried a
   false `low_confidence` badge. Fixed in `app/evaluation/checks.py`: the check compares **rows** —
   bucket sets *and* per-bucket row counts — against the table. `pair-04-duplicate-requirement` was
   labelled `expected_failed_checks: ["coverage"]`; that label is now `[]`, in the same change, as
   the dataset is the record.
2. **`OWASP Top 10` did not resolve.** The catalogue's canonical is `owasp-top-10`, and people
   write it with spaces. The version fold ran on the raw text and accepted only a **space** before
   the number, so the hyphenated canonical keyed as `owasp top 10` while its spaced spelling keyed
   as `owasp top` — the same skill, two keys, one of them unreachable. Fixed in
   `app/matching/canonicalise.py`: a hyphen before the trailing number is a separator too, so a
   canonical name and its spaced spelling fold to one key. The narrow promises are untouched
   (`c++`, `s3`, `ec2`, `k8s`, `oauth2` do not fold; `python 3.11` → `python`;
   `postgresql 16` → `postgresql`).

What that fix costs, said plainly: a canonical whose real final token is a number (`route-53`) also
loses it in its key. It still resolves (its key and its aliases meet), and a catalogue that ever gave
two skills the same folded key is refused with `CatalogueError` at build time — a loud failure rather
than a silent wrong match.

Neither fix moved the **baseline**. The six metrics stayed at `1.000`; the labels moved, not the
numbers.

---

## 7. Adding a pair

1. Copy an existing file in `apps/ai/tests/golden/dataset/` and rename it `pair-NN-<slug>.json`
   (`NN` = the next number, `slug` = the edge).
2. Write **fictional** CV and JD texts. No name, no e-mail address, no phone number. Keep the quotes
   in the fixture verbatim substrings of the text — the loader refuses a quote that is not in its
   document.
3. Write the profile and requirements **as the chain would**: the document's own words in `name`,
   a real quote in `quote`, a number that the quote actually states for `years` / `min_years`.
4. Label by hand, from the documents: canonical skills held, canonical requirements, the gaps, the
   unmapped free text, the certifications. Use the catalogue's canonical names
   (`python`, `postgresql`, `amazon-web-services`, `owasp-top-10`, …).
5. Run `docker compose exec ai pytest -q tests/golden`. If a metric drops, the new pair found a
   disagreement — decide which side is wrong. Do **not** adjust the baseline to fit it.
6. If the pair adds a new capitalised two-word phrase to the texts, add it to `SAFE_PHRASES` in
   `test_golden_gate.py` after checking it is not a person's name.
7. If the pair count changed, update `dataset_pairs` in `baseline.json` (and re-take the metrics if
   the dimensions changed).

---

## 8. The CI job

`.github/workflows/ci.yml` runs, on every push and pull request:

- **`python`** — builds the api and ai images, brings up postgres, redis, api and ai on the same
  compose stack a developer uses, applies both Alembic trees, then runs `ruff check`,
  `ruff format --check` and `pytest -q` for the api and the ai service, and `pytest -q tests/golden`
  as its own named step. It tears the stack down afterwards.
- **`web`** — `pnpm install --frozen-lockfile`, then `pnpm lint`, `pnpm typecheck`, `pnpm test`,
  `pnpm build` in `apps/web`.

It needs **no secret**: `.env` is copied from `.env.example`, whose provider keys are empty, and one
step fails the build if a `secrets.` reference ever appears in the workflow. A second step asserts
the ai container really has no provider key in its environment.

---

## 9. Limits, stated plainly

- **Extraction quality is not measured live.** The gate replays recordings. Measuring the chains
  themselves needs a key and belongs to a nightly job; a bad prompt shows up here only when its bad
  output is turned into a fixture.
- **The narrative is not measured.** `fit_summary` and `tips` are model-written; the gate hands the
  report a fixed sentence so the payload stays schema-valid.
- **The catalogue is the committed one.** A seed that drifts from `app/catalog/data.py` is not this
  gate's subject (the catalogue's own tests cover it).

---

## 10. The latency baseline and the coverage gate (T-060)

Q6 asks two questions the golden gate cannot answer: they depend on the live product and on the
catalogue's **data**, not on the deterministic surface. Two small measurements answer them — one
taken by hand and recorded here, one enforced in CI.

### 10.1 The latency baseline

`scripts/measure_extraction.py` reads the `llm_calls` ledger (one row per provider call, written by
`app/observability/usage.py`) through the same aggregate the ops page uses — `avg(latency_ms)` and
`percentile_cont(0.95)` per `step`, `apps/ai/app/api/v1/admin.py::usage` — and prints:

- the wall clock of the last N analysed jobs (`jobs.finished_at - jobs.created_at`, queue wait
  included);
- per `step`: calls, mean and p95 `latency_ms`, and the step's share of the average job;
- the model time per job, and what share of the wall clock it explains.

It prints **counts and timings only** — never document text, JD text, a filename or a job id. Rows
under `MIN_PROVIDER_LATENCY_MS` (100 ms) are excluded: a call that returns that fast decoded nothing,
and the test doubles in the dev database would otherwise pull every mean toward zero (the skipped
count is printed instead). The engine is created and disposed inside the run.

**The measurement is a snapshot, not a fixture.** `llm_calls` rows are deleted with their session
(the privacy promise), so the ledger empties itself: re-taking the number needs a fresh analysis.
Record the output where it belongs - here, and in the quest's Notes - in the same change.

**The latency number is high-variance — treat it as a band, not a constant.** The recorded baseline
is `4m 32s` mean / `4m 53s` p95 over two ~2300-character analyses. A later re-measure of a
1062-character CV (the manager's own run, 2026-11-18, same model and effort) gave `1m 26s` with the
**same shape** (model time 97 % of the clock; extract_profile the biggest step). The reasoning model
(`deepseek-v4-pro`, `reasoning_effort=high`) thinks for a variable amount run to run, so the same
three calls spread over roughly 1½-5 minutes. The *direction* of Q6 is unaffected (the clock is
decode; the lever is the number of reasoning calls) — but the go/no-go target is a band, and a
single number should not be read as a constant.

```bash
# from the repo root, with the project's virtualenv (reads DATABASE_URL from the repo .env and
# rewrites the compose host `postgres` to 127.0.0.1)
python scripts/measure_extraction.py --jobs 20
python scripts/measure_extraction.py --json

# or inside the image
docker compose exec -T ai python - < scripts/measure_extraction.py
```

A ledger with no analysed jobs is a **valid state**: the script prints *"no analysed job in the
ledger yet — nothing to measure"* and exits 0, never an empty table that looks like a failure.

**The first measurement (2026-11-18 — two real analyses of a ~2 300-character synthetic CV):**

| | |
|---|---|
| wall clock per job | mean **4m 32s**, p95 **4m 53s** (min 4m 08s, max 4m 56s) |
| `extract_profile` | 163 s mean, 180 s p95 — **60.0 %** of the wall clock |
| `extract_requirements` | 103 s mean, 108 s p95 — **37.9 %** |
| `narrative` | 3.4 s mean, 4.1 s p95 — **1.2 %** |
| model time per job | **4m 30s = 99.1 %** of the wall clock |

That is Q6's premise, measured: **the clock is decode**. Two extraction calls account for 98 % of
the run, so chunking, embedding or reading the document differently cannot move it — the number of
reasoning calls is the lever. Three calls, not four: the critic runs only when a judge model is
configured (`AI_JUDGE_*` is empty in this deployment).

The target Q6 has to beat is therefore the same script's number: **one analysis in under 60 s**
(measured the same way), against a baseline p95 of **4m 53s**.

### 10.2 The catalogue coverage gate

`apps/ai/tests/catalog/test_coverage.py` resolves a corpus of the terms a CV/JD actually writes
against the committed catalogue. The corpus is **the words people write**, never the catalogue's
canonical names — a corpus built from the catalogue would resolve by construction and measure
nothing. T-060 extended it to **381 terms**: the manager's 2026-11-13 sweep (the terms that had not
resolved), the common stack, then the short forms, managed cloud services, observability products,
test runners and release/operations vocabulary.

The gate is a conjunction, and each part has a job:

1. **The raw share stays at or above 90 %** — the deliberate-miss list cannot be used to hide a
   coverage loss.
2. **Every unresolved term is pinned in `DELIBERATE_MISSES` with a reason**, and every pin still
   misses. This is the part that bites: removing one alias from `data.py` makes its term an
   undocumented miss and the test fails (verified by removing `openshift` and restoring it).
3. **Skill-term coverage is at or above 97 %** (`COVERAGE_FLOOR`) — the Q6 go/no-go. Pinned misses
   count out; they are decisions, not coverage.

**The first measurement (2026-11-18):** 350/381 terms resolve (**91.9 %** raw); 31 deliberate misses,
all documented; **350/350 skill terms resolve = 100.0 %** against a 97 % floor. **Go.**

Why the gate exists at all: with embeddings off (`AD-007b`) the alias table is the whole fuzzy signal,
and today the model's understanding absorbs the ~10 % the table misses. Q6's deterministic scan
removes that absorber. A term the catalogue cannot name becomes a **false gap** — the worst failure
class in this product — so a coverage regression must fail the build *before* the scan lands, not
after.

Re-record the number in this table and in `docs/quests/Q6-exact-and-fast.md` whenever the corpus or
the catalogue moves materially.

