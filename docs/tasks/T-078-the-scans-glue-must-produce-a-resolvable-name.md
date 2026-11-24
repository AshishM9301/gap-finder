# T-078 · The scan's glue must produce a name the catalogue can resolve

- status: ready
- quest: Q6
- depends: T-064
- owner: -
- updated: 2026-11-24
- files: apps/ai/app/matching/canonicalise.py, apps/ai/app/schemas/profile.py, apps/ai/tests/matching/test_canonicalise.py

## Goal

A skill the scan finds must arrive under a name the **catalogue can resolve** — otherwise the
matcher cannot place it and the report shows a gap the candidate does not have. And the scan's
output must be **loadable by the chain**, so a scan fixture can become a chain fixture.

## Context you need

- **The pair**: **01** — the CV says *"REST APIs"*; `profile_from_scan` names the skill
  **"REST APIs"**, and `canonicalise("REST APIs")` → `None` → a **false gap** *and* an unmapped
  question.
- **The rule**: the catalogue's canonical names are lowercase and hyphenated (`rest-api`,
  `amazon-web-services`) and its aliases carry the spellings people write. The **term** is the
  document's own slice (that is the product's rule — *"the term is not the catalogue's name: it is
  the slice the scan found"*), but the **name** the matcher resolves must be the catalogue's.
- **The second half of this task** is the **shape** contract. The scan produces
  `name = "Certified Kubernetes Administrator (CKA)", term = "CKA"` for a certification written only
  as its acronym — and the chain's `require_in_quote(name, quote)` **refuses** it (*"The cited
  evidence does not support the claim."*). The 22 golden pairs spell every certification out, so
  this does not bite today — but the re-record must decide what a **scan fixture's** contract is:
  the chain's name-in-quote rule, or the evidence span.
- The manager's ruling: the **name** must be resolvable; the **term** stays the document's own
  words; and the two artefacts of the scan must be explicit about which is which.

## Done when

- [ ] a multi-word skill the scan finds gets a name the **canonicaliser resolves** — the scan's
      output never carries a name that produces `None` →
      `docker compose exec -T ai pytest -q tests/matching` → the new test passes
- [ ] the **term** is still the document's own slice (the product's rule) and the span still
      locates → same command
- [ ] a certification written **only as its acronym** is either given a name the chain's
      `require_in_quote` accepts, or the scan's contract states that its `name` is a **display**
      label and the chain's rule does not apply to it — **the choice must be written down in the
      module's docstring** → same command
- [ ] the **pair-01** fixture no longer trips `match_recall`/`match_precision` →
      `docker compose exec -T ai pytest -Q tests/golden` → the gate's numbers improve on that pair
- [ ] `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean

## Files you may touch

- `apps/ai/app/matching/canonicalise.py` (`profile_from_scan` and the names it builds)
- `apps/ai/app/schemas/profile.py` (only if a field's meaning must be made explicit)
- `apps/ai/tests/matching/test_canonicalise.py`

## Do not touch

- `apps/ai/app/catalog/**` — the catalogue's names and aliases are the project's decisions (T-030,
  T-060); the scan must fit **them**, not the other way round.
- `apps/ai/app/chains/**` — the chain's evidence rule does not change here.
- `apps/ai/app/matching/matcher.py` — the buckets do not change.
- `apps/ai/tests/golden/**` — T-069's.
- The pinned dependency versions.

## Notes / gotchas

- **Two artefacts, two jobs**: the **term** is what the document says (*"REST APIs"*), the **name**
  is what the catalogue calls it (*"rest-api"*). The report shows the term; the matcher resolves
  the name.
- **Do not fix it by changing the catalogue.** `rest-api` exists with its aliases; the scan must
  find the *skill* and then let the canonicaliser name it.
- The acronym case is a **contract** question, not only a code question — write the answer down
  where the next reader will look (the module's docstring), because the re-record will depend on it.

## Research notes

- **Found by the worker and confirmed by the manager, 2026-11-24** (T-069's blocker, pair 01, and
  the "the scan -> chain shape is not total" note).

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.

## Report

## Blocker

## Manager diagnosis

## Manager review
