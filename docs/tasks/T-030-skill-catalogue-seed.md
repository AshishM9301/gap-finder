# T-030 · The skill catalogue: ~300 skills, alias-rich, seeded

- status: ready
- quest: Q3
- depends: T-004
- owner: -
- updated: 2026-11-12
- files: apps/ai/app/catalog/**, apps/ai/alembic/**, scripts/seed_catalog.py, apps/ai/tests/catalog/**

## Goal

The catalogue the matcher needs: **~300 canonical skills** for software engineering and data /
analytics, each with its **aliases** — the thing that makes fuzzy matching work at all, because
embeddings are off. Plus the certifications and the courses, so a gap can later be turned into a
learning plan.

## Context you need

- The table is `skill_catalog` in [`docs/DATA_MODEL.md`](../DATA_MODEL.md) §2 — **AI-owned**, so it
  belongs to the **ai service's** Alembic project (`alembic_version_ai`, `AD-012`), not the api's.
- Columns: `skill` (pk, the canonical name — `postgresql`), `display_name` (`PostgreSQL`),
  `aliases[]`, `category`, `importance` (0–1), `certs` (jsonb), `courses` (jsonb), `prereqs[]`,
  `source` (`catalog` | `agent`), `updated_at`.
- **Embeddings are OFF** (`AD-007b`) — so **alias coverage is the fuzzy matcher**. A skill with no
  aliases is a skill that can only be matched by an exact string.
- The seed script is named in [`AGENTS.md`](../AGENTS.md) §9: `scripts/seed_catalog.py`.
- The catalogue holds the **canonical** names; the free-text → canonical mapping is T-031's job.
- The learning plan (T-034) reads the `courses` and `prereqs` columns — so they must be real, not
  placeholders.

## Done when

- [ ] `docker compose exec ai pytest -q tests/catalog` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] `docker compose exec ai alembic upgrade head && docker compose exec ai alembic current` → the
      new revision applied in **`alembic_version_ai`**; `downgrade base` → `upgrade head` → both
      directions work
- [ ] `\d skill_catalog` → the columns of `DATA_MODEL.md` §2, with `skill` as the primary key and
      `aliases` / `prereqs` as arrays
- [ ] the catalogue holds **between 250 and 350 rows** — software engineering **and** data/analytics
      (the report says the exact number and the split per category)
- [ ] **the aliases are the point**: at least **80 %** of the rows have **two or more** aliases, and
      the test prints the median alias count (a catalogue with one alias per row is not usable)
- [ ] the aliases are the ones a CV actually uses: `postgresql` has `postgres`, `psql`;
      `kubernetes` has `k8s`; `javascript` has `js`, `ecmascript`; `amazon web services` has `aws`
- [ ] the `importance` values are in `[0, 1]` and **not all the same** (a score needs them to differ)
- [ ] every row's `source` is `catalog` — nothing is marked `agent` (that flag is for rows an agent
      adds later)
- [ ] **a sample of the rows carries real courses and certifications**: the test asserts that
      `postgresql` has at least one course with a name, a provider, hours and a cost, and that
      `aws` has a certification with a name and an issuer
- [ ] the `prereqs` are **real skill names that exist in the catalogue** — a prerequisite that is not
      a row is a broken plan; the test asserts every prerequisite resolves
- [ ] `scripts/seed_catalog.py` is **idempotent**: running it twice leaves the same row count and
      the same content (it must upsert, not duplicate)
- [ ] the seed needs **no network** and **no model call** — it is a file of data
- [ ] the seed is **committed as data** (a JSON/py file in the repo), not generated at run time

## Files you may touch

- `apps/ai/app/catalog/**` (the model, the loader, the seed data)
- `apps/ai/alembic/**` (the `skill_catalog` revision)
- `scripts/seed_catalog.py`
- `apps/ai/tests/catalog/**`

## Do not touch

- `apps/api/**` — the table is AI-owned.
- `apps/ai/app/retrieval/**` (T-022), `apps/ai/app/chains/**` (T-024/T-025).
- `apps/ai/app/db/models.py` — if the `skill_catalog` model belongs there, add it there; if you
  put it in `app/catalog/`, say so in the report and keep the table name identical.
- The pinned dependency versions.

## Notes / gotchas

- **The catalogue is the difference between a working matcher and a broken one.** With embeddings
  off, the only fuzzy signal is the alias table. An LLM may write "Postgres 15", "PSQL", "PGSQL" or
  "PostgreSQL 16" — the aliases have to cover the ways people actually write these.
- **Canonical names are lowercase and hyphenated** (`postgresql`, `amazon-web-services`); the
  `display_name` is the pretty one. T-031 canonicalises to this form.
- **Aliases are the plural of the name.** `amazon-web-services` → `aws`, `amazon aws`, `amazon
  web services`. `nodejs` → `node`, `node.js`, `node js`.
- **Do not put a skill in the catalogue that you cannot match.** Every alias is a promise that a CV
  using that word will be found.
- **`importance` feeds the score's weights** — it is how a rare skill counts more than a generic
  one. The score (T-032) reads it; keep the values meaningful, not random.
- The courses need **hours** and a **cost** (0 for free) — T-034 sums them for the plan.
- A committed migration is frozen — the `skill_catalog` revision is a **new** one.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
