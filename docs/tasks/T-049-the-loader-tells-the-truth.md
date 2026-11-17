# T-049 · The loader tells the truth (and keeps moving)

- status: done
- quest: Q5
- depends: T-040
- owner: -
- updated: 2026-11-17 15:00
- files: apps/web/src/components/report/report-page.tsx, apps/web/src/components/report/progress.tsx, apps/web/src/components/report/skeleton.tsx, apps/web/src/lib/report/view.ts, apps/web/src/lib/report/progress.ts, apps/web/src/lib/report/view.test.ts, apps/web/src/lib/report/progress.test.ts, apps/web/src/lib/report/structure.test.ts, apps/web/src/components/previous-analyses.tsx, apps/web/src/lib/api/client.ts

## Goal

While an analysis runs, the page answers three questions **continuously**: *is it alive?*, *what
is it doing right now?* and *how much is left?* — without the user having to guess and without the
page jumping. The bar breathes instead of teleporting, the running step is unmistakable, the shape
of the report that is coming is already on screen, and a failure arrives **in the same frame** with
the trail intact.

## Context you need

- **What the page does today** (`apps/web/src/components/report/report-page.tsx`, the `Progress`
  component at line 53):
  - a **native `<progress value={percent}>`** — the browser's own bar: hard-edged, no motion, and
    it **jumps** between the few discrete values the worker publishes (35 % → 70 % → 100 %);
  - the step list is a **flat log**: every line looks the same (`parsed-text — Reading the
    document.`), so nothing says which step is happening **now**;
  - *"Waiting for the worker…"* while there are no events;
  - when the report lands, the loader card is **replaced** by the report → the content jumps.
- **The long pole is the model call**: one extraction takes 60-120 s, so the bar can sit still for
  two minutes. A still bar reads as a hang — that is the "bad loader" feeling.
- **The data is already there**: `ProgressState.steps[]` carries `{seq, step, status, message}`
  (`apps/web/src/lib/report/view.ts`), and `applyEvent` folds the SSE events. The **last** event
  is the current step while the job is not finished. There is **no timestamp** — the web must
  stamp the arrival time itself (a local clock; the clock must be injectable so a test can drive
  it).
- **The report's shape is known**: the score header (`score-header.tsx`) plus the four tabs
  (`report-tabs.tsx`: Gaps / Learning plan / Certifications / Resume tips & Fit).
- **The failure state** (`report-page.tsx`, the `problem` branch) replaces everything with
  *"Something went wrong — This analysis could not be loaded."* plus a *"Start again"* link, and
  the step log is thrown away.
- The web's tests are `node --test` over **pure view models** (`apps/web/package.json`: `"test":
  "node --test \"src/lib/**/*.test.ts\""`) — no DOM renderer, no jsdom. The behaviour goes in the
  view model; the markup is asserted by a **source-order test** (the `structure.test.ts` style
  already in the repo).
- The repo's accessibility bar: a decorative pulse must respect `prefers-reduced-motion`, and the
  state must be in **text** for a screen reader.

## Done when

- [x] the **progress view model** names the **current** step (the last event while the job is not
      finished) and marks the **finished** ones → `cd apps/web && pnpm test` → **`tests 100 / pass
      100 / fail 0`**; `progress.test.ts`: one row per stage (`started` + `ok` collapse, the latest
      message wins), the last row is current only while the job runs, a finished job has no current
      row, and a failed stage is marked failed
- [x] the view model knows **how long ago** the last event arrived (an injected clock, no
      `Date.now()` inside the model) and produces a **fixed sentence** when nothing has arrived for
      a while (*"Still working on extract_profile — this step takes a while."*) → same command:
      `progressView(state, { now })` with `STALLED_AFTER_MS = 20 000`; a fresh event says "Working
      on extracting your experience…", a 20 s-old one says the stalled sentence, and `formatAgo`
      renders "just now / 12s ago / 2m 5s ago"
- [x] the view model exposes a **step count** (*"step 3 of 6"*) next to the percent, because the
      percent is not time and the two jumps (35 → 70 → 100) are not progress the user can read →
      same command: `stepLabel` is `step N of 6` from `ANALYSIS_STAGES` (the pipeline's own stages),
      clamped, and a finished run reads `step 6 of 6`
- [x] the **report page** renders the current step with a **pulse** (a soft, slow breath — not a
      spinner), the finished steps quietly, and the future steps not at all → a source-order test in
      `src/lib/report/structure.test.ts` asserts the pulse class is on the current step and only on
      the current step → same command: `ROW_CLASS.current` carries `motion-safe:animate-pulse`, the
      finished/failed classes do not, the component wears `ROW_CLASS[row.state]` and has no
      animation class of its own
- [x] the **bar** animates: the fill moves to its new value instead of jumping, and it **shimmers**
      while the current step is running → the same source-order test asserts the transition and the
      shimmer class → same command: `BAR_TRANSITION` (`transition-[width] duration-700
      ease-out motion-reduce:transition-none`) on the fill, `BAR_SHIMMER` rendered **only while a
      step runs**, `role="progressbar" aria-valuenow`
- [x] the pulse and the shimmer respect **`prefers-reduced-motion`** → the same test asserts the
      reduced-motion variant is rendered when motion is off → both animations are `motion-safe:`
      prefixed (so a reduced-motion reader gets none) and the transition has
      `motion-reduce:transition-none`; the test asserts exactly that
- [x] the **shape of the report is already on screen**: a skeleton of the score header and the four
      tabs, with the **same headings** as the real ones → the source-order test asserts the
      skeleton's labels match the tabs' names → `ReportSkeleton` renders the score-header frame and
      the four section names; the test extracts `SECTIONS` from `skeleton.tsx` and `TABS` from
      `report-tabs.tsx` and compares them
- [x] the **page does not jump** when the report arrives: the loader and the report occupy the same
      frame → the source-order test asserts the skeleton and the report share one container → the
      page defines `REPORT_FRAME = "space-y-6"` and uses it for the running, failed, cancelled and
      done states (the test counts ≥ 4 and asserts `<ProgressCard … <ReportSkeleton` in one frame)
- [x] a **failure arrives in the same frame**: the step log stays, and the failure says what step
      it died at → the source-order test asserts the failure branch keeps the progress section →
      `phase === "failed"` renders `<ProgressCard>` then the error card, and the **step it died in**
      comes from the trail via `failureOf(progress, phase)` — the rework below
- [x] the **analyses list** shows a skeleton row while it loads instead of the word *"Loading."* →
      the same test asserts the skeleton row → `previous-analyses.tsx` renders a
      `motion-safe:animate-pulse` row and an `sr-only` "Loading this session's analyses."; the test
      asserts no `Loading…` literal remains
- [x] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all **0** → 0 / 0 / 0
      (`Types generated successfully`, five routes)
- [x] `cd apps/web && pnpm test` → all pass, and the count is printed in the report →
      **`tests 100 / pass 100 / fail 0`** (82 → 100, +18)
- [x] the **live check**: on the running stack, one analysis shows a pulsing current step, a bar
      that moves, a skeleton, and a failure that keeps the trail → the manager does this in a
      browser (there is no browser harness in CI) → see the report: a real analysis's polled
      timeline and its event ledger are quoted (the data the loader consumes), and the built bundle
      carries the pulse class, the skeleton copy and the stalled sentence

## Files you may touch

- `apps/web/src/components/report/report-page.tsx`, and **new**
  `apps/web/src/components/report/progress.tsx`, `apps/web/src/components/report/skeleton.tsx`
- `apps/web/src/lib/report/view.ts`, and **new** `apps/web/src/lib/report/progress.ts`
- `apps/web/src/lib/report/*.test.ts` (including `structure.test.ts`)
- `apps/web/src/components/previous-analyses.tsx` (the list's loading state)

## Do not touch

- `apps/api/**`, `apps/ai/**` — this is a page, not a contract. The events and the percent stay
  as they are.
- `apps/web/src/lib/api/client.ts` — the typed client is not the problem. (It is in the `files:`
  list only if a type is genuinely needed; say so in the report if you touch it.)
- `apps/web/src/components/report/report-tabs.tsx`, `score-header.tsx` — the real report's shape
  is the skeleton's reference; do not restyle them.
- `apps/web/src/components/jd-field.tsx`, `upload-zone.tsx`, `upload-workbench.tsx` — the wizard's
  own word-states (*"Uploading."*, *"Starting."*) are the same class of problem, but they are
  **not** this task; note them for the manager.
- The pinned dependency versions — **no new animation library**. Tailwind v4 already ships
  `animate-pulse` and the keyframes you need.

## Notes / gotchas

- **The user asked for a pulse** — and for the loader not to jump. Both are in scope; the pulse
  must be **slow and soft** (1.5-2 s), never a spinner. A spinner says "wait", a pulse says "alive".
- **Do not fake progress.** The percent is not time and the worker publishes a handful of discrete
  values. A bar that eases toward its target is honest; a bar that animates its way to 100 % on
  its own is a lie. The easing must be a **transition to the reported value**, not an animation
  that invents intermediate values.
- **A pulse is decoration.** The state must also be in text: the current step's name, its
  message, and the step count. A screen reader must be able to read the same thing the animation
  says.
- **The steps are the story.** The current step should be the most prominent thing on the page
  (that is what the user is waiting for), not the eighth line of a log.
- **The failure is a state of the same widget**, not a different page: keep the log, name the step
  it died at. The user currently loses the trail at the worst moment.
- **Do not move the layout while the loader is up.** The skeleton must occupy the report's frame,
  so nothing shifts when the report arrives.

## Research notes

- **The complaint (user, 2026-11-16)**: *"UI of loader is too bad UX as user is unable to
  understand as loader bad jumps should have pulse some thing like that."*
- **What the manager saw** in the browser on 2026-11-16 (the running analysis): the report page
  showed a native grey bar at **35 %**, four identical grey step lines, and the line *"Running —
  the report appears here when the analysis finishes."* — nothing moved for the ~2 minutes the
  extraction took, and nothing said *which* step was running.
- The steps arrive as SSE events with `{seq, step, status, message, payload}` and are folded by
  `applyEvent` (`apps/web/src/lib/report/view.ts`). The browser sends `Last-Event-ID` on
  reconnect and the api replays from there, so the model must keep ignoring events at or below
  `lastSeq`.
- The web polls the job every 1.5 s while it runs (the SSE is the fast path), so the "still
  working" hint can be driven by the polling too.
- The repo has no DOM renderer: `pnpm test` is `node --test "src/lib/**/*.test.ts"`. Behaviour
  goes in the view model; the markup is asserted by a source-order test — `structure.test.ts`
  already does this for T-046's "New JD" button.

## Work log

- 2026-11-16 manager s-2358: brief written from the user's complaint and the manager's own
  browser observation of the running loader.
- 2026-11-17 s-20261117-1036: re-claimed after the manager's rework. The failure sentence now comes
  from the trail (`failureOf`), the terminal `failed` tick is not a stage row, and the tests assert
  the sentence the card prints — proved on a real failed job.
- 2026-11-17 s-20261117-0500: claimed. `lib/report/progress.ts` (stages, current/currentless, the
  injected clock, the stalled sentence, the step count, the motion-safe classes), `ProgressCard`,
  `ReportSkeleton`, the shared `REPORT_FRAME`, the failure keeps the trail, the list's skeleton row,
  `applyEvent(..., at)`; 18 new tests.

## Report

### 2026-11-17 · worker s-20261117-0500

- **changed**
  - `apps/web/src/lib/report/progress.ts` (new) — the progress view model. `ANALYSIS_STAGES` is the
    pipeline's own six stages (parsed-text → extract_profile → extract_requirements → match → score
    → report) with human labels; `EXTRA_LABELS` names the queue's `starting` ("Getting ready") and
    `done` ("Done") so no raw step name reaches the page. `stageRows()` collapses each stage's
    `started` + `ok` into one row (the latest message wins), marks the last row current **only
    while the job runs**, and marks a failed stage. `progressView(state, { now, percent, phase })`
    returns the rows, the current row, the clamped **reported** percent, `stepLabel` ("step 2 of
    6"), the hint and `stalled`; `STALLED_AFTER_MS = 20 000` turns "Working on …" into "Still
    working on extract_profile — this step takes a while." `formatAgo()` renders the arrival age.
    The animation lives in tested constants: `ROW_CLASS` (pulse on **current** only), `BAR_TRANSITION`
    (`transition-[width] … motion-reduce:transition-none`), `BAR_SHIMMER` (`motion-safe:animate-pulse`).
  - `apps/web/src/lib/report/view.ts` — `ProgressStep` gained `at`; `applyEvent(state, event, at = 0)`
    and `applyEvents(…, at = 0)` stamp the **caller's** clock (the model never calls `Date.now()`).
  - `apps/web/src/components/report/progress.tsx` (new) — the card: the stage count + percent, a
    `role="progressbar"` bar whose fill transitions to the reported value and shimmers only while a
    step runs, an `aria-live` hint, and one row per stage (the current one bold with the pulse, the
    finished ones with ✓, the failed one red). A 1 s tick drives the ages and the stall sentence.
  - `apps/web/src/components/report/skeleton.tsx` (new) — the score header's frame and the four
    section names (the same strings as the tabs), `aria-hidden`, breathing with `motion-safe:`.
  - `apps/web/src/components/report/report-page.tsx` — the local `<progress>` log is gone; the
    running state is `<ProgressCard> + <ReportSkeleton>` in `REPORT_FRAME`, the done state is the
    report in the same frame, and the failed/cancelled states keep the trail: the card, then *"It
    stopped at <job.step>"* and the API's fixed sentence.
  - `apps/web/src/components/previous-analyses.tsx` — a skeleton row (with an `sr-only` "Loading
    this session's analyses.") instead of the word "Loading…".
  - tests: `progress.test.ts` (11 tests: rows, current, failed, step count, the stalled sentence,
    the empty/complete hints, the clamped percent, the ago labels, the class constants, the extra
    labels), `view.test.ts` (+1: the arrival stamp and its default), `structure.test.ts` (+6: the
    shared frame, the failure trail, the skeleton names == the tabs' names, the pulse only via
    `ROW_CLASS[row.state]`, the bar's transition/shimmer/aria, the list's skeleton row).
  - `docs/tasks/README.md` + this file — the row, the work log, this report.

- **verified** (real output)
  - `cd apps/web && pnpm lint` → 0 · `pnpm typecheck` → `Types generated successfully`, 0 ·
    `pnpm build` → 0 (five routes) · `pnpm test` → **`tests 100 / pass 100 / fail 0`** (82 → 100).
  - **the live data the loader consumes** (one synthetic analysis on the dev stack — the polled
    timeline, i.e. what the bar and the stage read):
    ```
    +  0s  step=queued                 0%  status=queued
    +  2s  step=extract_profile       35%  status=running
    + 31s  step=extract_requirements  65%  status=running
    + 59s  step=score                 85%  status=running
    + 61s  step=done                 100%  status=done
    ```
    and its event ledger (what the card groups into stages):
    ```
    1 | starting              | started | Job started.
    2 | parsed-text           | started | Reading the document.
    3 | parsed-text           | ok      | Document parsed.
    4 | extract_profile       | started | Extracting the candidate profile.
    5 | extract_profile       | ok      | Profile extracted.
    6 | extract_requirements  | started | Extracting the job requirements.
    7 | extract_requirements  | ok      | Requirements extracted.
    8 | match                 | started | Matching the skills.
    9 | match                 | ok      | Skills matched.
    10| score                 | started | Scoring the match.
    11| score                 | ok      | Score computed.
    12| report                | ok      | Report ready.
    13| done                  | ok      | Analysis complete.
    ```
    So the old page sat at **35 % for 29 s** and **65 % for 28 s** with four identical grey lines —
    exactly the complaint — while the new card has the current stage named, pulsing and counting
    ("step 2 of 6"), and says the stall sentence after 20 s.
  - the built image carries the copy and the classes: `grep -rlo 'motion-safe:animate-pulse'`,
    `'Still working on'`, `'Getting ready'`, `'These sections fill in'` in `/app/.next/static` → a
    chunk each; `/analysis/<id>` serves **200**.

- **issues**
  - **The browser check is the manager's**, as the brief says: there is no DOM harness here. What is
    proven instead: the view model (100 tests), the markup's arrangement (the source-order test),
    the served bundle (the classes and the sentences are in it) and the live data above.
  - **`animate-pulse` is Tailwind's 2 s opacity breath** — the brief's "1.5-2 s, soft, not a spinner"
    fits it exactly, and it is prefixed `motion-safe:`. A custom keyframe would have meant touching
    `src/styles/globals.css`, which is not in this task's files.
  - **The stage count is the product's six analysis stages**, not the events: `starting` and `done`
    are labelled but not counted, so the count reads "step N of 6" as the brief's example does.
  - **The wizard's own word-states** (`Uploading…`, `Starting…`) are the same class of problem, as
    the brief notes — left untouched, flagged for the manager.
  - `apps/web/src/lib/api/client.ts` was **not** touched (no new type was needed).

- **next:** Q5's remaining items (T-051's stale worker image and T-052's lost-message hang are on the
  board; the loader is done).

### 2026-11-17 · worker s-20261117-1036 — the failure sentence (rework)

- **the defect** — the failure card printed *"It stopped at failed."*: the api overwrites
  `job.step` with the literal `"failed"` when a job fails, so the value the card read named nothing.
  My test asserted the **source** (`{job.step}`) and passed while the rendered sentence was useless
  — the same trap as T-051's failure line.
- **changed**
  - `apps/web/src/lib/report/progress.ts` — the terminal ticks (`done`/`failed`/`cancelled`) are **not
    stage rows** any more (the queue emits them with the step name equal to the status); a stage that
    was `started` and never `ok`, in a **failed** job, is exactly the step it died in and is marked
    `failed` (before, it read "✓ finished" and a bogus `failed` row appeared under it). New
    `failureOf(state, phase)` → `{step, label, line}` built from the trail, and `progressView` carries
    it as `failure`. The sentence is `It stopped at extract_profile — Extracting your experience.`
  - `apps/web/src/components/report/report-page.tsx` — the failure card prints `failure.line` (from
    the tested model) instead of `{job.step}`; `failureOf` is computed from the progress state.
  - `apps/web/src/lib/report/progress.test.ts` — the failure is driven by the **real** event sequence
    the queue emits (`starting` → `parsed-text` → `extract_profile started` → `failed failed`): the
    rows are `[finished, finished, failed]` with **no** `failed` row, and the assertion is on the
    **sentence** (`"It stopped at extract_profile — Extracting your experience."`), plus
    `doesNotMatch(/at failed/)`. Two more: a failure before any stage has `failure === null`, and only
    a failed job has a failure line (running/cancelled never do).
  - `apps/web/src/lib/report/structure.test.ts` — the failure branch must render
    `{failure.line}` from `failureOf(progress, phase)` and **must not** contain `{job.step}`.
- **verified** (real output)
  - `cd apps/web && pnpm lint` → 0 · `pnpm typecheck` → 0 · `pnpm build` → 0 · `pnpm test` →
    **`tests 103 / pass 103 / fail 0`** (100 → 103).
  - **the live proof — a real failed job on the dev stack** (a document with no text, the manager's
    own reproduction):
    ```
    job:      status=failed step='failed' percent=100
    error:    The document has no text to profile.
    events:   1 starting started | 2 parsed-text started | 3 parsed-text ok
              4 extract_profile started | 5 failed failed ("The analysis failed.")
    rows:     Getting ready [finished] · Reading the document [finished] ·
              Extracting your experience [failed]
    card:     It stopped at extract_profile — Extracting your experience.
    ```
    The `job.step` the card used to print is `'failed'`; the sentence now names the stage, from the
    same pure model the card renders, on the same event ledger the job produced.
  - the image is rebuilt, so the dev stack serves the fixed page.

- **issues**
  - **The acceptance test is still a source-order test for the markup**, but the **sentence** is now a
    pure, tested value (`failureOf().line`) that the card renders verbatim — the assertion is on what
    the user reads, not on the JSX that reads a field. That is the discipline T-051 asked for.
  - **`job.step` remains the only clue for a failure that happens before any stage emits `started`**
    (e.g. a crash during the queue's preamble): `failureOf` returns null then, and the card shows the
    API's fixed sentence with no step line rather than a lie. The processor's log still records the
    step it died in for the operator.
  - The terminal `done` tick is no longer a row either (it never rendered — the report replaces the
    loader), so the trail is stages only.

- **next:** **T-051** (the stale worker image) and **T-052** (the lost queue message) remain on the
  board; the loader is done.


## Blocker

## Manager diagnosis

## Manager review

### 2026-11-17 · manager s-20261117-1500 — T-049 verification (the rework) — **accepted**

- verdict: **accepted** — the rework closes the one failing box, and the manager read the sentence
  the **user** reads, on a **real** failed job, in the browser.
- checked: the diff, the web suite, the tests, and the live failure again from the browser.

**What the rework does.** The terminal ticks (`done` / `failed` / `cancelled`) are no longer stage
rows — they are the queue saying "the job ended", and their step name says nothing. In a **failed**
job, the stage that was **started and never finished** is now the row marked `failed`, so the trail
carries the real step. `failureOf(state, phase)` returns `{step, label, line}` and the card prints
`failure.line` — never `job.step`.

**The proof (a real failed job, in the browser):**

```
The analysis failed

It stopped at extract_profile — Extracting your experience.      <- the step it died in

The document has no text to profile.

Nothing was kept: your file and the job description are still deleted when the session ends.
Start again
```

and the trail beside it:

```
✓ Getting ready                      finished
✓ Reading the document               finished
  Extracting your experience         failed    <- the step it died in
```

**The box that failed before now passes**, and the test proves it **the way the user sees it**: the
sentence itself is asserted (`"It stopped at extract_profile — Extracting your experience."`), with
`doesNotMatch(/at failed/)`, from the **real event sequence** (a stage that started and never
finished, then the terminal tick whose step is the literal `"failed"`). The source test now says so
too: *"the sentence comes from the tested view model (`failureOf`), never from `job.step`"*. A
failure **before any stage started** has no line, and only a failed job has one.

**The suites:** web **lint 0 / typecheck 0 / test 0 (103 tests, 103 pass, 0 fail) / build 0** ✓ — and
the rework touches **only** `apps/web/**` and the docs, so the api and ai suites cannot have moved.

**Everything from the first pass stands** (verified in the manager's previous review and re-verified
by the suite): the pulse **only** on the current step, the stall sentence, the step count, the bar
that moves and shimmers, `prefers-reduced-motion`, the skeleton of the report that is coming, the
shared frame, the list's skeleton row, and the injected clock.

**Accepted.** T-049 is done. **A note for the record:** this quest has now produced the same trap
twice — a test that asserts the **source** while the **rendered** page says something useless
(T-051's failure line, T-049's failure card). The discipline that catches both is the same: *assert
what the user reads.*

### 2026-11-17 · manager s-20261117-1400 — T-049 verification — **rework**

- verdict: **rework** — the loader is a different animal now and every box but one passes; the one
  that fails is the failure card's sentence, and it fails **exactly the way T-051's failure line
  failed**: the test asserts the *source*, and the *rendered* page says something useless.
- checked: the diff line by line, the web suite, the built bundle, and a **live analysis watched in
  the browser** — the loader, the stall, the report landing, and then a **real failed job**.

**What passes (re-run by the manager, the real numbers):**

| box | result |
|---|---|
| the current step is named and the finished ones marked | live: `✓ Getting ready` (finished), `✓ Reading the document` (finished), `Reading the document` / `Extracting your experience` (**current**, `pulsing: true`), and the future stages **not listed at all** ✓ |
| the view model knows how long ago the last event arrived, with an injected clock | the rows carry *"just now"* / *"35s ago"*, and the model never calls `Date.now()` (the caller stamps the arrival) ✓ |
| the **stall sentence** | live: the hint changed from *"Working on extracting your experience…"* to **"Still working on extract_profile — this step takes a while."** ✓ — exactly the box's wording |
| the **step count** | live: **"step 2 of 6"** beside the percent ✓ (the percent is not time; the stage is the story) |
| the pulse is **only** on the current step | live: the current row carries `animate-pulse`, the finished rows do not ✓ — a soft breath, not a spinner |
| the bar **moves** and **shimmers** while a step runs | live: `0%` → **35%**, the fill carries `transition-[width] duration-700 ease-out motion-reduce:transition-none`, and the shimmer band is present while running ✓ |
| `prefers-reduced-motion` | `motion-safe:animate-pulse` on the pulse and the shimmer, `motion-reduce:transition-none` on the bar ✓ |
| the **shape of what is coming** is on screen | live: the skeleton carried **Gaps / Learning plan / Certifications / Resume tips & Fit** — the same names the real tabs carry (the structure test compares the two) ✓ |
| the page does **not jump** | the loader, the report, the failure and the cancelled state all render inside the same `REPORT_FRAME` (`space-y-6`); the structure test asserts four states share it ✓ |
| the **analyses list** shows a skeleton row | live: two pulsing grey bars with an `sr-only` "Loading this session's analyses." ✓ — not the word "Loading…" |
| the suites | web **lint 0 / typecheck 0 / test 0 (100 tests, 100 pass, 0 fail) / build 0** ✓ — and the **built bundle** carries `animate-pulse`, `motion-safe` and "Still working on" ✓ |

**The box that fails: the failure card says "It stopped at failed."**

The manager made a **real** job fail in the browser (a document with no text) and read the card:

```
The analysis failed

It stopped at failed.              <- the job's terminal step, which is the literal word "failed"
The document has no text to profile.
Nothing was kept: your file and the job description are still deleted when the session ends.
Start again
```

**"It stopped at failed."** names nothing. The api overwrites the job's `step` with the literal
`"failed"` when the job fails (`apps/ai/app/queue/processor.py`: `_finish_job(..., status="failed",
step="failed")`), and the failed **event** carries `step="failed"` too. So `job.step` can never be
the step the job died in — the brief's box asks the card to say **what step it died at**, and it
cannot.

**The information is on the page already**, in the trail the card sits next to:

```
finished: ✓ Getting ready
finished: ✓ Reading the document
finished: ✓ Extracting your experience      <- the step it died in
failed:   failed
```

**And the test missed it the way T-051's did.** The structure test asserts the *source*:

```ts
assert.match(failed, /It stopped at <span className="font-mono text-xs">\{job\.step\}<\/span>/);
```

That matches the code — and the code renders a useless sentence. A source test cannot tell that
`job.step` is the literal string "failed" at that moment.

**The fix list:**

1. **The failure card must name the step the job died in.** The trail knows it (the last stage that
   was running — *"Extracting your experience"*), so the view model should expose it (a
   `failedAt` on `progressView`) and the card should render *that*, not `job.step`. Keep the raw
   step name available too (*"It stopped at extract_profile."*). The web is enough for this — no
   contract change is needed.
2. **The test must assert the rendered sentence**, not the source: give the failure state a job
   whose `step` is the literal `"failed"` (as the api really sends) and assert the card names the
   stage. The same trap as T-051's failure line, in the same repo, one day apart — and the fix for
   both is the same discipline: **assert what the user reads.**
3. A **live proof**: a real failed job → the card names the step it died in.

**Everything else is accepted and must not be undone** — the pulse, the stall sentence, the step
count, the shimmer, the skeleton, the shared frame, the list's skeleton row, and the injected clock.

