# T-075 · A certification's evidence must carry its date

- status: ready
- quest: Q6
- depends: T-064
- owner: -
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

- [ ] a certification's evidence **contains its date** when the document states one — the span
      covers the name *and* the year →
      `docker compose exec -T ai pytest -q tests/matching tests/analysis` → the new tests pass
- [ ] a certification **without** a date keeps its name-only span, and `freshness` still fails for
      it (the check must keep meaning something) → same command
- [ ] the span is still a **slice of the document** (`full_text[start:end]` is the span's text) and
      the certification's name is still inside it → same command
- [ ] the **pair-03 and pair-14** fixtures now agree with their labels (the freshness check passes) →
      `docker compose exec -T ai pytest -Q tests/golden` → the gate's `checks_agreement` improves by
      the two pairs
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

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

## Report

## Blocker

## Manager diagnosis

## Manager review
