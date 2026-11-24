# T-076 · A certification's issuer must not become a skill

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-24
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

- [ ] a certification's issuer is **not** produced as a skill requirement →
      `docker compose exec -T ai pytest -q tests/matching` → the new test passes
- [ ] the certification itself is **still** found and still reaches the gate (the pair's
      `certs_named` is unchanged) → same command
- [ ] a JD that asks for **both** a certification and the issuer's technology (e.g. *"AWS
      Certified Machine Learning"* **and** *"Amazon Web Services"*) still produces the technology as a
      requirement — the issuer is only dropped when it is the **certification's own name** →
      same command
- [ ] the **pair-13** fixture no longer trips `match_precision` →
      `docker compose exec -T ai pytest -Q tests/golden` → the gate's `match_precision` improves
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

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

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.

## Report

## Blocker

## Manager diagnosis

## Manager review
