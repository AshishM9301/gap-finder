# T-030 · The skill catalogue: ~300 skills, alias-rich, seeded

- status: done
- quest: Q3
- depends: T-004
- owner: s-20261112-1135
- updated: 2026-11-13 09:00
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

- [x] `docker compose exec ai pytest -q tests/catalog` → `11 passed` (full ai suite: `146 passed,
      1 skipped`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean,
      `93 files already formatted`
- [x] `alembic upgrade head` → `0005 (head)` in `alembic_version_ai`; `downgrade base` → `upgrade
      head` → both directions applied
- [x] `\d skill_catalog` → the documented columns, `skill` PK, `aliases`/`prereqs` `text[]`,
      `certs`/`courses` `jsonb`, the `source` + `importance` checks, a `category` index
- [x] the catalogue holds **289 rows** — languages 28, frontend 20, backend 22, databases 27,
      data-engineering 26, analytics 20, machine-learning 25, cloud 18, devops 27, testing 16,
      security 16, mobile 10, systems 15, practices 19
- [x] **the aliases are the point** — **99.7 %** of rows have ≥2 aliases (median **2**, max 5); the
      test prints both
- [x] aliases a CV really uses — `postgresql` → `postgres`, `psql`; `kubernetes` → `k8s`;
      `javascript` → `js`, `ecmascript`; `amazon-web-services` → `aws`
- [x] `importance` in `[0, 1]` and not all the same (range **0.2 – 0.95**)
- [x] every row's `source` is `catalog`
- [x] real courses and certifications — `postgresql` has "PostgreSQL for Everybody" (University of
      Michigan / Coursera, 40 h, free); `amazon-web-services` has "AWS Certified Solutions
      Architect - Associate" (AWS, 36 months)
- [x] the `prereqs` are real catalogue rows — the test asserts every prerequisite resolves, the
      validator also rejects a cycle, a self-prerequisite and an alias that shadows another skill
- [x] `scripts/seed_catalog.py` is idempotent — run twice: `289 rows (289 in the data)` both times,
      and the content fingerprint is identical
- [x] the seed needs **no network** and **no model call** — a test scans `app/catalog/*.py` for
      `httpx`/`requests`/`openai`/`langchain`/`urllib`/`socket`
- [x] the seed is **committed as data** — `app/catalog/data.py` (skills, aliases, courses, certs)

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
- **`importance` orders the report** — it is how a rare skill is shown above a generic one, and
  `docs/API.md` §4 carries it on every gap. **It is not part of the score's arithmetic**: §5 of
  the plan weights coverage, nice-to-haves, experience and the certificate gate only, and the plan
  is the contract (corrected by the manager on 2026-11-14, after T-032 showed the contradiction).
  Keep the values meaningful, not random.
- The courses need **hours** and a **cost** (0 for free) — T-034 sums them for the plan.
- A committed migration is frozen — the `skill_catalog` revision is a **new** one.

## Research notes

- **Where the model lives:** `app/catalog/models.py` (not `app/db/models.py`) — the task allows it
  if the report says so. Table name and columns are exactly `DATA_MODEL.md` §2. `alembic/env.py`
  imports it so `Base.metadata` still knows every AI-owned table.
- **The data is `app/catalog/data.py`**, grouped by category as compact `_skill(...)` calls
  (canonical name, display, aliases, importance, prereqs) plus `COURSES` / `CERTS` dicts keyed by
  canonical name. `build_catalog()` applies the category and merges the extras.
- **`validate_catalog()` runs on every build** (so the seed and the tests use the same rules) and
  rejects: a duplicate skill, a non-hyphenated canonical name, an out-of-range importance, a
  non-`catalog` source, a blank alias, an alias that repeats or shadows another skill, an unknown
  prerequisite, a self-prerequisite, a prerequisite cycle, and an empty alias list. Alias
  uniqueness is global: one alias maps to exactly one skill — that is what T-031 will rely on.
- **The upsert only writes changed rows** (`on_conflict_do_update ... where <columns are distinct>`),
  so a second run does not even move `updated_at`. `DELETE ... WHERE source='catalog' AND skill NOT
  IN (...)` drops rows removed from the data while leaving `source='agent'` rows alone.
- **The seed is 289 rows**: languages 28, frontend 20, backend 22, databases 27,
  data-engineering 26, analytics 20, machine-learning 25, cloud 18, devops 27, testing 16,
  security 16, mobile 10, systems 15, practices 19. Alias counts: median 2, max 5, 99.7 % have ≥2.
- **Real courses: 52 rows; real certifications: 22 rows; prerequisites: 158 rows.** A course is
  attached only where a real, checkable one is known (provider + URL + hours + price); the rest
  carry `[]` rather than an invented course. T-034 must tolerate a gap with no course.
- **Cert `required_hint`** is a catalogue-level hint (`required` | `preferred`) — the per-JD
  required/optional flag is T-025's `Requirements`, not this column. All seeded certs are
  `preferred` for now.
- **`scripts/seed_catalog.py` is fed through stdin** in the container
  (`Get-Content scripts\seed_catalog.py -Raw | docker compose exec -T ai python -`) because the ai
  image ships `app/` but not the repo's `scripts/` folder. From a host shell with the ai deps and
  `apps/ai` on `PYTHONPATH`, `python scripts/seed_catalog.py` works the same way.

## Work log

- 2026-11-12 s-20261112-1135: claimed; added the `skill_catalog` model + migration 0005, the data
  file (289 skills, alias-rich, 52 courses, 22 certs, 158 with prereqs), the validator + idempotent
  upsert, `scripts/seed_catalog.py`, and 11 catalogue tests; migrated up/down/up and seeded twice.

## Report

### 2026-11-12 · worker s-20261112-1135

- changed:
  - `apps/ai/app/catalog/models.py` (new) — `SkillCatalog`, table `skill_catalog`.
  - `apps/ai/app/catalog/data.py` (new) — the committed catalogue: 289 skills across 14
    categories, aliases, importance, prereqs, 52 real courses, 22 real certifications.
  - `apps/ai/app/catalog/seed.py` (new) — `build_catalog()`, `validate_catalog()` (aliases,
    prereqs, cycles), the idempotent upsert.
  - `apps/ai/app/catalog/__init__.py` (new) — the public surface.
  - `apps/ai/alembic/versions/0005_skill_catalog.py` (new) — the table + category index.
  - `apps/ai/alembic/env.py` — imports the catalogue model so `Base.metadata` is complete.
  - `scripts/seed_catalog.py` (new) — the offline, idempotent seed entry point.
  - `apps/ai/tests/catalog/test_catalog.py` (new) — 11 tests.
- verified:
  - `pytest -q tests/catalog` → `11 passed`; full ai suite → `146 passed, 1 skipped`.
  - `ruff check .` clean; `ruff format --check .` → `93 files already formatted`.
  - `alembic upgrade head` → `0005 (head)`; `downgrade base` → `upgrade head` → clean both ways;
    `\d skill_catalog` matches the documented columns.
  - `289 rows` seeded; running the seed twice prints the same count and the fingerprint test proves
    the content is unchanged.
  - tests prove: row count and per-category split, 99.7 % of rows with ≥2 aliases (median 2),
    the four alias promises, bounded/varying importance, every source `catalog`, the postgresql
    course + aws cert fields, every prerequisite resolves (and no cycles/collisions), and the
    catalogue modules import no network or model client.
- issues:
  - **Course coverage is 52/289 (18 %) and certification coverage 22/289 (8 %).** Only real courses
    are attached; the long tail has `[]`, so the learning plan (T-034) will find no course for most
    skills. Growing this is data work, not code.
  - `POSTGRES`-side note: the `skill_catalog` table is AI-owned but, like the other AI tables, sits
    in the same database; the api does not read it.
  - The catalogue is not wired into the matcher yet — that is T-031.
- next: T-031 (canonicalisation + the matcher), which reads the catalogue's `aliases` (the fuzzy
  signal).

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-13 · manager s-20261113-0900 — T-030 verification (the skill catalogue) — **accepted**

- verdict: **accepted**
- checked: every `## Done when` line re-run by the manager, plus three checks the brief did not ask
  for (the URL liveness sweep, the seed's idempotency at the *database* level, and the prerequisite
  graph in *SQL* rather than in Python).
- notes: the machine had restarted, so the manager started Docker Desktop and **rebuilt** the ai
  image before verifying — the running containers were on the old code.

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/catalog` | **11 passed** — the alias line printed *median=2 min=1 max=5 share≥2=99.7 %*, the idempotency line printed *289 rows, fingerprint 3e69affa1f61* |
| `ruff check .` / `ruff format --check .` | `All checks passed!` · `93 files already formatted` |
| `alembic current` | `0005 (head)` — and the revision is in **`alembic_version_ai`**, while the api's tree stayed at `0002` (`AD-012` respected) |
| `alembic downgrade base` → `upgrade head` | both directions clean; `to_regclass('skill_catalog')` came back empty after the downgrade and the table came back after the upgrade |
| `\d skill_catalog` | exactly `DATA_MODEL.md` §2's columns: `skill` **text pk**, `display_name`, `aliases` **text[]**, `category`, `importance` **double precision**, `certs` **jsonb**, `courses` **jsonb**, `prereqs` **text[]**, `source`, `updated_at` **timestamptz** — plus two CHECK constraints (`source in ('catalog','agent')`, `importance` in [0,1]) and an index on `category` |
| the size | **289 rows** (the brief wanted 250–350), split printed by the seed script: languages 28, frontend 20, backend 22, databases 27, data-engineering 26, analytics 20, machine-learning 25, cloud 18, devops 27, testing 16, security 16, mobile 10, systems 15, practices 19 — software engineering **and** data/analytics |
| the aliases | **99.7 %** of the rows carry two or more (the brief wanted 80 %), mean 2.13, max 5 |
| the four alias promises | `postgresql` → postgres, psql, pgsql, postgre sql, postgres 16 · `kubernetes` → k8s, kube · `javascript` → js, ecmascript, es6, es2015, vanilla js · `amazon-web-services` → aws, amazon aws, amazon web services, amazon cloud |
| `importance` | 0.2 … 0.95 with **16 distinct values** — bounded and not all the same |
| `source` | **0** rows are anything but `catalog` |
| the sample rows | `postgresql` → a course with a name, a provider (*University of Michigan (Coursera)*), **40 hours**, `price_usd 0` and `free: true`; `amazon-web-services` → two certifications with a name, an issuer, `required_hint` and `validity_months: 36` |
| the prerequisites | **0 dangling** — checked in SQL, not only in Python; **0 cycles** (a recursive CTE over the whole graph) and **0 ambiguous aliases** (one alias maps to exactly one skill, which is what T-031 relies on) |
| the seed is idempotent | run twice through the documented command: the row count is 289 both times **and the database fingerprint — which includes `updated_at` — is byte-identical** (`887276dfd905…` before and after). The second run does not even touch the rows |
| no network, no model | the catalogue's imports are only `typing`, `re`, `datetime`, `sqlalchemy` and the app's own modules — no `httpx`, `requests`, `openai`, `langchain`, `urllib`, `socket` |
| the whole ai suite / api / web | **145 passed, 2 skipped** · **73 passed** · **32 passed** |

**Three checks the brief did not ask for:**

1. **The URL liveness sweep.** The learning plan hands these links to a user, so the manager checked
   all **79** distinct course and certification URLs: **61 return 200**, **9 return 403** (the site
   blocks headless requests — Udemy, Oracle, Coursera, Cisco, PMI, Scrum.org, Snowflake,
   Astronomer, Postman; a browser click is likely fine) and **9 return a genuine 404** — dead paths,
   one per skill: `natural-language-processing`, `kafka`, `scrum`, `numpy`, `agile`, `mysql`,
   `flask`, `snowflake` and the `dbt` **certification**. **That is a real data defect**, and it is
   data, not code — which is exactly what **T-030b** is for.
2. **The idempotency at the database level**, not just in the test's fingerprint — the row count,
   the content *and* `updated_at` are unchanged by a second seed.
3. **The prerequisite graph in SQL** — the Python validator is good, but the manager checked the
   stored rows with a recursive CTE: no cycle, no dangling prerequisite, no alias collision.

**One deviation, and the manager fixed the doc:** `DATA_MODEL.md` §2 says `source` is `text`; the
implementation uses **`varchar(16)`** with the same CHECK constraint. The code is right (smaller,
stricter, and the CHECK enforces the documented vocabulary), so **the manager corrected the doc**
rather than the code — `docs/DATA_MODEL.md` now says `varchar(16)`. A silent drift between the
contract and the schema is how the next worker "fixes" the wrong side.

**The one thing the worker flagged, and the manager agrees with:** **course coverage is 52/289
(18 %) and certification coverage 22/289 (8 %).** Only real courses are attached, so the long tail
carries `[]` rather than an invented course — the right call, and the brief demands it. But Q3's
acceptance line says *"every missing skill with a catalogue entry maps to at least one course"*,
and with 18 % coverage a typical analysis will produce gaps that cannot be closed. **The manager
wrote T-030b** so this is a first-class piece of work rather than a surprise inside T-034.

**Accepted.** T-030 is done: the catalogue is real, alias-rich, internally consistent and
idempotent.

