# T-030b · The course and certification coverage (the catalogue's long tail)

- status: ready
- quest: Q3
- depends: T-030
- owner: -
- updated: 2026-11-13
- files: apps/ai/app/catalog/data.py, apps/ai/tests/catalog/**, scripts/seed_catalog.py

## Goal

A gap the user is told to close must come with **something to do**. Today only **52 of 289** skills
have a course and **22 of 289** have a certification — so most gaps a report names would have
**nothing** attached. This task grows the catalogue's course and certification data until the
learning plan (T-034) can actually close a gap, and it **repairs the dead links** that are already
there.

## Context you need

- The catalogue is committed data in `apps/ai/app/catalog/data.py` — `CATEGORIES` (the skills),
  `COURSES` and `CERTS` (keyed by the canonical skill name).
- The shape of a course is fixed: `{name, provider, url, hours, price_usd, free, level}` — `free`
  is derived from the price, so a free course is `price_usd = 0`.
- The shape of a certification: `{name, issuer, url, validity_months, required_hint}`.
- **The rule that matters: no invented courses.** A real course with a real provider, a real URL,
  published hours and a price. An invented course is worse than no course — the user finds out.
- **The manager measured the dead links** (2026-11-13): of the 79 distinct course and certification
  URLs, **61 return 200**, **9 return 403** (the site blocks headless requests — a browser click is
  likely fine: Udemy, Oracle, Coursera, Cisco, PMI, Scrum.org, Snowflake, Astronomer, Postman) and
  **9 return a genuine 404**: `natural-language-processing`, `kafka`, `scrum`, `numpy`, `agile`,
  `mysql`, `flask`, `snowflake` and the **`dbt` certification**. Those nine must be fixed or
  replaced.
- **Q3's acceptance line depends on this:** *"every missing skill with a catalogue entry maps to at
  least one course"*. The learning plan (T-034) is code and reads the catalogue — it will not invent
  anything. So this task is what makes that acceptance line reachable.
- `importance` is the catalogue's own weight (0–1): a rare, load-bearing skill sits near 0.9, a
  broad context skill near 0.35. **Use it to decide what to cover first** — the skills a report will
  name most often are the common ones, not the exotic ones.

## Done when

- [ ] `docker compose exec ai pytest -q tests/catalog` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] **every skill with `importance >= 0.6` has at least one course** — a test asserts it and
      prints how many are covered (this is the coverage line Q3's acceptance needs)
- [ ] **every skill with `importance >= 0.8` has at least one certification *or* a documented
      reason it has none** — the reason lives in the report, not in the data
- [ ] **the nine dead URLs are gone**: every URL in `COURSES` and `CERTS` returns **200** (or a
      **403** from a site that blocks headless requests — a browser must reach it). A **404** is a
      failure. The check is scripted and its output is in the report; a URL that cannot be fixed is
      **removed**, not left dead
- [ ] the new courses are **real**: a name, a provider, a URL, hours and a price — and the test
      asserts the fields on every course row, not only on a sample
- [ ] **the free/paid mix is honest**: at least a **quarter** of the courses are free, because a
      plan of only paid courses reads as *"you cannot afford to close this gap"* when the opposite
      is true. The test prints the share
- [ ] the certifications carry a `validity_months` where the issuer states one, and `null` where
      they do not — the freshness check (T-035) reads it
- [ ] **the seed still runs clean**: `docker compose exec ai alembic upgrade head` then the seed
      script → the row count grows, the per-category split is printed, and running it twice leaves
      the same fingerprint
- [ ] the catalogue's internal consistency still holds: no duplicate alias, no dangling
      prerequisite, no cycle — the existing validator run over the new data
- [ ] the catalogue's **skill** rows are untouched by this task (except where a course forces a
      correction) — the skills, the aliases and the prerequisites are T-030's, and this task adds
      the **courses and certifications**
- [ ] the report says, in one line: the number of skills with a course before and after, and the
      number of dead URLs fixed

## Files you may touch

- `apps/ai/app/catalog/data.py` (the `COURSES` and `CERTS` data)
- `apps/ai/tests/catalog/**` (the coverage tests)
- `scripts/seed_catalog.py` (only if the seed's output needs to report the new counts)

## Do not touch

- `apps/ai/app/catalog/seed.py`, `apps/ai/app/catalog/models.py` — the validator, the upsert and the
  schema are done and verified.
- `apps/ai/app/catalog/**`'s skill definitions — the skills, the aliases and the prerequisites are
  T-030's.
- `apps/ai/alembic/**` — the table does not change.
- `apps/api/**`.
- The pinned dependency versions.

## Notes / gotchas

- **The URL is the promise.** The user clicks it. A course whose link 404s is a broken promise, and
  it is worse than a missing course — the report would say "take this course" and send the user
  nowhere. **Remove what cannot be fixed.** An honest gap beats a dead link.
- **A 403 is not a dead link.** Coursera, Udemy, Oracle, Cisco, PMI, Scrum.org, Snowflake,
  Astronomer and Postman block headless requests. Check them in a browser before you remove them.
- **Hours and prices are what the provider publishes** — do not estimate them. If the provider does
  not state the hours, pick a different course that does.
- **`free` is derived** from `price_usd`; never set it by hand. A free course is `price_usd = 0`.
- **Do not attach a course to a skill it does not teach.** "Introduction to Machine Learning" on a
  `numpy` row is padding, and the user finds out.
- **Keep the data committed.** The catalogue is a file in the repo, not a download at build time —
  the seed must need no network.
- **The priority order is the importance**: cover the skills a report names most often first
  (languages, the big frameworks, the databases, the cloud), and let the long tail stay empty rather
  than filling it with noise.
- **This is data work.** It is slow and it is careful, and there is no clever code to write. The
  test is the thing that keeps it honest.

## Research notes

- **Measured by the manager on 2026-11-13:** 289 skills · 52 with a course (18 %) · 22 with a
  certification (8 %) · 158 with prerequisites · 79 distinct course and certification URLs · **61
  return 200, 9 return 403 (bot-blocked), 9 return 404 (dead)**.
- The nine dead URLs, with their skills: `natural-language-processing` (Natural Language
  Processing), `kafka` (Apache Kafka 101), `scrum` (Scrum Master Certification), `numpy` (NumPy
  Tutorial), `agile` (Agile Fundamentals), `mysql` (Introduction to Relational Databases), `flask`
  (Flask Web Development), `snowflake` (Snowflake Fundamentals) and the `dbt` certification.

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
