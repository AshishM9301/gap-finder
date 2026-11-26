# T-073 · The report says how strongly a match is supported

- status: review
- quest: Q6
- depends: T-066
- owner: s-20261126-1430
- updated: 2026-11-26
- files: apps/web/src/lib/api/client.ts, apps/web/src/lib/report/view.ts, apps/web/src/lib/report/view.test.ts, apps/web/src/components/report/score-header.tsx, apps/web/src/components/report/coverage-note.tsx, apps/web/src/components/report/report-tabs.tsx, apps/web/src/lib/report/structure.test.ts, docs/API.md

## Goal

A matched skill is not the same thing as an **evidenced** one. The chain now judges the spans a
rule cannot read, and the report has to say what it found: *"I have used Kubernetes"* and *"I
attended a Kubernetes meetup"* are both "matched", and the reader must be able to tell them apart.

## Context you need

- **The payload already carries it.** `apps/ai/app/analysis/report.py` adds a top-level
  **`judgements`** key (T-066): a list of `{skill, strength, trigger, doc_evidence}`, where
  `strength` is `evidenced` / `mentioned` / `negated`, `trigger` is the rule that made the span
  ambiguous (`negation`, `employer`, `title`) and `doc_evidence` is the document's own span. A
  **negated** claim is **excluded** (it is not in `matched`) and **named** in `warnings`. Only the
  **judged** rows appear — a row without a judgement is an ordinary match.
- `docs/API.md` §4 documents the key (the manager added it on 2026-11-22).
- **The web's types do not know it yet**: `apps/web/src/lib/api/client.ts` has no `judgements`
  field, so the page cannot render it yet. That is this task's first job.
- The page's home for it: the **score header** (it already states the denominator — *"Scored 4 of
  the 7 requirements we could resolve"*) and the **"What we could not place"** section (which today
  carries the catalogue's unmapped items and the chains' exclusions).
- The report's voice is already set: the limit is **ours** when it is ours (*"outside our
  catalogue"*), and the user's own wording is quoted when it is theirs.
- The web's tests are `node --test` over the pure view models; the markup is asserted by a
  source-order test (`structure.test.ts`).

## Done when

- [ ] the web's **type** carries the new key, and the view model turns it into something the page can
      show → `cd apps/web && pnpm test` → the new test passes
- [ ] a **judged** match says how strongly it is supported: the page distinguishes **evidenced** from
      **mentioned** (a "mentioned" match must not read like a proven one) → same command
- [ ] a **negated** claim is not presented as a match at all — it is excluded from the judged list
      and it is **named** with its reason (the trigger: *"never used"*, *"my employer"*, a title
      word) — the same reason the payload's `warnings` carries → same command
- [ ] the page shows the **document's own span** for a judged match, so the reader can check the
      verdict themselves → same command
- [ ] a report with **no** judgements renders exactly as it does today (no empty section, no reserved
      space) → same command
- [ ] the count of judged-and-only-mentioned skills is visible where the score is stated (a reader
      must not see "4 matched" and assume four proven skills) → same command
- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all **0**
- [ ] `cd apps/web && pnpm test` → all pass, and the count is printed in the report
- [ ] the **Markdown download** carries the judgement too (the api's `_to_markdown`), so the two
      surfaces cannot drift → `docker compose exec -T api pytest -q` → the test passes

## Files you may touch

- `apps/web/src/lib/api/client.ts`
- `apps/web/src/lib/report/view.ts`, `apps/web/src/lib/report/view.test.ts`
- `apps/web/src/components/report/score-header.tsx`, `coverage-note.tsx`, `report-tabs.tsx`
- `apps/web/src/lib/report/structure.test.ts`
- `apps/api/app/api/v1/jobs.py` (only the Markdown copy) and `apps/api/tests/**`
- `docs/API.md` (only if the wording needs it)

## Do not touch

- `apps/ai/**` — the chain, the triage and the payload are T-066's and they are done.
- `apps/web/src/lib/api/client.ts`'s other types — only **add** the new key; nothing else changes.
- The pinned dependency versions.

## Notes / gotchas

- **A "mentioned" skill is not a proven skill.** The score does not change (the gap table counts
  `matched` and `missing`); what changes is the **reading** of the number. Do not touch the score.
- **Do not invent a fourth verdict.** `evidenced`, `mentioned` and `negated` are the model's
  words; the page may say them in its own voice but must not add a meaning of its own.
- **The judgement is evidence, not decoration.** The page should show the **document's own span**
  beside the verdict — the whole point of the design is that a reader can check it.
- **The negated claim is already named** in `warnings`; the page's job is to not present it as a
  match, not to name it twice.
- No new dependency: this is a view model and a component.

## Research notes

- **Found by the manager, 2026-11-22** (verifying T-066): the payload carries `judgements` and
  `docs/API.md` §4 documents it (the manager added the paragraph), but **no task renders it** —
  the web's `JobReport` type has no such field. The worker's own report flagged both gaps.
- The chain's own live behaviour on a CV that says *"I have never used Kubernetes"*: the extraction
  model did **not** list Kubernetes at all, so nothing was judged and nothing was warned about —
  the triage is the net for when a model (or the deterministic scan) does list a denied skill. The
  scan (T-064) *would* find it, which is why the triage matters for the scan path.
- The judgement prompt is tiny: the manager measured **109 characters** of items for a
  **34 478-character** document, and the document is nowhere in it.

## Work log

- 2026-11-22 manager s-1200: brief written from the T-066 verification (the payload has the
  judgements; nothing shows them).
- 2026-11-26 s-20261126-1430: claimed; reverted out-of-scope broken web files at the user's
  direction (they would have failed lint/typecheck/build); implemented the type, view model, score
  header, matched list and Markdown copy; all checks pass.

## Report

### 2026-11-26 · worker s-20261126-1430
- changed: `apps/web/src/lib/api/client.ts` — moved the stray `judgements` key off `JobSummary`
  onto `JobReport` and added the `ReportJudgement` type (only an addition; no other type touched).
  `apps/web/src/lib/report/view.ts` — `judgementView()` turns the payload's verdicts into
  evidenced/mentioned rows (each with a plain support sentence, the trigger's hint and the
  document's own span), separates negated claims with the warning's own reason, and counts the
  only-mentioned matches; `matchedRows()` also refuses to present a denied skill as a match.
  `apps/web/src/components/report/score-header.tsx` — states the only-mentioned count beside the
  score, rendering nothing when there are no judgements.
  `apps/web/src/components/report/report-tabs.tsx` — the "Already matched" rows show the verdict
  sentence and the document's own span for a judged match, nothing for an ordinary one.
  `apps/api/app/api/v1/jobs.py` — `_to_markdown` adds "How strongly matches are supported" with
  the verdict and span; a negated claim stays named once in "Claims we could not support".
  Tests added in `apps/web/src/lib/report/view.test.ts`,
  `apps/web/src/lib/report/structure.test.ts` and `apps/api/tests/test_jobs.py`.
- verified:
  - `cd apps/web && pnpm test` → `tests 121`, `pass 121`, `fail 0` (three new judgement tests plus
    two source-order structure tests).
  - `cd apps/web && pnpm lint` → exit 0, no output.
  - `cd apps/web && pnpm typecheck` → `✓ Types generated successfully`, exit 0.
  - `cd apps/web && pnpm build` → `✓ Compiled successfully`, routes `/`, `/analysis/[jobId]`,
    `/ops`, `/status`, exit 0.
  - `docker compose build api` + `docker compose up -d --force-recreate api` → rebuilt and
    recreated (the api bakes code into its image; the T-051 trap).
  - `docker compose exec -T api pytest -q` → `89 passed in 17.90s`.
  - `./scripts/check-drift.ps1` → `api … MATCH`, `ai … MATCH`, `worker … MATCH`,
    `no drift: every service runs the repository's code.`
- issues: none. `docs/API.md` already documented `judgements` in §4 (T-066), so the "only if the
  wording needs it" allowance was not used. Before the checks, the working tree carried broken
  out-of-scope web files (`layout.tsx`, `ops/page.tsx`, `analysis/diagnostics.tsx`,
  `report/report.tsx`) that failed build and violated the ESLint fetch ban; the user directed that
  they be reverted/removed, and that was done — no in-scope file was overwritten with them.
- next: T-074 (a requirement listed twice must not be counted twice), or T-080 (the report must not
  claim a seniority it did not read) — whichever the manager releases.

## Blocker

## Manager diagnosis

## Manager review
