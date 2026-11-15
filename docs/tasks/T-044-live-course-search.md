# T-044 · Live course and certification search (needs a search API key)

- status: ready
- quest: Q4
- depends: T-034
- owner: -
- updated: 2026-11-15
- files: apps/ai/app/catalog/search.py, apps/ai/app/catalog/**, apps/ai/app/core/config.py, apps/ai/tests/catalog/**, .env.example, docs/CATALOG.md

## Goal

The catalogue's long tail has no course. This task lets the catalogue **look one up** — a live
search for a course or a certification for a skill the catalogue does not carry — so a gap always
comes with something to do.

**This task is optional.** The catalogue-only path must be good enough to ship without it: the
catalogue already covers every skill at importance ≥ 0.6, and the learning plan already works
(T-034). **If the product ships without this, nothing else breaks.** Say that in the report if you
decide the search is not worth it.

## Context you need

- **The catalogue is the fallback, and it stays the fallback.** A search result is **proposed**, not
  trusted: the learning plan's courses come from the catalogue (`docs/API.md` §4), and a searched
  course is only ever a **suggestion** the user sees.
- **A search API key is needed** (the quest's own note). The key goes in the gitignored `.env`
  (`.env.example` gets the empty name). **The product must work with the key absent** — the search
  is off and the catalogue carries the report.
- **A searched course has the same shape as a catalogue course**: `{name, provider, url, hours,
  price_usd, free, level}`. The hours and the price come from the **provider's page** — never
  invented. If the provider does not state the hours, the course is **not usable**: the plan's
  `est_hours` is the exact sum of the courses' hours, so an estimated total would be a lie.
- **The url must be checked** — a search result's link can be dead. The link check exists:
  `scripts/check_catalog_urls.py`.
- **No user content goes to the search provider.** The query is a **skill name** — a canonical
  word like "kubernetes". The user's document, the JD text and the candidate's skills never leave
  the machine.

## Done when

- [ ] `docker compose exec ai pytest -q tests/catalog` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] the search is **off without a key** and the product still works: a test runs the whole
      catalogue path with the key absent and asserts the courses come from the catalogue
- [ ] with a key, a search for a skill the catalogue does not carry returns **real** courses with
      the full shape — a name, a provider, an `https://` url, hours > 0, a price and a level — and
      the test **skips** without a key
- [ ] **a result whose provider states no hours is rejected** — the plan's `est_hours` is the exact
      sum of the courses' hours, so an estimated total would be a lie
- [ ] the searched course is **not** written into the catalogue by a search: it stays a suggestion
      (the catalogue's rows change only when a person changes the data file)
- [ ] **no user content goes to the provider** — a test plants a marker in a document and asserts it
      is absent from the query the provider receives (the query is a canonical skill name)
- [ ] the searched course **passes the catalogue check**: the gate's check 5 verifies that every
      course is the catalogue's — so a searched course is either **added to the catalogue's data**
      (with the source) or the gate must know about suggestions. **Say which you did** — this is a
      design decision the manager must see
- [ ] the **link check** passes for every new url: `scripts/check_catalog_urls.py` exits 0
- [ ] the searched course appears in the **learning plan** as a suggestion — with its provider, its
      hours and its price, and **marked** as searched rather than catalogue (the user must know)
- [ ] the end-to-end check against the running stack: a gap with no catalogue course shows a
      searched suggestion (with a key) — and without a key it shows the honest "no course yet"
- [ ] the report says, in one line: how many of the long tail's skills the search can actually
      cover, and what the key costs (if the provider says)

## Files you may touch

- `apps/ai/app/catalog/**` (the search client, the suggestion model)
- `apps/ai/app/core/config.py` (the key and the provider's settings)
- `apps/ai/tests/catalog/**`
- `.env.example` (the empty key name)
- `docs/CATALOG.md` (how the catalogue and the search fit together)

## Do not touch

- `apps/ai/app/analysis/**`, `apps/ai/app/evaluation/**` — the plan and the gate are done; the
  search only feeds the catalogue.
- `apps/ai/app/catalog/data.py`'s **skills** — this task adds a search, not skills.
- `apps/api/**`.
- The pinned dependency versions.

## Notes / gotchas

- **This task is optional.** The product ships without it. Do not let it block the quest.
- **The provider is a third party.** The only thing that leaves the machine is a canonical skill
  name. Nothing about the candidate, the document or the JD.
- **A search result is not a fact.** The provider's page is the source; the hours and the price come
  from it, and a course without hours is unusable.
- **The gate's catalogue check is in the way** — check 5 verifies that every course in the report
  is the catalogue's. A searched course is not, so either it joins the catalogue's **data** (a
  person, a commit) or the check learns about suggestions. **The manager must see this decision** —
  it is the difference between "the catalogue is the truth" and "a search result is the truth".
- **The dead links rot.** A searched url dies faster than a curated one; the link check is the
  tool, not a hope.
- **Do not let the search replace the catalogue.** The catalogue is offline, free, reproducible and
  in the repo; a search is none of those things.

## Research notes

- The catalogue's long tail: **147 skills below importance 0.6 have no course** (the ≥ 0.6 set is
  at 100 %). The search is the way to cover them.
- The learning plan's `est_hours` is the **exact sum** of the gap's course hours, and the gate
  checks that every course in the report is the catalogue's (T-035's check 5).

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
