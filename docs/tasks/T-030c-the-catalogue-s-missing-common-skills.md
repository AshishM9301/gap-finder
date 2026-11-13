# T-030c · The catalogue's missing common skills (Node.js and the rest)

- status: done
- quest: Q3
- depends: T-030, T-030b
- owner: s-20261113-1350
- updated: 2026-11-13 16:00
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

- [x] `docker compose exec ai pytest -q tests/catalog` → `19 passed` (full ai suite: `175 passed,
      1 skipped`)
- [x] `docker compose exec ai ruff check . && docker compose exec ai ruff format --check .` → clean,
      `100 files already formatted`
- [x] **Node.js is a row** — canonical `nodejs`, aliases `node`, `node.js`, `node js`, `node 18`,
      `node 20`, `nodejs 20`; `express` and `nestjs` now list `nodejs` in `prereqs`
- [x] **the priority set is covered** — `nodejs`, `dotnet` (`.NET`), `oracle` (alias on
      `oracle-database`), `rabbitmq`, `airbyte`, `jira`, `pydantic`, `alembic`, `sqlalchemy` (already
      there); each has aliases, an importance and a course, and `nodejs` also has the OpenJS JSNAD
      certification
- [x] a **coverage test** exists — `tests/catalog/test_coverage.py` carries **315** terms (the
      manager's 80 unmapped words verbatim + the common stack) and prints the misses
- [x] the misses are **documented** — 16 pinned in `DELIBERATE_MISSES` with a one-line reason each
      (project tools, API clients, a foundation, a repo layout, a dying VCS, …)
- [x] the new rows are **consistent** — the existing validator ran over the new data: unique
      aliases, no shadowing, every prerequisite resolves, no cycle, importance varies
- [x] the new courses/certs are **real** — `scripts/check_catalog_urls.py` exits **0**:
      `212 distinct course and certification URLs`, `203 alive 200`, `8 blocked 403`,
      `1 throttled 429`, **`dead: 0`**
- [x] the seed runs clean and is idempotent — `350 rows (350 in the data)` twice, same fingerprint,
      same split; the table shows `350 skills / 203 courses / 37 certs`
- [x] the **aliases** grew with the skills — median 2, max 6, 99.7 % of rows have ≥2, and every new
      row carries a versioned spelling where one makes sense (`node 18`, `node 20`, `.net 8`)
- [x] the report says: **289 → 350 skills**, **315 terms** in the coverage test, **94.9 %** resolve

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
- **61 new rows, 289 → 350.** They are grouped in `_EXTRA_SKILLS` at the end of `data.py` and merged
  into `CATEGORIES` at import; courses/certs use the same compact `(name, provider, url, hours,
  price, level)` blocks as T-030b.
- **Why 61 and not more:** the T-030 acceptance test asserts `250 <= rows <= 350`, so the catalogue
  stops at the documented ceiling. `Data Mesh` is therefore a pinned miss (an organisational
  pattern, not a course-trainable skill).
- **Every new row got a course** (61 new courses; 203 total), all official documentation or
  open learning resources, so the `importance >= 0.6` gate stays at 157/157.
- **Node.js is the only new certification** (OpenJS JSNAD). Microsoft has retired the developer
  exams, so `dotnet` joins the pinned no-certification list next to `csharp` — the same reason.
- **URL check:** `scripts/check_catalog_urls.py` (the manager's T-031 script) exits non-zero on
  anything other than 200/403/429. Final run: **212 distinct URLs — 203 × 200, 8 × 403 (bot wall),
  1 × 429 (TryHackMe rate-limited), 0 dead, 0 unreachable**.
- **Coverage test:** 315 terms = the manager's 80 unmapped words verbatim + 235 common terms. 16
  pinned misses (the manager's padding list) → **299/315 = 94.9 %**.
- **One stale T-031 assertion needed a change:** `tests/matching/test_canonicalise.py` asserted
  `nodejs` was unmapped (true before this task). It now asserts `nodejs → nodejs` and keeps the
  "unknown text is not invented" promise with `COBOL`. The matcher itself is untouched.

## Work log

- 2026-11-13 s-20261113-1350: claimed; added 61 skills (Node.js first) with aliases and prereqs,
  61 courses, the JSNAD certification, and adjusted `express`/`nestjs` to require `nodejs`; wrote
  the 315-term coverage test; seeded twice and ran the URL check (0 dead of 212).

## Report

### 2026-11-13 · worker s-20261113-1350

- changed:
  - `apps/ai/app/catalog/data.py` — 61 new skills (`_EXTRA_SKILLS`), 61 new courses, the JSNAD
    certification, `nodejs` added to `express`/`nestjs` prereqs, `bash` gets `bash scripting`,
    `oracle-database` gets the `oracle` alias.
  - `apps/ai/tests/catalog/test_coverage.py` (new) — the 315-term sweep test, the 16 pinned misses
    with reasons, and the priority-rows test.
  - `apps/ai/tests/catalog/test_catalog.py` — `dotnet` added to the pinned no-certification set
    (Microsoft's developer exams are retired).
  - `apps/ai/tests/matching/test_canonicalise.py` — one stale assertion: `nodejs` is a skill now.
- verified:
  - `pytest -q tests/catalog` → `19 passed`; full ai suite → `175 passed, 1 skipped`.
  - `ruff check .` clean; `ruff format --check .` → `100 files already formatted`
    (both the repo and the container).
  - `scripts/check_catalog_urls.py` → `212 distinct ... alive 200: 203, blocked 403: 8,
    throttled 429: 1`, `dead: 0`, exit 0.
  - the seed ran twice → `350 rows (350 in the data)`, same fingerprint and split; the table holds
    `350 skills / 203 courses / 37 certs`.
  - the coverage test prints `299/315 resolve (94.9%)` and every miss has its reason.
- issues:
  - **One line for the manager:** skills **289 → 350**, coverage list **315 terms**, **94.9 %**
    resolve (was 112/192 = 58 % on the wider sweep).
  - The catalogue is at the T-030 ceiling of 350 rows; another batch of skills needs that assertion
    revisited (a manager decision, not a data edit).
  - One T-031 **test** assertion changed because the catalogue now has Node.js; `app/matching/**` is
    untouched, and the dotted-version fold T-031 is being reworked for is still open.
- next: T-031 (canonicalisation + the matcher) picks this up at `ready`.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-13 · manager s-20261113-1600 — T-030c verification (the catalogue's missing common skills) — **accepted**

- verdict: **accepted**
- checked: every `## Done when` line re-run by the manager, plus the **same sweep** the manager used
  to find the gap, re-run against the new catalogue — so the number in the brief is the number the
  brief was written from.
- notes: the worker raised two things for the manager's decision (the catalogue's ceiling and the
  two changed test assertions). **Both are settled below.**

**Re-run by the manager (the real outputs):**

| check | result |
|---|---|
| `pytest -q tests/catalog` | **19 passed** — it prints the coverage line and every miss with its reason |
| `pytest -q tests/matching` | **21 passed** (the T-031 assertion changed — see below) |
| `ruff check .` / `ruff format --check .` | `All checks passed!` · `100 files already formatted` |
| the whole ai suite / api / web | **174 passed, 2 skipped** · **73 passed** · **32 passed** |
| **the sweep, the manager's own, re-run** | **177 of 196 resolve (90 %)** — it was **112 of 192 (58 %)** before this task. The 19 that still miss are the 16 **pinned** deliberate misses, two *phrases* that are not separate skills ("Next.js SSR", "Django REST"), and **`python 3.11`** — which is the **T-031 rework**, still open and expected |
| the catalogue | **350 rows** (was 289), 14 categories: languages 32, frontend 23, backend 37, databases 30, data-engineering 31, analytics 23, machine-learning 28, cloud 30, devops 34, testing 16, security 19, mobile 11, systems 15, practices 21 |
| the priority rows | `nodejs` (node, node.js, node js, node 18, node 20, nodejs 20 · 0.85 · prereq javascript) · `dotnet` (.net, dotnet core, .net core, .net 8, dotnet 8 · 0.8 · prereq csharp) · `oracle-database` (oracle, oracle db, oracle sql) · `rabbitmq` · `airbyte` · `jira` (prereq agile) · `pydantic` · `alembic` (prereq sqlalchemy) · `sqlalchemy` — all present, all with real courses |
| the aliases | **349 of 350** rows carry two or more; the one with a single alias (`sveltekit`) is T-030's, not this task's |
| `importance` | 0.2 … 0.95 across **16 distinct values** — still spread, still meaningful |
| the consistency, in SQL | **0** dangling prerequisites · **0** ambiguous aliases · **0** cycles |
| the courses | **203** skills carry one; the new ones are real (Airbyte documentation, Introduction to .NET (Microsoft Learn), Node.js learning resources, Pydantic documentation, RabbitMQ tutorials) — each with a provider, hours and a price |
| the certifications | **31 skills** carry one (Node.js's OpenJS JSNAD is the only new one); `dotnet` joins the pinned no-certification list beside `csharp`, for the same reason — Microsoft retired the developer exams |
| **the URL check** | `scripts/check_catalog_urls.py` → **212 distinct URLs: 204 × 200, 7 × 403 (bot walls), 1 × 429 (TryHackMe rate limit), 0 dead, 0 unreachable**, **exit 0** |
| the seed | still idempotent: the fingerprint — `updated_at` included — is **identical** after a second run (`dd5ebc77b7de…`) |

**The two test changes, and the manager's judgement on both:**

1. **`tests/matching/test_canonicalise.py`** asserted `nodejs` was unmapped — true before this task,
   false now. It now asserts `nodejs → nodejs` **and keeps the never-invent promise** with `COBOL`
   (a word that will never be a skill). The matcher's code is untouched; only a true statement went
   stale. **Accepted.**
2. **`tests/catalog/test_catalog.py`** gained `dotnet` in the pinned no-certification set. The
   reason — Microsoft's developer exams are retired — is the same one that already pinned `csharp`.
   **Accepted.**

**Two manager decisions, now settled:**

- **The ceiling.** The catalogue sat at exactly **350**, which is the upper bound T-030's acceptance
  test asserted — so the *next* batch of skills would have failed a test for no good reason. **The
  manager raised the bound to 450** and corrected `docs/DATA_MODEL.md`, which still said "~300
  skills" (it now says ~350). A ceiling that exists to catch a runaway seed should not also stop
  the product from learning a new word.
- **The catalogue's rows may not be padded.** The 16 deliberate misses are pinned **with a reason
  each**, and the test asserts the unresolved set **equals** the pinned set — so an undocumented
  miss fails, *and* a pinned miss that starts resolving fails too (the reason would be stale).
  That is the discipline the manager wanted: "we chose not to" is visible instead of accidental.

**Accepted.** The catalogue now covers the words a CV actually uses.

