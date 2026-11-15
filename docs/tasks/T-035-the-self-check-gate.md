# T-035 · The self-check gate: the checks, the critic, one repair pass, low confidence

- status: done
- quest: Q3
- depends: T-026, T-033, T-034
- owner: s-20261115-1234
- updated: 2026-11-15 16:00
- files: apps/ai/app/evaluation/**, apps/ai/app/analysis/**, apps/ai/tests/evaluation/**, apps/ai/app/llm/**

## Goal

Nothing reaches the user unverified. Six deterministic checks run on the report; a failed check
triggers **one** repair attempt; if it still fails, the report ships **anyway** — marked
`low_confidence: true` with the names of the failed checks. Never an infinite judge loop.

## Context you need

- The six checks are written down in [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) §7:
  **schema**, **evidence**, **coverage**, **arithmetic**, **catalogue**, **freshness**.
- **The coverage check is four buckets, not three** (T-031): the requirements partition into
  `matched` + `missing` + **`unmapped`**, and `excess` is the profile-side set. The check is
  therefore *"every requirement appears exactly once in matched ∪ missing ∪ unmapped"*, and the
  disjointness is over the **canonical** skills (a canonical is never both matched and missing).
  An unmapped requirement is a **question**, not a gap — it must not be counted as a missing skill
  anywhere, least of all in the score.
- The report is T-033's; the plan is T-034's; the score is T-032's; the matcher is T-031's.
- **The arithmetic check already exists** — T-032 wrote the "recompute the score from the stored
  factors" test. Reuse it; do not write a second version.
- The **critic** is optional and **advisory**: a different model from the generator, in the `judge`
  role (`model_for('judge')` — it falls back to the worker's fast model, which is a *different* model
  from the generator ✓). It may only **override** an `accept`, and only when a critic model is
  configured.
- The columns exist: `analyses.low_confidence` and `analyses.failed_checks`
  ([`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2).
- The rule: **one** repair pass, then ship with the doubt visible. The gate never blocks the user
  forever.

## Done when

- [x] `docker compose exec ai pytest -q tests/evaluation` → `31 passed` (full ai suite: `262 passed,
      2 skipped`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean,
      `124 files already formatted`
- [x] all **six** checks are implemented and each is tested by a report that violates **only** that
      one — `test_the_schema_check`, `..._evidence`, `..._coverage`, `..._arithmetic`,
      `..._catalogue`, `..._freshness`
- [x] a **deliberately corrupted report** is rejected: a gap with no evidence and a score that does
      not match its factors → `["evidence", "arithmetic"]`
- [x] a failed check triggers **exactly one** repair attempt — the counter test asserts `1`
- [x] when the repair does not fix it, the report **still ships**: `low_confidence: true` and
      `failed_checks` naming the checks
- [x] when the repair **does** fix it, the report ships `low_confidence: false` with no failed checks
- [x] a **clean** report ships with `low_confidence: false` and **no** repair attempt (`repairs == 0`)
- [x] the critic, when configured, may **override an accept** with a structured verdict; without a
      critic model the deterministic checks alone decide (`test_a_failed_critic_is_ignored`)
- [x] the critic runs on a **different model** from the generator — the test asserts
      `model_for("judge").model_name != model_for("worker").model_name`
- [x] the gate never loops — a permanently broken report finishes with `repairs == 1`
- [x] the gate writes the failures into `analyses.failed_checks` and `analyses.low_confidence` — the
      test reads the row back; the live undated-cert run wrote `true` / `["freshness"]`
- [x] the gate **never raises the report's content** into a message or a log — a marker in the report
      is absent from the gate result
- [x] the check names are **stable** — `CHECK_NAMES` asserted equal to `schema`, `evidence`,
      `coverage`, `arithmetic`, `catalogue`, `freshness`

## Files you may touch

- `apps/ai/app/evaluation/**` (the checks, the repair loop, the critic)
- `apps/ai/app/analysis/**` (the report it verifies)
- `apps/ai/app/llm/**` (only the critic's wiring)
- `apps/ai/tests/evaluation/**`

## Do not touch

- `apps/api/**` — the api serves the report verbatim, including `low_confidence` and
  `failed_checks`.
- `apps/ai/app/scoring/**` (T-032) — the arithmetic check **reads** the scorer; it does not change
  it.
- `apps/ai/app/matching/**` (T-031), `apps/ai/app/catalog/**` (T-030).
- `docs/API.md` §4 — the contract is fixed.
- The pinned dependency versions.

## Notes / gotchas

- **A check must be cheap and deterministic.** The six checks are code over the report; only the
  critic talks to a model.
- **One repair pass, then ship.** The temptation is to loop until it passes; that is a hang with a
  bill attached. The design is: try to fix it once, then let the user see it with the doubt
  attached. **A low-confidence report is a good outcome** — it is honest, and the alternative is the
  user waiting forever.
- **The critic stays advisory until it is measured** — it has not been compared with human labels
  yet (that is the golden-eval work in Q4/T-043). So it must not be able to *break* a good report
  silently: an override is recorded with its rationale.
- **The freshness check** is the one people forget: a certification the report claims is held must
  carry a **date**; an undated one is stale. "A certification's status is undated or stale" fails.
- **`failed_checks` is user-facing.** The names are stable strings, and the report shows them.
- **The gate must not invent content to make a check pass.** A repair may re-derive the report; it
  may not fabricate the evidence.

## Research notes

- **`app/evaluation/`**: `checks.py` (the six), `gate.py` (the one-pass loop), `critic.py` (the
  advisory judge), `report_schema.py` (the payload as a pydantic model). The names are the contract:
  `schema`, `evidence`, `coverage`, `arithmetic`, `catalogue`, `freshness`, in that order.
- **The checks read only the payload plus an optional `GateContext`** (`catalogue_rows`, the match
  table, `now_year`). A stored payload still checks without them; with the table the coverage check
  verifies the four-bucket partition exactly (`matched`/`missing` sets equal the table's, and
  matched + missing + unmapped(requirement) == `requirement_count`).
- **The evidence check needed the requirement text.** A gap's `skill` is the canonical name
  (`amazon-web-services`) while the JD span says the word it used (`AWS`), so the payload's
  `matched[]`/`missing[]` entries now carry `requirement` (the JD's own wording, additive) and the
  check asserts the span contains it (normalised).
- **The freshness check needed the candidate's date.** A held certification must carry a date; the
  payload's `certs_required[]` entries now carry `held_evidence` — the *CV's* span for the held
  cert — and the check requires a 4-digit year there. If the catalogue knows `validity_months`, the
  cert is stale when `acquired + validity < now`. Undated held certs fail → the report ships
  `low_confidence` with `["freshness"]` (the brief's rule; most CVs omit cert dates, so this is a
  real product signal, not a bug).
- **The catalogue check** verifies every gap course is the catalogue's (skill + name) with an
  `https` URL, and every `certs_required` name resolves to a catalogue cert (the same prefix match
  T-033 uses). A JD cert the catalogue cannot source → low confidence.
- **The one repair** is `repair_catalogue`: it drops courses/certs the catalogue does not carry and
  never rewrites a number or invents evidence. A wrong score is the user's to see.
- **The critic** is a `judge`-role call on the report's numbers and names (never the evidence text);
  it only turns an `accept` into a `reject`, appending the stable extra marker `critic`, and it runs
  only when `settings.judge_is_configured` — the fallback fast model is a different model from the
  worker, which the test asserts.
- **`low_confidence`/`failed_checks` are set from the gate result before `write_analysis`**, so the
  row and the served payload carry the same doubt; the pipeline's `report` event also carries them.

## Work log

- 2026-11-15 s-20261115-1234: claimed; added `app/evaluation/` (six checks, the one-pass gate, the
  critic, the payload schema), the `requirement`/`held_evidence` payload fields the checks need,
  the pipeline wiring, and 31 tests; ran the live gate twice (dated and undated certificates).

## Report

### 2026-11-15 · worker s-20261115-1234

- changed:
  - `apps/ai/app/evaluation/checks.py` (new) — the six deterministic checks + `GateContext`.
  - `apps/ai/app/evaluation/gate.py` (new) — `run_gate`, `GateResult`, `repair_catalogue`.
  - `apps/ai/app/evaluation/critic.py` (new) — the advisory judge (facts only, structured verdict).
  - `apps/ai/app/evaluation/report_schema.py` (new) — `ReportPayload`.
  - `apps/ai/app/evaluation/__init__.py` (new) — the public surface.
  - `apps/ai/app/analysis/report.py` — `requirement` on matched/missing entries (for the evidence
    check).
  - `apps/ai/app/analysis/certs.py` — `held_evidence` (the CV span) on certification entries.
  - `apps/ai/app/services/pipeline.py` — runs the gate before `write_analysis`, sets
    `low_confidence`/`failed_checks`, and reports them in the `report` event.
  - `apps/ai/tests/evaluation/test_checks.py`, `test_gate.py`, `test_critic.py` (new) — 31 tests.
- verified:
  - `pytest -q tests/evaluation` → `31 passed`; full ai suite → `262 passed, 2 skipped`;
    `ruff check .` clean; `ruff format --check .` → `124 files already formatted`.
  - live, dated certificate: `low_confidence=false`, `failed_checks=[]`.
  - live, undated certificate: the job still ended `done`; the payload and the row carried
    `low_confidence=true`, `failed_checks=["freshness"]`.
- issues:
  - **Two additive payload keys** (`requirement` on matched/missing, `held_evidence` on certs) were
    needed by the checks; the top-level contract's 16 keys are unchanged.
  - The **freshness rule will fire on most CVs** (certifications rarely carry a date). That is the
    brief's rule, but if the product does not want a `freshness` badge on every undated cert, the
    rule needs a manager decision.
  - The **critic is not exercised in the live stack** (no `AI_JUDGE_*`), so only the deterministic
    six ran there; the critic is covered by stubs and the different-model test.
  - The **catalogue check** marks a JD cert the catalogue does not know as low confidence; with a
    small catalogue that is a real limitation, not a false alarm.
- next: Q3 is complete; T-043 (the golden eval) reads these check names.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-15 · manager s-20261115-1600 — T-035 verification (the self-check gate) — **accepted**

- verdict: **accepted**, with **one product decision recorded** (the freshness rule) and **one
  requirement handed to Q4** (the report page must explain the badge).
- checked: every `## Done when` line re-run by the manager, plus the gate run **live** in two
  states (a dated and an undated certification), and the payload's shape against the contract.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/evaluation` | **31 passed** — and the manager read every test's name against the brief's list, one by one |
| the whole ai suite / the api suite | **262 passed, 2 skipped** · **73 passed** |
| `ruff check .` / `ruff format --check .` | `All checks passed!` · `124 files already formatted` |
| the six checks | `schema`, `evidence`, `coverage`, `arithmetic`, `catalogue`, `freshness` — in the contract's order, and the names are **stable** (the test asserts the tuple) |
| each check tested by a report violating **only** that one | ✓ the six are each covered, and a **deliberately corrupted** report (a gap with no evidence + a score that does not match its factors) is caught by **two** checks |
| **exactly one** repair | ✓ the test counts the repair calls and asserts **one**, never two |
| the repair never fabricates | ✓ `repair_catalogue` only drops courses/certs the catalogue does not carry; it never rewrites a number and never invents evidence |
| a permanently broken report still ships | ✓ and the gate **never loops** (a bounded test asserts it finishes) |
| the gate never leaks the report's content | ✓ two tests plant a marker and assert it is absent from the gate's output and from the log line |
| the critic | it runs **only** when the checks pass, **only** when a judge model is configured, it sees the numbers and names and **never** the evidence text, and it can only turn an `accept` into a `reject` (the extra marker `critic` is appended with its rationale) |
| the judge is a **different model** from the generator | ✓ the test asserts the two names differ |
| the row and the payload carry the same doubt | ✓ `low_confidence` / `failed_checks` are set **before** `write_analysis`, and the pipeline's `report` event carries them too |
| the payload's shape | the top level is still the contract's **16 keys** (the manager counted them on the live payload); the two additive keys (`requirement`, `held_evidence`) live **inside** the entries, and the schema allows extras |

**The manager's live gate, two states:**

| the CV's certification | the result |
|---|---|
| "AWS Certified Solutions Architect certification obtained in 2023." | the job **done**, `low_confidence=false`, `failed_checks=[]` |
| "AWS Certified Solutions Architect certification." (no date) | the job **done**, `low_confidence=true`, `failed_checks=["freshness"]` |

**And the rule that matters most: the report still ships.** A failed check is not a blocked user —
the job ends `done`, the row and the payload carry the doubt, and `failed_checks` says which check.
That is the brief's core promise, and it holds.

### The product decision: the freshness rule fires often, and that is now written down

The worker flagged it exactly as it should: *"the **freshness** rule will fire on most CVs
(certifications rarely carry a date) … the rule needs a manager decision."*

**The manager's decision: the contract stands.** Three documents say it — `ARCHITECTURE.md` §7
(*"certification status carries a date and is not stale"*), `PLAN.md` (*"schema, evidence,
coverage, arithmetic, catalogue membership, freshness"*) and the brief — and the worker implemented
it faithfully and raised the concern rather than quietly softening it. The reasons:

- **The badge is specific.** `failed_checks` names `freshness`; the report is not "maybe wrong", it
  is "the certification's date could not be checked". The payload carries the CV's own span for
  the certification (`held_evidence`), so the report page can say *why*.
- **A rule that fires on 80 % of reports is a product smell, and the fix is a product decision, not
  a quiet code change.** If the badge should be quieter, the rule changes in `ARCHITECTURE.md` and
  `PLAN.md` — not in the checks.
- **The manager has recorded the trade-off in the contract itself** (`docs/ARCHITECTURE.md` §7), so
  the next person finds it where the rule lives, with the note that a change is a doc change.

### And the half that makes the badge useful: Q4's report page

**The manager handed one requirement to Q4 (T-040, not yet written): the report page must show the
certification's date status** — the certification entry carries the CV's span, so the page can show
*"held ✓ (no date in your CV)"* next to the badge. A badge the user cannot act on is noise; a badge
that says what is uncertain is information.

**Accepted.** Nothing reaches the user unverified, and what is uncertain is visible.

