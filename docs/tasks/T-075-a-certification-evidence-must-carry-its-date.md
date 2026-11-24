# T-075 · A certification's evidence must carry its date

- status: review
- quest: Q6
- depends: T-064
- owner: s-20261124-2321
- updated: 2026-11-24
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

## Blocker

## Manager diagnosis

## Manager review
