# T-048 · Nothing vanishes: the report says what the catalogue could not name

- status: ready
- quest: Q5
- depends: T-047, T-033
- owner: -
- updated: 2026-11-16
- files: apps/ai/app/analysis/report.py, apps/ai/app/analysis/narrative.py, apps/ai/app/analysis/store.py, apps/ai/app/schemas/**, apps/ai/tests/analysis/**, apps/ai/tests/golden/**, apps/api/app/schemas/**, apps/api/app/api/v1/jobs.py, apps/api/tests/**, apps/web/src/lib/api/client.ts, apps/web/src/lib/report/**, apps/web/src/components/report/**, apps/web/src/lib/**/*.test.ts, docs/API.md, docs/DATA_MODEL.md

## Goal

Every skill the user has and every requirement the job description has that **the catalogue does
not know** is shown to them — as *"outside our catalogue"*, never as a gap and never as excess,
and never invisible. The score states what it was computed over.

## Context you need

- **The matcher already computes it.** `apps/ai/app/matching/matcher.py` fills
  `MatchTable.unmapped` for **both** sides: a profile skill the catalogue cannot resolve
  (`side="profile"`, line 41) and a requirement it cannot resolve (`side="requirement"`, line 53).
  Its own docstring says: *"It is never guessed into a skill: an unmapped requirement is a
  question, not a gap."*
- **The payload drops it.** `apps/ai/app/analysis/report.py`'s payload has `matched`, `missing`,
  `excess`, `certs_*`, `learning_plan`, `tips`, `fit_summary` — and **no `unmapped`**. The
  profile-side unmapped items therefore reach **nobody**.
- **The narrative mentions only the requirement side** (`apps/ai/app/analysis/narrative.py`: the
  prompt line *"unmapped requirements (a question, not a gap)"*).
- **The score is already honest about the denominator** — an unmapped requirement is not counted
  as missing, so the *calculation* is right; the **display** must say so.
- **The catalogue has 350 skills.** A real resume will mention things it does not have (a niche
  framework, an internal tool, a language). Today those **silently vanish**: the report shows
  *Extra 0*, a lower score and a longer gap list, and never says why. That is the worst failure
  mode in the product: it reads as a verdict about the person.
- **The chain's `warnings` do not reach the payload either.** `apps/ai/app/chains/profile.py`
  drops an item it cannot cite and names it in the profile's `warnings` (T-047), and the pipeline
  writes those warnings into the `extracted-profile` **artefact** — and stops there. The payload
  (`apps/ai/app/analysis/report.py`) carries no warnings, so a user whose five job titles were
  dropped is **never told**. (The manager's T-047 brief said "the report already carries them";
  that was **wrong** — checked and corrected on 2026-11-16.)
- The report page's tabs are `Gaps` / `Learning plan` / `Certifications` / `Resume tips & Fit`
  (`apps/web/src/components/report/report-tabs.tsx`), and the score header shows the
  matched / gaps / extra counts (`score-header.tsx`).

## Done when

- [ ] the **ai's report payload** carries the unmapped items from **both** sides, with their text
      and their evidence → `docker compose exec -T ai pytest -q tests/analysis` → the new test in
      `tests/analysis/test_report.py` passes
- [ ] the payload also carries the **chain's warnings** — the items T-047 drops ("Excluded 'X'
      from roles: …") — so a dropped claim is **visible** to the user and not only in an artefact →
      same command
- [ ] the page shows the exclusions in plain words (*"We could not support 5 of the claims in your
      resume, so they are not in the report"*) → `cd apps/web && pnpm test` → the new test passes
- [ ] a profile skill the catalogue cannot resolve appears in the payload as **unmapped** and does
      **not** appear in `excess` and does **not** become a `missing` requirement → same command
- [ ] a requirement the catalogue cannot resolve appears as **unmapped**, and the **score is
      unchanged** by it (it is not a gap and not in the denominator) → same command
- [ ] the **narrative** may mention both sides (it may keep the requirement side only — the
      payload is the contract) → same command
- [ ] the **api** carries the new fields: the report schema is **additive** and optional, and the
      api's job/result endpoints pass them through → `docker compose exec -T api pytest -q` → the
      new test in `apps/api/tests/test_jobs.py` passes
- [ ] the **web** shows it: the report page has a line for the resume side (*"N things in your
      resume are outside our catalogue of 350 skills — we can't score them"*) and one for the JD
      side (*"M requirements in this job description are outside our catalogue"*), and the score
      header states the denominator (*"scored 4 of the 5 requirements we could resolve"*) →
      `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all 0, and
      `cd apps/web && pnpm test` → the new tests pass
- [ ] the golden gate proves it **offline**: a golden pair whose resume mentions a skill outside
      the catalogue shows it as **unmapped** — never as a gap, never as excess →
      `docker compose exec -T ai pytest -q tests/golden` → passes with **no API key**
- [ ] the **baseline does not move**: every pair that existed before this task has the **same**
      score, band and counts as in `apps/ai/tests/golden/baseline.json` (adding a pair is fine;
      changing an existing pair's numbers is a regression) → same command
- [ ] the whole ai suite is green: `docker compose exec -T ai pytest -q` → all pass, no new skips
- [ ] `docker compose exec -T ai ruff check .` + `ruff format --check .` and
      `docker compose exec -T api ruff check .` + `ruff format --check .` → clean
- [ ] the **contract doc** is updated: `docs/API.md` shows the report payload's new fields, and
      `docs/DATA_MODEL.md` is unchanged (the `analyses.payload` column already holds JSON) →
      `git diff --stat` shows `docs/API.md` and no change to `docs/DATA_MODEL.md`
- [ ] the **live check**: a report built from a resume with a skill outside the catalogue shows
      the line and still shows its score → the manager runs one analysis on the dev stack

## Files you may touch

- `apps/ai/app/analysis/report.py` (the payload), `apps/ai/app/analysis/narrative.py`,
  `apps/ai/app/analysis/store.py` (the summary the api reads)
- `apps/ai/app/schemas/**` (a new payload schema if the payload needs one)
- `apps/ai/tests/analysis/**`, `apps/ai/tests/golden/**`
- `apps/api/app/schemas/**`, `apps/api/app/api/v1/jobs.py`, `apps/api/tests/**`
- `apps/web/src/lib/api/client.ts`, `apps/web/src/lib/report/**`,
  `apps/web/src/components/report/**`, `apps/web/src/lib/**/*.test.ts`
- `docs/API.md`

## Do not touch

- `apps/ai/app/matching/**` — the matcher is already right; it computes `unmapped` today.
- `apps/ai/app/scoring/**` — the score and the band do not change. The denominator is already
  correct; only the **wording** around it does.
- `apps/ai/app/catalog/**` — the catalogue's size is a product decision, not this task's.
- `apps/ai/app/analysis/plan.py`, `certs.py`, `seniority.py` — the plan, the certifications and
  the seniority read are done.
- `apps/web/src/components/previous-analyses.tsx` — the session's list is T-046's and it is done.
- The pinned dependency versions.

## Notes / gotchas

- **The new fields are additive and optional.** The web's `client.ts` types are hand-written (the
  generated `types.ts` predates the jobs endpoints entirely), so both sides change together or the
  page shows `undefined`.
- **The sentence must be exact and quiet.** No blame, no "your resume is bad": *"outside our
  catalogue"* is about **our** limit, not the user's. The catalogue has 350 skills and the user
  does not know its size — the page should say so once, plainly.
- **"Unmapped" is not "missing".** A requirement the catalogue does not know is **not** a gap the
  user has; it is a question we cannot answer. The report must never put it in the gap list.
- **Do not renumber the counts.** The score header's matched / gaps / extra are computed by the
  scorer; the new denominator line is **additional text**, not a change to them.
- **The payload is stored as JSON** in `analyses.payload` — the shape can change without a
  migration, but the api's schema and the web's types must change with it.
- The `unmapped` bucket is the one the matcher already calls *"a question, not a gap"* — the task
  is to make that question **visible**, not to re-litigate the bucket.

## Research notes

- **Found by the manager, 2026-11-16** (while diagnosing T-047): `MatchTable.unmapped` is filled
  for both sides and then dropped on the floor by the payload builder.
- The matcher's four buckets and their rules are in `apps/ai/app/matching/matcher.py` and
  `apps/ai/app/matching/canonicalise.py`; the score's denominator rule (only resolvable required
  requirements count) is in `apps/ai/app/scoring/`.
- The report page's tabs and the score header are in `apps/web/src/components/report/`.

## Work log

- 2026-11-16 manager s-2358: brief written from the finding (the `unmapped` bucket never reaches
  the payload).

## Report

## Blocker

## Manager diagnosis

## Manager review
