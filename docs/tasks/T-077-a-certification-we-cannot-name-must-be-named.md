# T-077 · A certification we cannot name must be named, never counted as held

- status: ready
- quest: Q6
- depends: T-064, T-065
- owner: -
- updated: 2026-11-24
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

- [ ] a certification the catalogue cannot name is carried as a **wording requirement** (the JD's
      own name), so it is never invisible →
      `docker compose exec -T ai pytest -q tests/matching` → the new test passes
- [ ] the certification gate does **not** read "met" for an unverified certification — the factor
      stays binary and the **conservative** value is used (not 1.0) →
      `docker compose exec -T ai pytest -q tests/analysis` → the new test passes
- [ ] the unverified certification is **named** in the report's unmapped bucket (the JD side) and in
      the warnings (the CV side) — the user can see it →
      `docker compose exec -T ai pytest -q tests/analysis` → the new test passes
- [ ] a certification that **is** in the catalogue keeps today's behaviour exactly (the gate fires
      as before, the score is unchanged) → same command
- [ ] the **pair-20** fixture no longer scores 100.0 by accident, and it is listed in the unmapped
      bucket → `docker compose exec -T ai pytest -Q tests/golden` → the gate's numbers improve on
      that pair
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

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

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.

## Report

## Blocker

## Manager diagnosis

## Manager review
