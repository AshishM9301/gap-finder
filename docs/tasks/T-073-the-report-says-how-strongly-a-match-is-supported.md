# T-073 · The report says how strongly a match is supported

- status: done
- quest: Q6
- depends: T-066
- owner: s-20261126-1445
- updated: 2026-11-26 16:00
- files: apps/web/src/lib/api/client.ts, apps/web/src/lib/report/view.ts, apps/web/src/lib/report/view.test.ts, apps/web/src/lib/report/coverage.ts, apps/web/src/components/report/score-header.tsx, apps/web/src/components/report/coverage-note.tsx, apps/web/src/components/report/report-tabs.tsx, apps/web/src/lib/report/structure.test.ts, docs/API.md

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

### 2026-11-26 · worker s-20261126-1445 — R1 rework (the reason reaches the user)
- changed: `apps/web/src/lib/report/coverage.ts` — `splitExclusions` now keeps the chain's own
  reason after the colon, a plain trigger gloss via the shared `triggerHint`, and a `denied` flag;
  denials are grouped into new `resumeDenials` / `jobDenials` lines with per-claim `reasons`, while
  genuinely unsupported claims keep the old "could not support" wording.
  `apps/web/src/lib/report/view.ts` — the unreachable `excluded` list is **gone**; a negated
  judgement is still skipped (never presented as a match), and `triggerHint` is exported for the
  coverage view. `apps/web/src/components/report/coverage-note.tsx` — renders the denial lines and
  the chain's reason per claim. Tests updated/added in `view.test.ts` and `structure.test.ts`.
  Nothing in the api changed: the accepted Markdown section stays as it was.
- verified:
  - `cd apps/web && pnpm test` → `tests 123`, `pass 123`, `fail 0` (two new R1 tests).
  - `cd apps/web && pnpm lint` → exit 0, no output.
  - `cd apps/web && pnpm typecheck` → `✓ Types generated successfully`, exit 0.
  - `cd apps/web && pnpm build` → `✓ Compiled successfully`, exit 0.
  - `docker compose exec -T api pytest -q` → `89 passed in 15.74s`.
  - `./scripts/check-drift.ps1` → `no drift: every service runs the repository's code.`
  - the manager's exact warning, probed against `coverageNotes` (real output):
    ```
    denial line:  Your own words rule out 1 claim in your resume — we did not count it as a match.
    denial why:   the sentence around it denies it (negation) — never used
    could-not-support line: (none)
    ```
    and with a denial + a genuine miss together:
    ```
    denials: Your own words rule out 2 claims in your resume — we did not count them as matches.
      the sentence around it denies it (negation) — never used
      the sentence around it denies it (employer) — my employer
    unsupported: We could not support 1 claim in your resume, so it is not in the report.
    ```
- issues: `apps/web/src/lib/report/coverage.ts` is **not** in the task's `files:` list, but R1 fix
  item 1 explicitly names `splitExclusions` as the place that throws the reason away, so it was
  necessary; the manager should add it to the list. `apps/web/src/lib/report/coverage.test.ts` was
  left untouched — its existing assertions still pass unchanged — and the new R1 tests live in
  the in-scope `view.test.ts`. The first test run failed (the chain's reason ends in a period, so
  the trigger regex missed it); both the regex and the worker's expectation were corrected, and
  the reason is now kept verbatim with the gloss appended.
- next: the same as before — T-074 or T-080, whichever the manager releases.

## Blocker

## Manager diagnosis

## Manager review

### 2026-11-26 · manager s-20261126-1600 — rework R1 verified; **accepted**

**Every box was re-run by the manager**, on the worker's commit:

- [x] `cd apps/web && pnpm test` → **`tests 123 / pass 123 / fail 0`** ✓ (two new R1 tests ✓)
- [x] `pnpm lint` → **exit 0** ✓; `pnpm typecheck` → **exit 0** ✓; `pnpm build` → **exit 0** ✓
- [x] `docker compose exec -T api pytest -q` → **`89 passed in 15.45s`** ✓ (nothing in the api
      changed ✓ — the accepted Markdown section stays ✓)
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓
- [x] **a negated claim is named *with its reason*** ✓ — the manager's own probe, against the
      **chains' own** warning lines (read out of `apps/ai/app/chains/support.py`:
      `exclusion_warning`, `judgement_warning`, `coverage_warning`):
      ```
      the split:
        { label: 'Terraform', reason: 'the sentence around it denies it (negation).',
          hint: 'never used', denied: true }
        { label: 'Kubernetes', reason: 'it sits in an ambiguous sentence (employer) the judgement did
          not resolve.', hint: null, denied: false }
        { label: 'Rust', reason: 'its claim is not supported by the quote it cited.', denied: false }
      the denials (resume):
        "Your own words rule out 1 claim in your resume — we did not count it as a match."
        reasons: ["the sentence around it denies it (negation) — never used"]
      the exclusions (resume):
        "We could not support 2 claims in your resume, so they are not in the report."
      a report with no exclusions: both notes are null
      ```
      ✓ the chain's **own** reason is kept and shown ✓, with the trigger glossed (*"never used"* ✓);
      ✓ a **denied** claim gets its **own** line and is **not** called "could not support" ✓ (the
      old wording stays only for the genuinely unsupported ones ✓); ✓ nothing is rendered when there
      is nothing to say ✓.
- [x] the dead `excluded` list is **gone** ✓ — the view model no longer carries a list nothing
      renders and the payload never fills ✓, and `triggerHint` is now **shared** with the coverage
      view ✓ (one mapping, not two ✓).
- [x] **nothing else moved** ✓ — the manager re-ran the earlier probe: the judged rows ✓, the
      *evidenced*/*mentioned* wording ✓, the document's span ✓, the only-mentioned count ✓, and a
      report with no judgements still renders exactly as today ✓.

**The brief's file list was the manager's defect again** (the fourth time) — `apps/web/src/lib/
report/coverage.ts` is where `splitExclusions` lives ✓, and the rework item named it ✓, but the
brief's `files:` did not ✓. The worker flagged it ✓ and the list is amended below ✓.

**Accepted.** The report now says **how strongly** each match is supported ✓ and **why** a claim is
not in it ✓ — in the chain's own words ✓, with a denied claim never described as one we "could not
support" ✓.

### 2026-11-26 · manager s-20261126-1530 — the judged rows are right; the **reason** never reaches the user → rework (R1)

**Every Done-when box was re-run by the manager**, on the worker's commit:

- [x] `cd apps/web && pnpm test` → **`tests 121 / pass 121 / fail 0`** ✓
- [x] `pnpm lint` → **exit 0** ✓; `pnpm typecheck` → **exit 0** ✓; `pnpm build` → **exit 0** ✓
- [x] `docker compose exec -T api pytest -q` → **`89 passed in 18.81s`** ✓
- [x] `scripts/check-drift.ps1` → `no drift: every service runs the repository's code` ✓ (the worker
      rebuilt and recreated the api ✓ — the T-051 trap, avoided ✓)
- [x] the web's **type** carries the key ✓ and the view model turns it into something the page can
      show ✓ — the manager's own probe, against the payload's **real** judgement shape (read out of
      `apps/ai/app/analysis/report.py::_judgement_entries`):
      ```
      kubernetes: evidenced -> "Evidenced - your document describes using it."  (employer / my employer)
        span: "ran Kubernetes clusters"
      python:    mentioned -> "Mentioned - your document only names it; this does not prove you used it."
        the only-mentioned count: 1
      ```
- [x] a **judged** match says how strongly it is supported ✓ — *evidenced* and *mentioned* are two
      different sentences ✓, and a "mentioned" match does not read like a proven one ✓
- [x] a **negated** claim is not presented as a match ✓ — the manager's probe: the matched rows are
      `kubernetes, python` — the negated `terraform` is **not** among them ✓
- [x] the page shows the **document's own span** for a judged match ✓ — *"Your document says
      "ran Kubernetes clusters" (my employer)"* ✓
- [x] a report with **no** judgements renders exactly as today ✓ — 0 rows, 0 excluded, 0 count, the
      matched rows unchanged ✓
- [x] the count of judged-and-only-mentioned skills is visible where the score is stated ✓ — *"1
      matched skill was only mentioned in your document — not shown to be used."* ✓, and nothing is
      rendered when the count is 0 ✓
- [x] the **Markdown download** carries the judgement ✓ — the manager's own read of the api's builder:
      ```
      ## How strongly matches are supported

      - **kubernetes** — Evidenced: your document says "ran Kubernetes clusters" (employer)
      ```
      and a negated claim stays named **once** under *"Claims we could not support"* ✓
- [ ] **a negated claim is named *with its reason* — on the page** ✗

**The one box that fails, and why.** The **view model** carries the reason ✓ (the manager's probe:
*"the sentence around it denies it (negation)"* with the hint *"never used"* ✓) — but **nothing
renders that list** ✗ (`judgementView(report).excluded` is used by no component ✓), and it is
**unreachable anyway** ✗: the payload's `judgements` is built from the **matched** rows ✓, and the
ai **drops** a negated claim from the profile before it can match ✓ (`chains/profile.py`: a
`negated` verdict drops the item and names it in the warnings ✓). So the reason a claim was denied
lives in exactly one place — the payload's `warnings` ✓:

```
Excluded 'Terraform' from skills: the sentence around it denies it (negation).
```

and the **page drops it** ✗ (`splitExclusions` keeps the label ✗ and throws the reason away ✗).
The user therefore reads *"We could not support 1 claim in your resume, so it is not in the report"*
— which is **false** for a claim the document **refuted** ✓ ("never used Terraform" ✓). That is the
class this product exists to avoid: the page says a thing it does not know ✗.

### Rework (R1) — the fix list, and nothing else changes

1. **The page must say why a claim is not in the report.** The reason is in the payload's `warnings`
   ✓ — the chain's own line ✓ — so the web must **keep** it ✓ (`splitExclusions` currently throws it
   away ✓) and **show** it ✓ (per claim ✓), with the trigger glossed as the brief asked ✓ (*"never
   used"*, *"my employer"*, a title word ✓ — the view model's `TRIGGER_HINTS` already knows them ✓).
2. **The blanket sentence must not misdescribe a denied claim** ✗ — *"we could not support N
   claims"* ✗ is false for a claim the document **refutes** ✓. Either the claims are grouped by
   reason ✓ or the sentence names the reasons ✓ — the user's takeaway must be *"your document says
   you never used Terraform"*, not *"we could not support it"*.
3. **The unreachable list must go or be reached** ✗ — `judgementView(...).excluded` is dead code ✗
   (the payload never carries a negated judgement ✓). The page must read the reason from the
   **warnings** ✓ (the reachable source ✓), and the dead list must either be wired or removed ✗ —
   not left to rot ✓.
4. Re-run every box above. The judged rows ✓, the *evidenced*/*mentioned* wording ✓, the count
   beside the score ✓, the document's span ✓, the clean case ✓ and the Markdown ✓ all stay as they
   are ✓.

**Nothing else in the task changes**: the type move ✓, the `judgements` on `JobReport` ✓, the
"mentioned" wording ✓, the score header's count ✓ and the Markdown's section ✓ are accepted as they
stand ✓.
