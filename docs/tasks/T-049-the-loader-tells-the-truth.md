# T-049 · The loader tells the truth (and keeps moving)

- status: ready
- quest: Q5
- depends: T-040
- owner: -
- updated: 2026-11-16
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

- [ ] the **progress view model** names the **current** step (the last event while the job is not
      finished) and marks the **finished** ones → `cd apps/web && pnpm test` → the new tests in
      `src/lib/report/progress.test.ts` pass
- [ ] the view model knows **how long ago** the last event arrived (an injected clock, no
      `Date.now()` inside the model) and produces a **fixed sentence** when nothing has arrived for
      a while (*"Still working on extract_profile — this step takes a while."*) → same command
- [ ] the view model exposes a **step count** (*"step 3 of 6"*) next to the percent, because the
      percent is not time and the two jumps (35 → 70 → 100) are not progress the user can read →
      same command
- [ ] the **report page** renders the current step with a **pulse** (a soft, slow breath — not a
      spinner), the finished steps quietly, and the future steps not at all → a source-order test in
      `src/lib/report/structure.test.ts` asserts the pulse class is on the current step and only on
      the current step → same command
- [ ] the **bar** animates: the fill moves to its new value instead of jumping, and it **shimmers**
      while the current step is running → the same source-order test asserts the transition and
      the shimmer class → same command
- [ ] the pulse and the shimmer respect **`prefers-reduced-motion`** → the same test asserts the
      reduced-motion variant is rendered when motion is off → same command
- [ ] the **shape of the report is already on screen**: a skeleton of the score header and the four
      tabs, with the **same headings** as the real ones → the source-order test asserts the
      skeleton's labels match the tabs' names → same command
- [ ] the **page does not jump** when the report arrives: the loader and the report occupy the same
      frame → the source-order test asserts the skeleton and the report share one container →
      same command
- [ ] a **failure arrives in the same frame**: the step log stays, and the failure says what step
      it died at → the source-order test asserts the failure branch keeps the progress section →
      same command
- [ ] the **analyses list** shows a skeleton row while it loads instead of the word *"Loading."* →
      the same test asserts the skeleton row → same command
- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all **0**
- [ ] `cd apps/web && pnpm test` → all pass, and the count is printed in the report
- [ ] the **live check**: on the running stack, one analysis shows a pulsing current step, a bar
      that moves, a skeleton, and a failure that keeps the trail → the manager does this in a
      browser (there is no browser harness in CI)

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

## Report

## Blocker

## Manager diagnosis

## Manager review
