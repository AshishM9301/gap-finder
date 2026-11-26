# T-072 · The page must say what was not read

- status: done
- quest: Q6
- depends: T-063
- owner: s-20261126-1007
- updated: 2026-11-26 11:15
- files: apps/web/src/lib/report/coverage.ts, apps/web/src/lib/report/coverage.test.ts, apps/web/src/components/report/coverage-note.tsx, apps/web/src/components/report/report-page.tsx, apps/web/src/lib/report/structure.test.ts

## Goal

When the analysis did not read the whole document, **the page says so**. Today the chain, the
payload and the Markdown download all name what was dropped — and the **browser**, which is where
most people read the report, drops the warning on the floor.

## Context you need

- **The chain already does the work** (T-063). `apps/ai/app/chains/support.py::ReadWindow.warnings()`
  produces two kinds of line:
  - `document_truncated:<chars>` — how much was not read (the shape `docs/API.md` §4 documents);
  - `document_unread:…` — **what kind** of thing was dropped: *"the end of the section 'Skills' in
    your resume was not read"*, *"1 whole section of your resume was not read (CERTIFICATIONS)"*.
  They travel in `report.warnings` (T-048 put them in the payload) and the api's Markdown download
  prints them under *"Claims we could not support"* ✓.
- **The page keeps only the exclusions.** `apps/web/src/lib/report/coverage.ts::splitExclusions()`
  matches `/^Excluded '(.+)' from ([^:]+):/` and **drops everything else** — so the truncation
  warnings never reach the page. The web's own test documents it: the fixture carries
  `"document_truncated:120"` and the count stays *2* (`apps/web/src/lib/report/coverage.test.ts`).
- The page's home for this is the existing **"What we could not place"** section
  (`apps/web/src/components/report/coverage-note.tsx`) — but that section is about the *catalogue*
  and the *exclusions*. A dropped tail is a **different** thing and deserves its own line, in the
  same voice: *"the end of the section 'Skills' in your resume was not read"*.
- The user's document is **never** in the page: the warnings are fixed sentences with a section
  label in them. Nothing to redact.
- The web's tests are `node --test` over the pure view models (`apps/web/package.json`): the
  behaviour goes in `coverage.ts` and the markup in a source-order test (`structure.test.ts`).

## Done when

- [x] the view model surfaces the **unread** warnings separately from the exclusions, with a plain
      sentence and the **kind** named →
      `cd apps/web && pnpm test` → the new test passes: a report whose `warnings` carry
      `document_truncated:1200` and `document_unread:the end of the section 'Skills' in your resume
      was not read` produces a note that says **how much** and **what**, and the *exclusion* count
      is unchanged (the two are not mixed)
- [x] a report with **no** unread warning produces **no** such note (the common case stays clean) →
      same command
- [x] the note says which **document** it is about — the resume or the job description (the chains
      use `document="the job description"` for the JD side) → same command
- [x] the **page renders it** under the report — a source-order test asserts the component renders
      the unread note and that it is **not** inside the exclusions list → same command
- [x] the **Markdown** download already carries it (the api's `_to_markdown`) — assert it, so the
      two surfaces cannot drift → `docker compose exec -T api pytest -q` → the test passes
- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all **0**
- [x] `cd apps/web && pnpm test` → all pass, and the count is printed in the report

## Files you may touch

- `apps/web/src/lib/report/coverage.ts`, `apps/web/src/lib/report/coverage.test.ts`
- `apps/web/src/components/report/coverage-note.tsx`, `apps/web/src/components/report/report-page.tsx`
- `apps/web/src/lib/report/structure.test.ts`
- `apps/api/tests/**` (only to assert the Markdown already carries it)

## Do not touch

- `apps/ai/**` — the chain, the window and the warnings are T-063's and they are done.
- `apps/api/app/**` — the payload and the Markdown are correct.
- `apps/web/src/lib/api/client.ts` — `JobReport.warnings` already carries the lines.
- The pinned dependency versions.

## Notes / gotchas

- **Do not fold the truncation into the exclusion count.** "We could not support 2 claims" and
  "we did not read the end of your skills section" are different facts; mixing them would make the
  first sentence lie.
- **The sentences are the chain's.** Do not re-word them in the page — the payload's `warnings` are
  the contract (`docs/API.md` §4); the page's job is to *show* them, not to translate them.
- **Keep the `aria-live` politeness of the existing note** and the section's quiet voice: this is a
  limitation of the analysis, stated once, not an alarm.
- A document under the budget raises no warning, so this note is **absent** in the common case — the
  page must not reserve space for it.

## Research notes

- **Found by the manager, 2026-11-19** (verifying T-063): the chain, the payload and the Markdown
  download all carry the `document_unread:` lines; `apps/web/src/lib/report/coverage.ts` keeps only
  the `Excluded '…' from …` ones, so the browser is the one surface that stays silent. It is not a
  regression — the page never rendered `document_truncated` either — and it is rare now that the
  budget is 48 000 characters — but "no more **silent** truncation" is only true once the page says
  it.
- The web's own test already carries a `document_truncated:120` fixture and asserts the count is
  unchanged (`coverage.test.ts`), so the gap is **documented in the code** — this task closes it.

## Work log

- 2026-11-19 manager s-0900: brief written from the T-063 verification.
- 2026-11-26 s-1007: claimed after the drift check; added `unreadNotes` to the pure view model, a
  quiet own section in `CoverageNote`, source-order guards, and an api Markdown assertion. Rebuilt
  the api image before running its suite (the source is baked into the image).

## Report

### 2026-11-26 · worker s-20261126-1007

- changed:
  - `apps/web/src/lib/report/coverage.ts` — `UnreadNote` and `unreadNotes()` parse the chain's
    `document_truncated:<n>` / `document_unread:…` warnings into plain sentences, grouped per
    document, with the chain's own words kept verbatim; `coverageNotes()` carries them in `unread`
    and never folds them into the exclusion counts.
  - `apps/web/src/components/report/coverage-note.tsx` — a separate, quiet "What we did not read"
    section with `aria-live="polite"`, rendered **outside** the exclusions `<ul>`; no note reserves
    space in the common case.
  - `apps/web/src/lib/report/coverage.test.ts` / `structure.test.ts` — the amount, the kind, the
    document, the unchanged exclusion count, the common clean case, and the render order.
  - `apps/api/tests/test_jobs.py` — asserts the Markdown download still prints both warning kinds
    under *"Claims we could not support"* (the api app was not touched).
- verified:
  - `cd apps/web && pnpm test` → `tests 116 / pass 116 / fail 0`.
  - `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all exit 0; `✓ Compiled
    successfully`, `Finished TypeScript`, 5 static pages.
  - `docker compose build api && docker compose up -d --force-recreate api` then `docker compose
    exec -T api pytest -q` → `88 passed in 17.18s`.
  - `./scripts/check-drift.ps1` → `no drift: every service runs the repository's code` (run both
    before and after the rebuild — the T-051 trap).
- issues: none.
- next: T-073 (show the judgement strength) or T-074 (a requirement listed twice) — both ready.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-26 · manager s-20261126-1115 — verified; **accepted** (one pre-existing wart filed)

**Every Done-when box was re-run by the manager**, on the worker's commit:

- [x] `cd apps/web && pnpm test` → **`tests 116 / pass 116 / fail 0`** ✓
- [x] `cd apps/web && pnpm lint` → **exit 0** ✓; `pnpm typecheck` → **exit 0** ✓; `pnpm build` →
      **exit 0** (5 static pages) ✓
- [x] `docker compose exec -T api pytest -q` → **`88 passed in 15.26s`** ✓ (the new test asserts the
      Markdown still carries both warning kinds ✓)
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓ (the worker
      rebuilt the api and re-ran the check before and after ✓ — the T-051 trap, avoided this time ✓)

**The manager's own probe — the page's parser against the chain's *own* sentences** (read out of
`apps/ai/app/chains/support.py::ReadWindow.warnings`, not the worker's fixtures):

```
the resume's cut
   We did not read 1200 characters of your resume: the end of the section 'Skills' in your resume was not read
   doc: your resume
the job description's cut
   We did not read 800 characters of the job description: 1 whole section of the job description was not read (REQUIREMENTS)
   doc: the job description
both documents cut  -> two notes, one per document (not folded together)
the common case     -> 0 notes
an amount with no kind -> "We did not read 42 characters of the document."
the exclusions      -> still counted on their own (1 resume, 1 job); the unread notes are a separate list
```

✓ the view model surfaces them **separately** ✓, with a plain sentence and the **kind** named ✓; the
chain's own sentence is quoted **verbatim** (the page does not paraphrase it — the payload's
`warnings` are the contract, `docs/API.md` §4) ✓; the note says **which document** ✓; and the
exclusions are **not** folded in ✓ — *"We could not support 1 claim in this resume"* and *"We did not
read 1200 characters of your resume"* are two different facts ✓.

- [x] the page renders it **under the report** ✓ — the source-order test asserts it sits between the
      score header and the tabs ✓, that it is **not** inside the exclusions list ✓, and that a
      document read in full reserves **no space** for it ✓ (`lines.length === 0 && unread.length === 0`
      ✓).

**One pre-existing wart, filed rather than fixed here** — the **download** (the api's Markdown)
carries the same fact ✓ but in the raw machine shape under the heading *"Claims we could not
support"* ✓ — which is the wrong heading for a cut document and is not a plain sentence. The
manager's own read of the api's builder:

```
## Claims we could not support

- Excluded 'Amazon Web Services' from skills: the catalogue could not name it
- document_truncated:1200
- document_unread:the end of the section 'Skills' in your resume was not read
```

It is **not silent** ✓ (the brief's box ✓) and it is **pre-existing** ✓ — but the brief's own "Do
not touch `apps/api/app/**` — the Markdown is correct" was the **manager's** ruling, and it was made
without reading the builder ✗. It is now a **backlog line**, not a rework of this task: the page's
separation is this task's work ✓, and the download's shape is the api's ✗.

**Accepted.** The page says what the analysis did not read, in its own quiet voice, and says which
document it was — and it is not silent in the common case ✓.
