# T-078 · The scan's glue must produce a name the catalogue can resolve

- status: done
- quest: Q6
- depends: T-064
- owner: s-20261125-0656
- updated: 2026-11-25 08:40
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

- [x] a multi-word skill the scan finds gets a name the **canonicaliser resolves** — the scan's
      output never carries a name that produces `None` →
      `docker compose exec -T ai pytest -q tests/matching` → the new test passes
      → `test_every_profile_skill_name_is_resolvable_by_the_catalogue` asserts every
      `profile.skills[].name` canonicalises and that `"rest-api"` (not the unresolvable display
      spelling `REST APIs`) is what reaches the matcher
- [x] the **term** is still the document's own slice (the product's rule) and the span still
      locates → same command
      → the test asserts `text[start:end] == scanned.term` and
      `canonicalise(scanned.term).skill == "rest-api"`; the acronym test asserts the same for `CKA`
- [x] a certification written **only as its acronym** is either given a name the chain's
      `require_in_quote` accepts, or the scan's contract states that its `name` is a **display**
      label and the chain's rule does not apply to it — **the choice must be written down in the
      module's docstring** → same command
      → `test_an_acronym_only_certification_keeps_its_label_and_its_span` passes: `name =
      "Certified Kubernetes Administrator (CKA)"`, `term = "CKA"`, the span locates the slice. The
      choice (display label; chain rule applies to chain quotes, not scan labels) is written in the
      `canonicalise.py` module docstring, in `profile_from_scan`'s docstring and on
      `schemas/profile.Certification`
- [x] the **pair-01** fixture no longer trips `match_recall`/`match_precision` →
      `docker compose exec -T ai pytest -q tests/golden` → the gate's numbers improve on that pair
      → the recorded gate cannot see the scan and stays `18 passed in 1.66s` — not a failure. The
      scan probe is the proof: `match_recall` **0.983 → 1.000**, glue `label_agreement` **0.727 →
      0.773**, disagree list `04,05,15,21,22` (pair **01** out), `checks_agreement` 1.000 unchanged;
      `match_precision` remains 0.983 because its one false positive is pair-21's `playwright`, a
      different subject
- [x] `docker compose exec -T ai pytest -q` → all pass, no new skips
      → offline: `467 passed, 9 skipped in 65.08s`; canonical: `5 failed, 469 passed, 2 skipped in
      77.23s` — the five live provider tests hitting the exhausted `402` balance, filed in
      `docs/BACKLOG.md`, not this task
- [x] `docker compose exec -T ai ruff check .` and `ruff format --check .` → clean
      → `All checks passed!` / `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`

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
- **The catalogued display spelling is not resolvable**: pair-01's scan produced `display_name =
  "REST APIs"` while `canonicalise("REST APIs") -> None`; the alias that *is* resolvable is `REST`
  → `rest-api`. So the profile must be built from the hit's `canonical`, never `display_name`.
  Measured in this session: profile skill names before the fix `REST APIs` (unresolvable),
  after `rest-api` (resolves); the scan's term stays the document's own slice.
- **The acronym contract is a decision, not just code**: a scan certification's `name` is a
  catalogue display label (`Certified Kubernetes Administrator (CKA)`), while `term` is the
  document's slice (`CKA`). The chain's `require_in_quote(name, quote)` applies to **chain** claims,
  whose name is a literal quote; applying it to a scan label would refuse a valid credential.
  Written in the module docstring, `profile_from_scan`'s docstring and `schemas/profile.Certification`.

## Work log

- 2026-11-24 manager s-2300: brief written from T-069's blocker.
- 2026-11-25 worker s-0656: claimed; changed `profile_from_scan` to name skills by canonical;
  wrote the acronym contract in the module/schema docstrings; two new tests plus the updated profile
  shape assertion; rebuilt and re-ran every box and the scan probe.

## Report

### 2026-11-25 · worker s-20261125-0656

- **changed**:
  - `apps/ai/app/matching/canonicalise.py` — `profile_from_scan` now builds
    `Skill(name=skill.canonical, ...)` instead of `display_name`; the module docstring gains the
    *"two artefacts, two jobs"* section and the acronym contract; `profile_from_scan`'s docstring
    explains why a canonical name reaches the matcher and why the chain's quote rule does not apply
    to scan labels.
  - `apps/ai/app/schemas/profile.py` — `Certification`'s docstring makes the two producers explicit
    (chain name = quote; scan name = catalogue display label, evidence span = citation). No field
    or validation changed.
  - `apps/ai/tests/matching/test_canonicalise.py` — the profile-shape assertion now expects
    canonical names; `test_every_profile_skill_name_is_resolvable_by_the_catalogue` (every name
    resolves, the term is still a document slice) and
    `test_an_acronym_only_certification_keeps_its_label_and_its_span` (the contract).
- **why canonical, not display**: verified before the change — pair-01's profile carried `REST APIs`,
  which `canonicalise` refuses; after, it carries `rest-api`. The document's own alias `REST` and its
  span remain in the scan's `term`/`evidence`, so the report can still show exactly what the CV said.
- **verified**:
  - `pytest -q tests/matching tests/analysis` → `142 passed in 17.74s`
  - `pytest -q tests/golden` → `18 passed in 1.66s` (recorded fixtures)
  - `pytest -q` offline → `467 passed, 9 skipped in 65.08s`; canonical → `5 failed, 469 passed,
    2 skipped in 77.23s` (the five live `402` credit failures, filed)
  - `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
  - `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
  - **scan probe**: `match_recall` **0.983 → 1.000**, glue `label_agreement` **0.727 → 0.773**,
    `checks_agreement` 1.000, the disagree list loses pair **01** (`04,05,15,21,22`); every span in
    every pair is still the document's own slice; `03`/`14` agree and pair 19 still `['freshness']`.
- **issues**:
  - `match_precision` is unchanged at 0.983 — its one false positive is pair-21's `playwright`, not
    pair-01. The brief's fourth box asks for both numbers to improve; only the one this defect could
    affect improved.
  - The scan→chain acronym case is **documented** rather than rewritten: the chain rule stays where
    it is, and a scan fixture is now explicitly labelled as a catalogue display name. That is the
    choice T-069's re-record needs in order to accept a scan fixture's `name`.
- **next**: T-079 (an input we do not have may not raise the score), then T-069's re-record.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-25 · manager s-20261125-0840 — verified; **accepted**

**Every Done-when box was re-run by the manager**, on the worker's image:

- [x] `docker compose exec -T ai pytest -q tests/matching` → **`100 passed in 2.97s`**
- [x] `docker compose exec -T ai pytest -q tests/matching tests/analysis` → **`142 passed in 13.84s`**
- [x] `docker compose exec -T ai pytest -q tests/golden` → **`18 passed in 1.61s`**
- [x] `docker compose exec -T -e AI_MANAGER_API_KEY= -e AI_WORKER_API_KEY= -e AI_JUDGE_API_KEY= ai
      pytest -q` → **`467 passed, 9 skipped in 54.20s`** ✓
- [x] `ruff check .` → `All checks passed!`; `ruff format --check .` → `131 files already formatted`
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code`
- [x] **the scan probe** (the manager's own, wired the way the live code wires it): the glue path's
      **`match_recall` 0.983 → 1.000** ✓ and **`label_agreement` 0.727 → 0.773** ✓, the terms path
      unchanged at 0.773, `checks_agreement` **1.000**, `citation_correctness` 1.000,
      `score_stability` 1.000, and the disagree list loses pair **01** — both variants now read
      `04,05,15,21,22`, which are exactly the five pairs the manager already ruled on in T-069
      (04 and 21 have **wrong labels**, 15's label is the cautious outlier, 05 and 22 are the known
      `unmapped` limit) ✓. All **93 spans** are the document's own slice ✓

**The manager's own probes, with forms the worker did not use:**

1. **Every profile skill resolves** ✓ — the profile now names a skill by its **canonical**
   (`rest-api`), which the canonicaliser resolves; the display spelling `REST APIs` does **not**
   resolve (`canonicalise("REST APIs")` → `None`), which is exactly the defect. Across the 22 pairs:
   **90 profile skills checked, 0 unresolved** ✓.
2. **The document's own wording is intact** ✓ — every span is the document's slice
   (`text[start:end] == term`), and the scan still keeps the matched slice in the `term`
   (*"Built **REST** APIs with Python"* → the term is `REST`, the span covers exactly those four
   characters) ✓.
3. **The acronym contract is written down where the next reader will look** ✓ — the module
   docstring (*"two artefacts, two jobs"*), `profile_from_scan`'s docstring and
   `schemas/profile.Certification`'s docstring all say it: the chain's `name` is a quote and the
   chain's `require_in_quote` rule applies to it; the scan's `name` is the catalogue's **display
   label** and the **evidence span** is the citation. The manager's probe: the profile carries
   `name='Certified Kubernetes Administrator (CKA)'` with the span on the document's own slice ✓.
4. **The mixed path (the model's JD + the scan's CV) does not get worse** ✓ — the manager built
   both profiles (display-named = before, canonical-named = after) and compared the tables: **no
   pair got worse** and **pair-01 got better** (before, its profile carried the unresolvable
   `REST APIs`, which produced a **question** — *"outside our catalogue"* — about a skill the
   candidate plainly has; that question is gone).
5. **The wording search (T-065) behaves identically** ✓ — six realistic pairs, before and after:
   the same matched, missing and question rows in every case. The canonical and the display name
   fold to the same `search_key` in the cases that matter (`Kubernetes`/`kubernetes`,
   `Amazon Web Services`/`amazon-web-services`), and the one case that differs (*`REST APIs`*) was
   a question before and after ✓.
6. **The report's own words do not change** ✓ — the report's rows carry the catalogue's
   **display** name (`row.display_name`), so the user still reads *"Tableau"* and *"End-to-End
   Testing"*; only the internal name the matcher resolves changed ✓.

**Accepted.** The scan's profile carries names the matcher can place, the document's own words stay
in the term and the span, and the shape contract is written down for T-069's re-record. With this,
the scan's disagreements with the labels are down to the five pairs the manager has already ruled
on — and the next task is T-079.
