# T-034 · The learning plan: courses, order, prerequisites, hours, cost

- status: ready
- quest: Q3
- depends: T-030, T-033
- owner: -
- updated: 2026-11-12
- files: apps/ai/app/analysis/**, apps/ai/app/catalog/**, apps/ai/tests/analysis/**, apps/ai/app/scoring/**

## Goal

Every gap turns into **something to do**: the courses from the catalogue, in an order that respects
the prerequisites, with the hours and what it costs. The plan is code, not a model's opinion.

## Context you need

- The catalogue (T-030) holds the courses (`skill_catalog.courses`: name, provider, url, hours,
  price_usd, free, level) and the prerequisites (`skill_catalog.prereqs`).
- The gaps come from T-033 — each one already carries the JD's evidence.
- The report shape is fixed in [`docs/API.md`](../API.md) §4: `learning_plan` is a list of
  `{step, skill, prereqs, est_hours, free}` — the contract says a gap's courses live on the gap
  itself (`missing[].courses`), so **keep both in step** and say which one you filled.
- The plan is ordered by the **prerequisites** — a course for `kubernetes` that needs `docker` comes
  after it.

## Done when

- [ ] `docker compose exec ai pytest -q tests/analysis` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] **every missing skill with a catalogue entry maps to at least one course** — a test iterates
      the gaps and asserts it (the quest's acceptance line)
- [ ] a missing skill with **no** catalogue entry maps to **no** courses and is **still reported** —
      the gap is the fact, the courses are the help
- [ ] the courses come from the **catalogue** — the test asserts a known skill's plan contains the
      catalogue's course name and provider, and nothing invented
- [ ] the order respects the **prerequisites**: a course whose prerequisite is another planned skill
      comes after it — the test builds a skill with a two-level prerequisite chain and asserts the
      order
- [ ] the plan reports **hours** and a **cost** (`price_usd`, 0 for free) and the totals sum
      correctly
- [ ] a **free** course is marked `free: true` and contributes 0 to the cost
- [ ] the plan is **deterministic** — the same gaps give the same plan, five times in a row
- [ ] the plan is written into the report payload (`learning_plan`, and the courses on each gap) and
      the `analyses` row is updated with it — a test reads the row back
- [ ] **no model call happens** while planning — a test asserts the `llm_calls` count does not change

## Files you may touch

- `apps/ai/app/analysis/**` (the planner)
- `apps/ai/app/catalog/**` (read-only lookups)
- `apps/ai/tests/analysis/**`

## Do not touch

- `apps/api/**`.
- `apps/ai/app/catalog/**`'s data — you read it, you do not rewrite it.
- `apps/ai/app/llm/**` (T-020).
- The pinned dependency versions.

## Notes / gotchas

- **The plan is code.** A model proposing courses would invent courses, URLs and prices — exactly
  what the catalogue exists to prevent. The model may *order* or *explain* the plan, but the plan
  itself comes from the catalogue.
- **A course may be a tutorial, not a video course.** 25 of the catalogue's courses are official
  documentation or tutorial sites (MDN, nginx.org, numpy.org, nextjs.org/learn, the AWS and Google
  docs) — real, with real hours, labelled by their provider. When a skill has **both**, put the
  **video course first**: the user asked how to learn, not where the documentation lives. The
  catalogue's shape gives no "kind" field, so the plan cannot tell them apart — prefer the course
  whose provider is a course provider (Coursera, edX, freeCodeCamp, Udemy, A Cloud Guru, Pluralsight,
  the training arm of a vendor) over a documentation site.
- **A prerequisite that is not in the catalogue is a broken plan** — T-030 asserts the
  prerequisites resolve; if you hit one, fix the data, not the planner.
- **The plan is per gap, not per candidate.** A gap lists the courses for *that* skill; the plan
  merges them into an order. The two must agree — a course in the plan is on some gap.
- **The hours are an estimate** (`est_hours` in the contract) — the catalogue's hours are what the
  provider states. Do not invent a per-skill total that the courses do not add up to.
- **Free is a real case**: many catalogue entries are free, and a plan of only paid courses reads
  as "you cannot afford to close the gap" when the opposite is true.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
