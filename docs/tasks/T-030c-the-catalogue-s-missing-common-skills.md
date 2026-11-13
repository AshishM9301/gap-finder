# T-030c · The catalogue's missing common skills (Node.js and the rest)

- status: ready
- quest: Q3
- depends: T-030, T-030b
- owner: -
- updated: 2026-11-13
- files: apps/ai/app/catalog/data.py, apps/ai/tests/catalog/**, scripts/seed_catalog.py

## Goal

The catalogue must cover the skills a CV actually names. The manager swept **~280 realistic CV
words** through the canonicaliser: the **core** stack resolves well (**83 of 89** typical terms), but
**80 of 192** in a wider sweep are **unmapped** — and the most conspicuous gap is that **Node.js
has no row at all**, even though `express` and `nestjs` are there. A Node.js developer currently
gets no credit for Node.js.

This task closes the gaps that a normal CV would hit.

## Context you need

- The catalogue is committed data in `apps/ai/app/catalog/data.py` — `CATEGORIES` (the skills),
  `COURSES` and `CERTS` (keyed by the canonical skill name).
- The canonicaliser (T-031) is **exact → alias → normalised**. It never invents a skill: an unknown
  word becomes **unmapped**, which is honest but useless to the user. **This task gives the
  catalogue the rows, so the matcher has something to find.**
- **The rules that do not move:**
  - a canonical name is lowercase and hyphenated (`nodejs`, `message-queue`);
  - an alias maps to **exactly one** skill (the validator refuses an ambiguous one);
  - an alias may not shadow another skill's canonical name;
  - `importance` is in `[0, 1]` and must **vary** — a common skill is not a rare one;
  - a prerequisite must name a real row;
  - **no invented courses** — a course needs a real provider, a real URL, published hours and a
    price; the same for a certification.
- **The manager's measurement (2026-11-13) — the words that do not resolve today.** From a sweep of
  ~280 realistic CV words, the unmapped ones were:

  > Objective-C, Bash scripting, Erlang, Clojure, Solidity, Expo, Web Components, Lit, Puppeteer,
  > Symfony, tRPC, Socket.io, **RabbitMQ**, NATS, Celery, Sidekiq, Spring Security, Hibernate,
  > Drizzle, **Alembic**, **Pydantic**, **Oracle**, Vertica, InfluxDB, TimescaleDB, **Airbyte**,
  > Fivetran, Debezium, Kafka Connect, Pig, Data Mesh, Amplitude, Mixpanel, Polars, spaCy, NLTK,
  > Weights & Biases, ECS, Fargate, RDS, CloudFront, Route 53, Bigtable, Cloudflare, Heroku, Vercel,
  > Netlify, DigitalOcean, Linode, Flux, Pulumi, TeamCity, New Relic, Jaeger, Sentry, PagerDuty,
  > Apache, **Jira**, Confluence, Trello, Asana, Notion, Slack, Figma, Postman, Insomnia, Swagger,
  > OpenAPI, GraphQL Playground, SonarQube, Snyk, Trivy, SAFe, Bitbucket, SVN, Monorepo, Semantic
  > Release, **Node.js**, nodejs, **.NET**

  The manager's judgement on that list: **some of those are not skills** (Trello, Asana, Notion,
  Slack, Figma, Confluence, Postman, Swagger, Monorepo, Semantic Release, SVN, SAFe) and adding them
  would be padding. The rest are **real, named in ordinary CVs, and worth a row** — and the ones in
  **bold** are the priority.

## Done when

- [ ] `docker compose exec ai pytest -q tests/catalog` → all pass, and the count is printed in the
      report
- [ ] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean
- [ ] **Node.js is a row** — the canonical name, the aliases a CV uses (`nodejs`, `node.js`,
      `node js`, `node 18`, `node 20`), and `express`/`nestjs` keep their prerequisite on it
- [ ] **the priority set is covered**: `nodejs`, `dotnet` (for `.NET`), `oracle`, `rabbitmq`,
      `airbyte`, `jira`, `pydantic`, `alembic`, `sqlalchemy` — each with aliases, an importance and
      (where a real one exists) a course or a certification
- [ ] a **coverage test** exists: a list of **common CV terms** — the manager's sweep, kept in the
      test file — and at least **90 %** of them canonicalise to a skill. The test prints the count
      and the misses, so the next regression is visible
- [ ] the misses that remain are **documented**: the test pins the ones that are deliberately not
      skills (a project-management tool, a documentation site, a bare practice) with a one-line
      reason each — the same discipline T-030b used for the certifications
- [ ] the new rows are **consistent**: no alias collides, no alias shadows a skill, no dangling
      prerequisite, no cycle, the importance still varies — the existing validator covers all of it
- [ ] the courses and certifications that come with the new rows are **real**, with a provider, a
      URL, hours and a price — and **every new URL returns 200** (or a 403 from a bot wall). Run
      `scripts/check_catalog_urls.py`; **the script must exit 0**
- [ ] the seed still runs clean and is idempotent: the row count grows, the per-category split is
      printed, and a second run leaves the same fingerprint
- [ ] the catalogue's **aliases** grow with the skills — a new row with one alias is a row the
      matcher can only find by an exact string
- [ ] the report says, in one line: the number of skills before and after, the number of terms in
      the coverage test, and the percentage that now resolve

## Files you may touch

- `apps/ai/app/catalog/data.py` (the skills, their aliases, and their courses/certs)
- `apps/ai/tests/catalog/**` (the coverage test)
- `scripts/seed_catalog.py` (only if the seed's output needs to report the new counts)

## Do not touch

- `apps/ai/app/catalog/seed.py`, `apps/ai/app/catalog/models.py` — the validator, the upsert and the
  schema are done and verified.
- `apps/ai/app/matching/**` (T-031) — the matcher is correct: it reports what the catalogue does
  not have. **This task gives the catalogue the rows.**
- `apps/ai/alembic/**` — the table does not change.
- `apps/api/**`.
- The pinned dependency versions.

## Notes / gotchas

- **A missing row is a missing credit.** A candidate who writes "Node.js" today gets **no** skill
  for it, and a JD that asks for Node.js produces an **unmapped** requirement — a question, not a
  gap. Both are the catalogue's fault, and the fix is a row.
- **Do not pad.** A row for "Jira" is defensible (it is named in nearly every engineering CV and it
  has a certification); a row for "Slack" is not. The test pins the deliberate misses with a
  reason, so "we chose not to" is visible instead of accidental.
- **The aliases are the whole point.** A new row with one alias is a row the matcher can only find
  by an exact string — and with embeddings off (`AD-007b`) there is nothing else. Give every new row
  at least two aliases, including the versioned spelling ("node 18", "react 19", "python 3.12").
- **The versioned alias trick works.** The catalogue's existing rows carry exact versions
  ("java 17", "react 18", "vue 3") and they resolve today. Do the same for the new rows rather than
  relying on the fold — the fold is narrow and T-031 is being fixed for the dotted case.
- **`importance` must mean something.** The common, load-bearing skills (the languages, the big
  frameworks, the databases, the cloud) sit near 0.8–0.95; the niche ones near 0.3–0.5. The score
  weighs it (T-032).
- **A prerequisite must be a real row**, and the plan (T-034) walks them — `express` should require
  `nodejs`, not the other way round.
- **This is data work.** It is slow and it is careful. The test is the thing that keeps it honest.

## Research notes

- **Measured by the manager on 2026-11-13:** the **core** stack resolves well — **83 of 89**
  typical CV terms, and **17 of them only through the alias or normalised path** (the fuzzy matcher
  doing its job). A wider sweep of the whole ecosystem: **112 of 192** (58 %), **80 unmapped**.
- **Node.js has no row at all** — `express` and `nestjs` are in the catalogue, so the omission is
  an oversight, not a decision.
- The canonicaliser's **dotted-version fold is being fixed in T-031** (a `python 3.11` did not
  resolve). It does not change this task: give the new rows explicit versioned aliases
  ("node 18", "python 3.12") so they resolve either way.

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
