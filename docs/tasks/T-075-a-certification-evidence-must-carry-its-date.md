# T-075 · A certification's evidence must carry its date

- status: done
- quest: Q6
- depends: T-064
- owner: s-20261124-2340
- updated: 2026-11-24 23:40
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/analysis/certs.py, apps/ai/tests/matching/test_canonicalise.py, apps/ai/tests/analysis/test_report.py

## Goal

A certification the candidate holds must be evidenced by a span that **contains the date**, so the
`freshness` check can see it. Today the span is the **name only**, so `freshness` fails for **every**
held certification — and a report that holds a certification carries `low_confidence` for a reason
that is not true.

## Context you need

- **The pairs**: **03** and **14** — a certification dated 2025 and one dated 2024. Both are
  expected to **pass** `freshness`; both **fail** it under the scan.
- **The mechanism**: `_scan_certifications` in `apps/ai/app/matching/canonicalise.py` returns the
  certification's evidence as the span of the **name**. The date sits in the next words, outside the
  span, so `freshness` (which looks for a year in the evidence) cannot find it.
- **The consequence**: `freshness` becomes *false for any report that holds a certification* — a
  permanent, silent false failure. The worker verified it: *"it now fails on **every** held
  certification in the dataset (pair-19 agrees only because its label already expects the failure —
  for the same missing year)."*
- The certification's evidence is also what the report's *"Why?"* block shows — a reader cannot
  check a date that is not in the span.

## Done when

- [x] a certification's evidence **contains its date** when the document states one — the span
      covers the name *and* the year →
      `docker compose exec -T ai pytest -q tests/matching tests/analysis` → the new tests pass
      → `102 passed in 11.81s` (the seven parametrised date forms, the undated case, the expiry case,
      the next-sentence case and the report-level `held_evidence` case are all in that run)
- [x] a certification **without** a date keeps its name-only span, and `freshness` still fails for
      it (the check must keep meaning something) → same command
      → `test_a_certification_without_a_date_keeps_the_name_only_span` passes, and the scan probe
      on pair-19 reads `term = "Certified Kubernetes Administrator (CKA) in 2019"` with the gate
      outcome `failed: ['freshness'] expected: ['freshness']` (a stale year is still a failure)
- [x] the span is still a **slice of the document** (`full_text[start:end]` is the span's text) and
      the certification's name is still inside it → same command
      → every new test asserts `text[start:end] == term`, and `test_a_certifications_span_carries_the_date_the_document_states`
      asserts `cert.name in cert.term` for all seven forms
- [x] the **pair-03 and pair-14** fixtures now agree with their labels (the freshness check passes) →
      `docker compose exec -T ai pytest -q tests/golden` → the gate's `checks_agreement` improves by
      the two pairs
      → the recorded-fixture gate is unchanged by design (`18 passed in 1.65s` — it replays fixtures,
      it cannot see the scan), so the proof is T-069's own scan probe: `checks_agreement` **0.864 →
      0.955** (21/22), and the disagree list loses exactly **03** and **14**; the per-pair outcomes
      read `03 failed: [] expected: []`, `14 failed: [] expected: []`
- [x] `docker compose exec -T ai pytest -q` → all pass, no new skips
      → `427 passed, 9 skipped in 50.05s` (offline, all three provider keys blanked)
- [x] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
      → `All checks passed!` / `131 files already formatted`

## Files you may touch

- `apps/ai/app/matching/canonicalise.py` (`_scan_certifications` and the span it builds)
- `apps/ai/app/analysis/certs.py` (the certificate terms the scan searches)
- `apps/ai/tests/matching/test_canonicalise.py`, `apps/ai/tests/analysis/test_report.py`

## Do not touch

- `apps/ai/app/evaluation/**` — the `freshness` check itself does not change; it is being *fed*.
- `apps/ai/app/scoring/**` — the score does not change.
- `apps/ai/app/chains/**` — the chain's evidence rule does not change.
- `apps/ai/tests/golden/**` — the re-record is **T-069**'s; this task must not move a label or a
  baseline.
- The pinned dependency versions.

## Notes / gotchas

- **The span must stay a document slice.** The report shows it, and the gate resolves it — a
  synthesised span that is not in the document is a false citation.
- **Do not widen the span to the whole line** if a narrower one carries the date: the report's
  *"Why?"* should show the certification and its date, not the paragraph.
- **A certification with no date must keep failing `freshness`** — the check exists because an
  undated claim cannot be verified. This task fixes the *span*, not the check.
- The same mechanism may affect the **issuer**: the issuer's words are part of the certification's
  context. If the fix needs the issuer's span too, that is **T-076**'s subject — keep them apart.

## Research notes

- **Found by the worker and confirmed by the manager, 2026-11-24** (T-069's blocker, pairs 03 and
  14). The manager reproduced the gate's numbers exactly: `checks_agreement` 0.864, with these two
  pairs among the disagreements.
- The worker's finding in one line: *"the held cert's span stops at the name, so `(2025)` / `(2024)`
  is outside it (`_scan_certifications`)"*.

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.
- 2026-11-24 worker s-2321: claimed; added `_DATE_LABEL`, the three date patterns and
  `_certificate_date_end` to `canonicalise.py`, wired into `_scan_certifications`; wrote the scan
  tests and the report-level test; rebuilt `ai`/`worker`; ran the checks below; proved 03/14 with
  T-069's scan probe.
- 2026-11-24 worker s-2334: rework R1 — the dash form (hyphen/en/em) is taken, the parenthetical and
  phrase forms share one acquisition list, `certified in 2024` is taken, and the brackets are closed
  **after** the date so a date inside the name's own bracket leaves a balanced span; tests for each,
  plus a dash-followed-by-words test; all boxes re-run.

## Report

### 2026-11-24 · worker s-20261124-2321

- **changed**:
  - `apps/ai/app/matching/canonicalise.py` — `_DATE_LABEL`, `_CERT_PARENTHETICAL_DATE`,
    `_CERT_PHRASE_DATE`, `_CERT_COMMA_DATE`, `_certificate_date_end(text, end)`; `_scan_certifications`
    now extends the span over the date and its docstring says so. The span is still
    `text[start:end]`, name first, date after.
  - `apps/ai/tests/matching/test_canonicalise.py` — the CKA fixture assertion now expects
    `…(CKA), 2023`; seven parametrised date forms; an undated cert keeps the name-only span; an expiry
    (`(2024 - 2027)`, `(expires 2027)`) is **not** consumed; a date in the next sentence is not part
    of the span.
  - `apps/ai/tests/analysis/test_report.py` — a scanned held certification reaches the report with
    its year in `held_evidence` (`held is True`, `"2025" in held_evidence`).
- **the shapes accepted** (one four-digit year, immediately after the name): `(2024)`,
  `(Issued 2024)`, `(Jan 2024)`, `in 2019`, `since 2019`, `issued 2019`, `, 2023`.
- **the shapes refused on purpose**: a range `(2024 - 2027)` and an expiry `(expires 2027)` — the
  check reads the **last** year, so an expiry carried into the span would read as an acquisition and
  make a stale cert look current; a bare `2024` with no bracket or comma is not consumed either; a
  full stop ends the search, so a date in the next sentence never joins the span.
- **verified**:
  - `docker compose exec -T ai pytest -q tests/matching tests/analysis` → `102 passed in 11.81s`
  - `docker compose exec -T ai pytest -q tests/golden` → `18 passed in 1.65s` (unchanged — the gate
    replays recorded fixtures and cannot see the scan)
  - `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai pytest -q`
    → `427 passed, 9 skipped in 50.05s` (offline)
  - `docker compose exec -T ai ruff check .` → `All checks passed!`
  - `docker compose exec -T ai ruff format --check .` → `131 files already formatted`
  - **the real scan probe** (T-069's script, run unchanged, on the pinned image): `checks_agreement`
    **0.864 → 0.955** (21/22); the disagree list is now `04,05,13,15,20,21,22` — **03 and 14 are
    gone**; per pair: `03 failed: [] expected: []`, `14 failed: [] expected: []`,
    `19 failed: ['freshness'] expected: ['freshness']` (the stale certification still fails).
  - the probe's `label_agreement` is unchanged at **0.682** (terms) / **0.636** (glue) — this task
    moves the **checks**, not the labels; the rest of the gap is T-076 … T-079's.
- **issues**:
  - `apps/ai/app/analysis/certs.py` was in scope but **needs no change**: `catalogue_cert_terms`
    already hands the scan the names, and the span the scan builds is what `held_evidence` returns.
  - A cert written **only as its acronym** still scans as `name = "Certified Kubernetes
    Administrator (CKA)", term = "CKA"` and the chain's name-in-quote rule would refuse it — that is
    T-069's re-record contract question and **T-078**'s glue, untouched here.
  - The golden baseline is still `golden-v1`; the re-record (T-069) will now see 21/22 instead of
    19/22 on `checks_agreement`.
- **next**: T-076 (the issuer must not become a skill) — the same scan, the other half of a
  certification's context.

### 2026-11-24 · worker s-20261124-2334 — rework R1

The manager's four items, one by one, and nothing else moved:

1. **The dash form is taken** — `_CERT_DASH_DATE = r"\s*[-–—]\s*(?:19|20)\d{2}\b"`: a hyphen, an en
   dash or an em dash, next to the name, followed by the year **and nothing else**. My own probe (the
   manager's forms, the image's code):
   - `… Associate - 2023` → `term = "AWS Certified Solutions Architect - Associate - 2023"`
   - `… Associate – 2023` → same, en dash
   - `… Associate — 2023` → same, em dash
   - `… Associate - a course I took` → `term = "CompTIA Security+"` (a dash followed by words is not
     a date)
2. **One acquisition list, both forms** — `_ACQUISITION` is shared by `_DATE_LABEL` (parenthetical)
   and `_CERT_PHRASE_DATE`, so the phrase form now knows `certified`, the months and `on`; the phrase
   allows the natural `… certified in 2024` (label, then optional `in`, then the year). No expiry
   word (`expires`, `expiry`, `until`, bare `valid`) was added: the hole stays closed. Probe:
   `CompTIA Security+ certified in 2024.` → `term = "CompTIA Security+ certified in 2024"`.
3. **The span never ends inside its own bracket** — `_close_brackets` now runs a **second** time,
   *after* `_certificate_date_end`, so a date written inside the certification's own bracket is
   closed. Probe:
   `Microsoft Certified: Azure Administrator Associate (AZ-104, 2023)` →
   `term = "Microsoft Certified: Azure Administrator Associate (AZ-104, 2023)"` — balanced
   (`count("(") == count(")")`), still a document slice, name inside it.
4. **The three guards hold** — probed on the same image: `(2024 - 2027)` → name only,
   `(expires 2027)` → name only, an undated certification → name only, and a date in the next
   sentence is never taken. The tests for all of them are unchanged and still pass.
5. **The forms still not taken are a documented limitation** — `| 2023`, `Awarded 2023`,
   `awarded in 2023`, `received in 2023`. They fail **conservatively** (name-only span → `freshness`
   fails), never falsely; the module's docstring names them so the next session does not mistake
   them for a defect, and they can be their own task if a document ever needs them. Probe:
   `CompTIA Security+ | 2023` → `term = "CompTIA Security+"`.
6. **The boxes re-run** (this image, my own runs):
   - `pytest -q tests/matching tests/analysis` → **`108 passed in 12.52s`** (was 102; +4 parametrised
     date forms, +2 new tests)
   - `pytest -q tests/golden` → **`18 passed in 1.59s`** (still unchanged — recorded fixtures)
   - `pytest -q` offline (keys blanked) → **`433 passed, 9 skipped in 45.90s`**
   - `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
   - **T-069's scan probe** (unchanged script, this image): `checks_agreement` **0.955** (21/22),
     `label_agreement` 0.636 on the glue variant; `03 failed: [] expected: []`,
     `14 failed: [] expected: []`, `19 failed: ['freshness'] expected: ['freshness']`; disagree list
     `01,04,05,13,15,20,21,22` — **no regression**, 03 and 14 stay out.

**files changed in the rework**: `apps/ai/app/matching/canonicalise.py` (the shared `_ACQUISITION`,
`_CERT_DASH_DATE`, the re-close, the docstring) and `apps/ai/tests/matching/test_canonicalise.py`
(the four new parametrised forms, the `certified in 2024` form, the dash-followed-by-words test, the
bracketed-date test). `apps/ai/app/analysis/certs.py` still needed no change, and no file in
`Do not touch` was opened.

**not touched**: `evaluation/`, `scoring/`, `chains/`, `tests/golden/`, pinned versions. The golden
baseline stays `golden-v1` and T-069 keeps its re-record.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-24 · manager s-20261124-2350 — the mechanism is right; one form of the date is still missed

**Every Done-when box was re-run by the manager, and every one passes.** The numbers below are the
manager's own, not the worker's:

- [x] `docker compose exec -T ai pytest -q tests/matching tests/analysis` → **`102 passed in 11.39s`**
- [x] the undated case keeps the name-only span and `freshness` still fails → the manager's own
      end-to-end probe (the report's `held_evidence` → the gate): dated `2025` → **freshness
      passes**; undated → **freshness fails**; stale `2019` → **freshness fails** ✓
- [x] the span is still a document slice with the name inside → the manager's probe asserts
      `text[start:end] == term` and `name in term` on **17** forms of the manager's own, not the
      worker's ✓
- [x] pairs 03 and 14 → the manager ran T-069's own scan probe, unchanged: **`checks_agreement`
      0.864 → 0.955** (21/22) on both variants, and the disagree list loses **exactly** 03 and 14
      (terms: `04,05,13,15,20,21,22`; glue: `01,04,05,13,15,20,21,22`) ✓ — and `label_agreement`
      is unchanged at 0.682 / 0.636, as the worker said
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`427 passed, 9 skipped in 43.10s`** ✓
- [x] `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted` ✓
- [x] `docker compose exec -T ai pytest -q tests/golden` → `18 passed in 1.44s` ✓ (the gate replays
      recorded fixtures and **cannot** see the scan — the worker said so plainly instead of
      pretending the command proved it, and the scan probe is the right proof)

**The mechanism is accepted.** The span stays the document's own slice, the name stays first, the
date follows, and the three guards are right and tested: an **expiry** (`(expires 2027)`) and a
**range** (`(2024 - 2027)`) are refused (the check reads the **last** year, so an expiry inside the
span would make a stale certification look current — the worker refused it on purpose), a full stop
ends the search, and an undated certification still fails `freshness`. The report really does carry
the year now (`held_evidence` contains `2025`).

**But the goal is not yet met for one form, and it is a common one.** The manager's own probe, with
forms the worker did not write in its test, shows the scan taking **seven** date forms and missing
several more. The one that matters:

| the document says | the scan takes |
|---|---|
| `AWS Certified Solutions Architect - Associate (2025)` | ✅ |
| `… Associate in 2019` / `since 2019` / `issued 2019` / `, 2023` | ✅ |
| **`… Associate - 2023`** (hyphen, en dash, em dash — the bullet-list form) | ❌ **missed** |
| `… Associate | 2023` | ❌ missed |
| `… Associate Awarded 2023` / `awarded in 2023` / `received in 2023` | ❌ missed |

The dash form is how a CV lists a dated certification in a **bullet list**, and an em dash is a form
**this project has already been bitten by** (T-047: *"a wrapped PDF line and an em dash"*). A
certification whose date is written that way keeps the name-only span → `freshness` fails → the
report says `low_confidence` for a certification the user **holds** — the exact false failure this
task exists to remove. It fails **conservatively**, which is why it is a rework and not a blocker.

**One inconsistency in the code, one line.** `_DATE_LABEL` (the parenthetical form) knows
`certified`, `on`; `_CERT_PHRASE_DATE` (the phrase form) knows neither. The project's own vocabulary
already uses that wording (`apps/ai/tests/evaluation/test_checks.py`: `"held_evidence": "CKA
certified in 2024."`).

### Rework (R1) — the fix list, and nothing else changes

1. **Take the dash form**: a hyphen `-`, an en dash `–` or an em dash `—` **immediately followed by
   a four-digit year**. The dash must be adjacent to the name (whitespace is allowed); a dash
   followed by words is not taken.
2. **Make the two label lists agree**: the phrase form must know every **acquisition** word the
   parenthetical form knows (`certified` today). It must **never** learn an expiry word —
   `expires`, `expiry`, `until`, and `valid` on its own are **not** acquisitions and stay out.
3. **The span must never end inside a bracketed group.** `_close_brackets` runs *before* the date is
   appended, so a date written **inside** the certification's own bracket leaves the span ending at
   `…(AZ-104, 2023` — unbalanced, and the report shows it that way. The manager's probe:

   ```
   'Microsoft Certified: Azure Administrator Associate (AZ-104, 2023)'
       term='Microsoft Certified: Azure Administrator Associate (AZ-104, 2023'   <- no closing bracket
   ```

   Re-close the brackets **after** the extension (the module's own invariant: *"Never end a span
   inside a bracketed group the span itself opened"*).
4. **Keep the three guards** — the span stays a document slice, the name stays inside it, and an
   expiry, a range and the next sentence are never taken. Add a test for each new form, and one that
   asserts a dash followed by **words** is not taken.
5. **The other missed forms are a limitation, not a defect for now**: `| 2023`, `Awarded 2023`,
   `awarded in 2023`, `received in 2023` are not taken. They fail conservatively. Say so in the
   module's docstring; they can become their own task if the evidence ever asks for them.
6. Re-run the boxes above. The proof for pairs 03 and 14 stays T-069's scan probe
   (`checks_agreement` **0.955**, 03 and 14 out of the disagree list) — the golden gate cannot see
   the scan and that is not a failure.

**Nothing else in the task changes**: the mechanism, the guards, the tests, the refusal to touch
`evaluation/`, `scoring/`, `chains/` and `tests/golden/` are accepted as they stand.

**The live suite is red, and it is not this task.** The manager ran the whole ai suite with the
provider keys, twice: **5 failed, 429 passed, 2 skipped** (53 s the second time — the 402 fails fast).
The five are exactly the **live provider** tests, and every one of them is the same cause:

```
tests/chains/test_profile.py::test_a_live_extraction_produces_evidence          -> ProfileExtractionError
tests/chains/test_profile.py::test_a_live_resume_shaped_extraction_cites_its_own_words -> ProfileExtractionError
tests/chains/test_requirements.py::test_a_live_extraction_produces_evidence     -> RequirementsExtractionError
tests/spike/test_reasoning_round_trip.py::test_live_two_turn_reasoning_round_trip
tests/test_provider_layer.py::test_live_minimax_call_is_recorded                -> openai.APIStatusError
```

and the provider's own answer is the credit:

```
openai.APIStatusError: Error code: 402 - This request requires more credits, or fewer max_tokens.
  You requested up to 131072 tokens, but can only afford 65516.
```

The manager asked OpenRouter directly (`GET /api/v1/credits`): **`total_credits: 20`,
`total_usage: 20.0034`** — the balance is **zero**. The offline suite — where all of T-075's code
lives — is green (**427 passed, 9 skipped**), and T-075 changes the deterministic scan's span
building and calls no model at all. The balance is the owner's to restore; it is filed in
`docs/BACKLOG.md` together with the finding that the provider layer **never caps `max_tokens`**, so
OpenRouter defaults to the model's full context window and refuses a call a thin balance could have
paid for.

### 2026-11-24 · manager s-20261124-2340 — rework R1 verified; **accepted**

The manager read the rework diff (`3566c22`) and the code as it stands, then re-ran every box and
probed with **its own forms**, not the worker's tests.

**The four rework items, checked one by one.**

1. **The dash form is taken.** `_CERT_DASH_DATE` sits in `_certificate_date_end`'s ordered list and
   reads `\s*[-–—]\s*(?:19|20)\d{2}\b`. The manager's own probe: `… Associate - 2023`,
   `… Associate – 2024` and `… Associate—2024` (no spaces) all extend the span; `… Associate - Q3
   2023` does **not** (a dash followed by words is not a date) ✓
2. **One acquisition list, both forms.** `_ACQUISITION` is shared by `_DATE_LABEL` and
   `_CERT_PHRASE_DATE`; the phrase allows the natural `certified in 2024`. Probe:
   `CompTIA Security+ certified in 2024` → the span carries it ✓. No expiry word entered the list:
   `(valid until 2027)`, `valid 2027`, `- expires 2027` all keep the name-only span ✓
3. **The span never ends inside its own bracket.** `_close_brackets` runs again *after* the date is
   appended. The manager's exact example now reads
   `Microsoft Certified: Azure Administrator Associate (AZ-104, 2023)` — a document slice, brackets
   balanced (`count("(") == count(")")`), and the report's `held_evidence` carries the year ✓
4. **The three guards hold.** Ranges, expiries, a bare year (`CompTIA Security+ 2023`), a date in
   the next sentence and prose (`… in production since 2020`) all keep the name-only span ✓

**The manager's own probe (20 forms + end-to-end freshness, `now_year = 2026`).** Written fresh, so
it is not a re-run of the worker's test cases:

- 10 accepted forms: hyphen, en dash, em dash (spaced and unspaced), `(Mar 2024)`, `issued 2021`,
  `certified in 2024`, the comma form, the bracket-code form, and a dated cert followed by an expiry
  (`- 2023 (expires 2026)` → the span stops at the year) — **10/10**, each a document slice with a
  balanced bracket and the name's words inside it.
- 10 refused forms: range, `(expires 2027)`, `(valid until 2027)`, `valid 2027`, `- expires 2027`,
  `- Q3 2023`, prose, bare year, undated, next sentence — **10/10 name-only**.
- end-to-end (scan → `profile_from_scan` → `certification_report` → `_freshness`): `- 2025` and
  `(2024)` **pass**; `- 2019` (36-month validity) **fails**; `(AZ-104, 2023)` (12-month validity)
  **fails**; `(AZ-104, 2025)` **passes**; undated **fails** — **6/6**.

**The tests bite.** With `_certificate_date_end` replaced by an identity function
(monkeypatched, nothing on disk changed), `pytest -q tests/matching` gives **13 failed, 55 passed** —
every date form, the bracketed-date test and the CKA fixture test fail. The new tests are not
decoration.

**The dataset, re-measured by the manager.** With the glue path over all 22 pairs: `checks_agreement`
**0.955** (21/22), `label_agreement` 0.636, `match_recall` 0.983, `citation_correctness` 1.000,
`score_stability` 1.000; `03 failed: [] expected: []`, `14 failed: [] expected: []`,
`19 failed: ['freshness'] expected: ['freshness']`; disagree list `01,04,05,13,15,20,21,22`. **Every
certification span in all 22 pairs (both sides) is the document's own slice** — asserted directly,
`none` mismatched.

**The boxes, re-run by the manager.**

- `docker compose exec -T ai pytest -q tests/matching tests/analysis` → **`108 passed in 10.70s`** ✓
- `docker compose exec -T ai pytest -q tests/golden` → **`18 passed in 1.43s`** ✓ (recorded fixtures;
  it cannot see the scan — the probe above is the proof, as before)
- `docker compose exec -T ai pytest -q` → **`5 failed, 435 passed, 2 skipped in 53.82s`**: the five
  are the live provider tests, and the manager reproduced the cause on one of them —
  `openai.APIStatusError: Error code: 402 … can only afford 65515`. The balance is still zero; it is
  the owner's, and it is not T-075.
- the same suite with the three provider keys blanked → **`432 passed, 9 skipped`**, plus
  `tests/queue/test_worker.py::test_a_long_handler_keeps_its_lease` failing once and then passing in
  isolation and as `tests/queue` (**35 passed, 1 skipped**) — the known flake, not this task's file.
- `docker compose exec -T ai ruff check .` → `All checks passed!`; `ruff format --check .` →
  `131 files already formatted` ✓
- `scripts/check-drift.ps1` → **no drift**: `ai` and `worker` share one image hash and both match the
  repository, so the image that was tested is the code that was committed ✓

**Scope and privacy.** `git show --stat` for `defa091` and `3566c22`: only
`apps/ai/app/matching/canonicalise.py`, the two test files, the task file and the board. Nothing in
`evaluation/`, `scoring/`, `chains/`, `tests/golden/`, no pinned version. The probe strings are
synthetic certification names and the docs quote none of the dataset's text.

**One nuance, recorded — not a defect.** When a certification's own name ends in a bracketed code
(`… Associate (AZ-104)`) *and* the date is written inside that bracket (`(AZ-104, 2023)`), the span
is `… (AZ-104, 2023)`: the name's `)` becomes the `,` of the date, so `name in term` is not literally
true (it is for every other form). This is unavoidable for that form, it is what the rework asked
for (a balanced span), the span is still the document's slice, and no code relies on `name in term` —
`ScannedCertification` only checks the span length. The worker's bracket test asserts the balanced
span and the name separately, which is the honest assertion.

**Verdict: accepted.** The mechanism, the guards, the dash form, the shared label list, the balanced
bracket and the documented limitation are all in place, and the tests prove them. T-075 is **done**;
T-076 … T-079 remain, and T-069's re-record now measures `checks_agreement` 0.955 instead of 0.864.

