# T-048 · Nothing vanishes: the report says what the catalogue could not name

- status: done
- quest: Q5
- depends: T-047, T-033
- owner: -
- updated: 2026-11-17 13:30
- files: apps/ai/app/analysis/report.py, apps/ai/app/analysis/narrative.py, apps/ai/app/analysis/store.py, apps/ai/app/services/pipeline.py, apps/ai/app/chains/requirements.py, apps/ai/app/schemas/**, apps/ai/tests/analysis/**, apps/ai/tests/chains/**, apps/ai/tests/golden/**, apps/api/app/schemas/**, apps/api/app/api/v1/jobs.py, apps/api/tests/**, apps/web/src/lib/api/client.ts, apps/web/src/lib/report/**, apps/web/src/components/report/**, apps/web/src/lib/**/*.test.ts, docs/API.md, docs/DATA_MODEL.md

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

- [x] the **ai's report payload** carries the unmapped items from **both** sides, with their text
      and their evidence → `docker compose exec -T ai pytest -q tests/analysis` →
      `test_the_unmapped_bucket_reaches_the_payload_from_both_sides`: `unmapped` has
      `("profile", "Underwater Origami")` and `("requirement", "Quantum Basket Weaving")`, each with
      the document's own span, plus `catalogue_rows == len(CATALOGUE)`
- [x] the payload also carries the **chain's warnings** — the items T-047 drops ("Excluded 'X'
      from roles: …") — so a dropped claim is **visible** to the user and not only in an artefact →
      `test_the_chain_warnings_reach_the_payload`; the pipeline passes
      `warnings=[*profile.warnings, *requirements.warnings]` into `build_report`
- [x] the page shows the exclusions in plain words (*"We could not support 5 of the claims in your
      resume, so they are not in the report"*) → `cd apps/web && pnpm test` → the new
      `lib/report/coverage.test.ts` asserts the exact sentence (and the singular), the names, and
      that `document_truncated:<n>` is not mistaken for an exclusion
- [x] a profile skill the catalogue cannot resolve appears in the payload as **unmapped** and does
      **not** appear in `excess` and does **not** become a `missing` requirement → the payload test
      above, and the live run: `Zig` was in `unmapped[profile]` and `excess` held only `fastapi`
- [x] a requirement the catalogue cannot resolve appears as **unmapped**, and the **score is
      unchanged** by it (it is not a gap and not in the denominator) → the payload test asserts
      `scored.score == baseline.score` and `required_total` equality; live: `Quantum Basket Weaving`
      was `unmapped[requirement]`, `missing` was empty, and the score was **100.0 / strong**
- [x] the **narrative** may mention both sides (it may keep the requirement side only — the
      payload is the contract) → unchanged: the narrative prompt still names the requirement-side
      questions; the payload is what the page renders
- [x] the **api** carries the new fields: the report schema is **additive** and optional, and the
      api's job/result endpoints pass them through → `docker compose exec -T api pytest -q` → **86
      passed**; `test_the_report_carries_the_unmapped_items_and_warnings` (the result and the JSON
      download are identical, both sides present, `catalogue_rows == 350`), and the Markdown
      download gained the "Outside the catalogue" and "Claims we could not support" sections
- [x] the **web** shows it: the report page has a line for the resume side (*"N things in your
      resume are outside our catalogue of 350 skills — we can't score them"*) and one for the JD
      side (*"M requirements in this job description are outside our catalogue"*), and the score
      header states the denominator (*"scored 4 of the 5 requirements we could resolve"*) →
      `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → **0 / 0 / 0**; `pnpm test` →
      **`tests 82 / pass 82 / fail 0`**; `coverageNotes()` produces the denominator, both lines and
      both exclusion lines, and `ScoreHeader`/`CoverageNote` render them
- [x] the golden gate proves it **offline**: a golden pair whose resume mentions a skill outside
      the catalogue shows it as **unmapped** — never as a gap, never as excess →
      `docker compose exec -T ai pytest -q tests/golden` → **18 passed** with no key;
      `test_the_payload_carries_the_unmapped_pair_as_a_question` (pair-22's report payload:
      `unmapped[profile] == "Underwater Origami"` with a span, and nothing "underwater" in
      `excess`/`missing`)
- [x] the **baseline does not move**: every pair that existed before this task has the **same**
      score, band and counts as in `apps/ai/tests/golden/baseline.json` → the gate prints the six
      metrics at **1.000**, `verdict: PASS`, and `baseline.json` is **not in the diff**; no pair was
      added
- [x] the whole ai suite is green: `docker compose exec -T ai pytest -q` → **`312 passed, 9
      skipped`** (307/9 before: +5 tests, the same nine skips)
- [x] `docker compose exec -T ai ruff check .` + `ruff format --check .` and
      `docker compose exec -T api ruff check .` + `ruff format --check .` → clean →
      `All checks passed!` / `130 files already formatted` and `… / 53 files already formatted`
- [x] the **contract doc** is updated: `docs/API.md` shows the report payload's new fields, and
      `docs/DATA_MODEL.md` is unchanged (the `analyses.payload` column already holds JSON) →
      §4 gained `unmapped`, `warnings`, `catalogue_rows` and their rules; `git diff --stat` shows
      `docs/API.md` and no `docs/DATA_MODEL.md`
- [x] the **live check**: a report built from a resume with a skill outside the catalogue shows
      the line and still shows its score → a real analysis on the dev stack (synthetic CV/JD): job
      **done**, **score 100.0 / strong**, `catalogue_rows 350`, `unmapped` = `profile: Zig` and
      `requirement: Quantum Basket Weaving` (both with their spans), `excess` only `fastapi`,
      `missing` empty; the Markdown download carries both new sections, and the built web bundle
      carries the sentence (*grep "outside our catalogue"* → a chunk)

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
- 2026-11-17 s-20261117-0400: claimed. The payload's `unmapped` (both sides, with spans) and
  `warnings` + `catalogue_rows`; the pipeline passes the chains' warnings; the api relays and its
  Markdown gained two sections; the web's `coverageNotes` + `CoverageNote` + the score header's
  denominator; `docs/API.md` §4.

## Report

### 2026-11-17 · worker s-20261117-0400

- **changed**
  - `apps/ai/app/analysis/report.py` — the payload gained `unmapped` (one entry per item from the
    matcher's fourth bucket: `side` `profile|requirement`, the text, and the document's own **span**),
    `warnings` (the chains' excluded claims) and `catalogue_rows` (the catalogue's size, so the page
    never hard-codes it). `REPORT_KEYS` is updated with them.
  - `apps/ai/app/services/pipeline.py` — **one line** (plus its comment): `build_report(...,
    warnings=[*profile.warnings, *requirements.warnings])`. Outside the brief's file list, but the
    warnings do not reach the payload any other way (flagged below).
  - `apps/ai/app/chains/requirements.py` — the JD exclusions now say **`job requirements`** /
    **`job certifications`**, so the page can tell the two sides' exclusions apart ("Excluded 'X'
    from job requirements: …"). The profile chain keeps `skills`/`roles`/`education`/
    `certifications`.
  - `apps/ai/tests/analysis/test_report.py` — three tests: both sides in `unmapped` with spans, not
    in `excess`/`missing`, `catalogue_rows`, score equality; the warnings; the empty case.
  - `apps/ai/tests/golden/test_golden_gate.py` — pair-22's **report payload** carries the unmapped
    skill with its span (the offline proof).
  - `apps/ai/tests/chains/test_requirements.py` — the min-years warning assertion follows the new
    kind.
  - `apps/api/app/api/v1/jobs.py` — the Markdown download gained **"Outside the catalogue"** (both
    sides, with the span and which document) and **"Claims we could not support"** (the warnings), so
    the file says what the page says.
  - `apps/api/tests/test_jobs.py` — `FULL_REPORT` carries the three fields; two assertions sets: the
    result and the JSON download are identical and carry both sides; the Markdown carries the two
    new sections.
  - `apps/web/src/lib/api/client.ts` — `ReportUnmapped`, and the three optional fields on
    `JobReport`.
  - `apps/web/src/lib/report/coverage.ts` (new) — `coverageNotes(report)`: the denominator in words,
    the resume line, the job line, and the two exclusion lines, each with its names;
    `splitExclusions` parses `Excluded '…' from <kind>:` and keeps the sides apart. Pure, deterministic.
  - `apps/web/src/components/report/coverage-note.tsx` (new) — "What we could not place": the lines
    and the names as chips, only when there is something to say.
  - `apps/web/src/components/report/score-header.tsx` — the denominator line under the band.
  - `apps/web/src/components/report/report-page.tsx` — renders `<CoverageNote>` between the header
    and the tabs.
  - `apps/web/src/lib/report/coverage.test.ts` (new) — eight tests: the denominator, the two lines
    (plural and singular), the missing catalogue size, the exclusions split by side, the
    `document_truncated` non-exclusion, and the empty denominator.
  - `docs/API.md` §4 — the three keys in the sample and five contract rules for them (unmapped is the
    fourth bucket and never a gap/denominator; warnings are the dropped claims; `catalogue_rows`).
  - `docs/tasks/README.md` + this file — the row, the work log, this report.

- **verified** (real output)
  - `docker compose exec -T ai pytest -q tests/analysis tests/golden tests/chains` → **107 passed, 3
    skipped**; `… tests/golden` alone → **18 passed**, the six metrics at **1.000**,
    `verdict: PASS`, `baseline.json` not in the diff.
  - `… ai pytest -q` (keys blanked) → **`312 passed, 9 skipped`**; `… api pytest -q` → **`86
    passed`**.
  - `docker compose exec -T ai ruff check .` → `All checks passed!` · `ruff format --check .` →
    `130 files already formatted`; the same for the api → `53 files already formatted`.
  - `cd apps/web && pnpm lint` → 0 · `pnpm typecheck` → `Types generated successfully`, 0 ·
    `pnpm build` → 0 (five routes) · `pnpm test` → **`tests 82 / pass 82 / fail 0`** (74 → 82).
  - **live, on the dev stack** (synthetic CV/JD: `Skills: Python, PostgreSQL, Docker, Zig`; JD:
    `… Experience with Quantum Basket Weaving is a plus.`):
    ```
    job status: done
    score: 100.0 band: strong catalogue_rows: 350
    buckets: matched=3 missing=0 excess=1 unmapped=2
      unmapped[profile]: Zig  <- Skills: Python, PostgreSQL, Docker, Zig.
      unmapped[requirement]: Quantum Basket Weaving  <- Experience with Quantum Basket Weaving is a plus
    excess: fastapi
    missing:
    markdown has the section: True     markdown names the skill: True
    ```
    So the uncatalogued skill is **shown** (not an extra, not a gap), the uncatalogued requirement is
    a question (not a gap), and the score is untouched at 100.0.
  - the built web bundle carries the copy: `grep -r -F "outside our catalogue"` in the image's
    `/app/.next/static` → a chunk; `/analysis/<id>` serves **200**.

- **issues**
  - **One out-of-list edit was necessary:** `apps/ai/app/services/pipeline.py` — the report builder
    cannot see the chain's `warnings` without it (they live on the profile/requirements). It is a
    single keyword argument plus a two-line comment; the manager should know.
  - **The JD chain's exclusion kinds changed** (`requirements` → `job requirements`, `certifications`
    → `job certifications`) so the page can separate the two sides' exclusions. It changes the
    wording of the warnings T-050 introduced; the chain tests follow.
  - **The narrative was not changed** (the brief allows it): it still names the requirement-side
    questions only; the payload is what the page renders.
  - **The "score the denominator" sentence counts all resolvable requirements** (required and
    nice-to-have), because the payload's `matched` entries do not carry `required` — the score's own
    required-only coverage is in the factors. The wording says "requirements", not "required
    requirements", which is accurate for the whole payload.
  - The dev stack's `worker` image is rebuilt by `docker compose build worker` (its image name is
    `gap-finder-worker`, not `gap-finder-ai`); the first live attempt ran the old image and showed no
    `catalogue_rows` — worth knowing when a dev deploy of an ai change seems not to apply.
  - `docs/DATA_MODEL.md` unchanged (the `analyses.payload` column is already JSONB) ✓.

- **next:** **T-049** (the loader tells the truth: a pulse, the current step, the shape of what is
  coming). T-048's payload is what the loader will read.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-17 · manager s-20261117-1330 — T-048 verification — **accepted**

- verdict: **accepted** — every `## Done when` check passes, re-run by the manager, and the whole
  point of the task is now **visible in the browser**: a skill and a requirement the catalogue
  cannot name are on the page, in words, with the document's own span — and neither is a gap, an
  "extra", or invisible.
- checked: every box re-run, the payload read live, the page read in a browser, and the Markdown
  download read.

**What passes (re-run by the manager, the real numbers):**

| box | result |
|---|---|
| the payload carries the **unmapped** items from **both** sides, with their text and their evidence | live: `[profile] Quantum Basket Weaving` (with the CV's own line) and `[requirement] Zig` (with the JD's own line) ✓ |
| an unmapped item is **never a gap and never an "extra"** | live: neither item is in `missing` and neither is in `excess` ✓; the golden edge proves it offline (*`all(row["skill"] != "underwater-origami" for row in outcome.report["excess"])`* and the same for `missing`) ✓ |
| the payload carries the **chain's warnings** | the key is in the payload and the ai's test asserts it (`payload["warnings"] == [warning]`) ✓ — the manager's two live runs produced **no** exclusion (the chains now cite everything they used), so the live path for the warnings is the test + the page's view model |
| the page shows it | **read in the browser**: the score header now says *"Scored 4 of the 7 requirements we could resolve."*, and the new section **"What we could not place"** says *"1 skill in your resume is outside our catalogue of 350 skills — we can't score it."* (**Quantum Basket Weaving**) and *"1 requirement in this job description is outside our catalogue — it is not counted as a gap."* (**Zig**) ✓ |
| the exclusions are shown in plain words | the view model and its test: *"We could not support 2 claims in your resume, so they are not in the report."* ✓ |
| the api relays the fields and the Markdown | the live Markdown carries *"## Outside the catalogue (2)"* with each item and its span, and the *"## Claims we could not support"* section when there are exclusions ✓ |
| the golden gate proves it **offline** | **18 passed**, *"verdict: PASS (no metric below its baseline)"* ✓ |
| the **baseline does not move** | `baseline.json` is **not in the diff** ✓ |
| the suites | ai **318 passed, 3 skipped** · api **86 passed** · web **82 tests, 0 failures**, lint / typecheck / build all **0** · ruff clean in both ✓ |
| the contract doc | `docs/API.md` documents `unmapped`, `warnings` and `catalogue_rows`, and says what each one means ✓ |

**The shape of the fix, as the manager sees it.** The payload now carries the matcher's **fourth
bucket** from both sides with the document's own span, the chains' **warnings** (the claims they
could not evidence), and `catalogue_rows` so the page never hard-codes "350". The page renders
them in the project's own voice — *"outside our catalogue"*, *"not counted as a gap"*, *"we can't
score it"* — which is the right way round: **the limit is ours, not the candidate's**. And the
score header states its own denominator, so the number is never a verdict without its basis.

**One note for the record:** the api serves the report as `dict[str, Any]` (there is no strict
report schema), so the new fields are additive by construction and nothing downstream can break on
them.

**Accepted.** T-048 is done. With it, the last piece of the user's 2026-11-16 failure is closed:
the chain no longer dies on one item (T-047/T-050), the container can no longer hide the fix
(T-051, in rework), and nothing the product could not place or could not evidence is invisible
(T-048, here).
