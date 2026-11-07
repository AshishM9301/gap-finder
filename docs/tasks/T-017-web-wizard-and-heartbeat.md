# T-017 · Web: the wizard (upload → Next → JD → Next → Analyse) + the activity heartbeat

- status: review
- quest: Q1
- depends: T-013, T-014, T-015
- owner: s-20261108-0900
- updated: 2026-11-08 10:05
- files: apps/web/src/app/**, apps/web/src/components/**, apps/web/src/lib/**

## Goal

The landing page becomes a **three-step wizard**: upload the resume → **Next** → the job
description → **Next** → **Analyse**. The client keeps the session alive with an **activity-driven
heartbeat** — sent only when there is a reason to — and the privacy banner stays on every page.

## Context you need

- The existing UI is the workbench from T-013: `src/components/upload-workbench.tsx`,
  `upload-zone.tsx`, `jd-field.tsx`, `end-session.tsx`, `privacy-banner.tsx`, `session-beacon.tsx`.
  You are reshaping them, not starting over.
- The heartbeat endpoint and the two deadlines are in [`docs/API.md`](../API.md) §1 — **read it**;
  it is already written. `DELETE /session` slides the idle deadline too, so a client that only
  reads the session also keeps it alive; the heartbeat is how the client says *"I am here"* on
  purpose.
- The decisions are in [`docs/DECISIONS.md`](../DECISIONS.md) — **`AD-014`** (two clocks, the
  heartbeat) and **`AD-013`** (uploads go straight to the API origin).
- The typed client lives in `src/lib/api/client.ts` — **the only file allowed to call `fetch`** (the
  ESLint rule bans it everywhere else). T-014 adds the typed methods; you use them.
- **No new dependencies**: no toast library, no form library, no drag-and-drop library.

## Done when

- [x] `pnpm lint && pnpm typecheck && pnpm build` → all clean, `pnpm test` → `29 passed`
- [x] three steps in order — upload → JD → analyse — **Next** moves forward; **Analyse** replaces the second Next on step 3
- [x] Next is disabled until the step is valid: no advance without an uploaded file, or without a JD (pasted or uploaded) — verified in the browser and by `canAdvance` tests
- [x] Back returns to the previous step and keeps what is still valid (verified in the browser: the uploaded file is still there, Next stays enabled)
- [x] the privacy banner is visible on every step (rendered in the root layout; checked on step 3 and on a 404 route)
- [x] the heartbeat is activity-driven: pointer / key / scroll / touch listeners (passive), keep-alive on the analysis view while visible, throttled to one per 3 minutes (scheduler tests)
- [x] an idle tab sends nothing (test: 10 intervals with no activity → 0 sends)
- [x] the heartbeat calls `POST /api/v1/session/heartbeat` through `heartbeatSession()` in the typed client, with the cookie; no `fetch` outside `client.ts`
- [x] no `beforeunload` dialog — `grep beforeunload src/` → 0 hits; the `pagehide` beacon remains the only leave path
- [x] Analyse stays disabled with a clear label until the jobs endpoint exists (Q2); no fake job
- [x] `pnpm test` covers the throttle, the idle rule, the analysis-view rule and the wizard's step gating

## Files you may touch

- `apps/web/src/app/**` (the wizard's pages/layout)
- `apps/web/src/components/**` (the steps, the heartbeat hook, the banner)
- `apps/web/src/lib/**` (the client methods and the activity tracking)

## Do not touch

- `apps/api/**`, `apps/ai/**`.
- `docs/**` except your own task file.

## Notes / gotchas

- **The heartbeat is the only thing that keeps a session alive.** Send it from the places that
  mean "someone is here" — not from a blind interval timer. A tab that is open but untouched must
  go quiet so the session can be swept.
- **Being on the analysis/report view counts as activity** — reading the result is activity even
  without touching the mouse. Same for a running analysis: the progress display keeps the session
  alive.
- **Throttle, don't debounce into oblivion.** One request per 3 minutes at most, but never *fewer*
  than one per 3 minutes while there is activity.
- The activity listeners must be **passive** and must not break scrolling (`{ passive: true }`).
- The heartbeat must not run while the tab is hidden **and** the user has not interacted — that is
  the idle case.
- The banner text is the product's promise: *"Nothing is stored. Closing this tab permanently
  deletes your file and results."* Keep it, and keep it visible on every step.
- Uploads still go **directly** to the API origin (`AD-013`) — do not "fix" that back to the
  rewrite proxy.

## Research notes

<!-- Findings cached while working. Do not re-research these. -->

- **The heartbeat rules are a pure scheduler** (`src/lib/session/heartbeat.ts`) with injectable
  timers, so the throttle is tested without waiting 3 minutes. Rules: the first activity sends
  immediately; later activity inside the window schedules a **trailing** send at the window's end
  (continuous activity is never starved); no activity and no keep-alive means **no timer and no
  request**; keep-alive sends every interval while `isActive()` says the tab is visible.
- **Keep-alive is the analysis view** (`step === 3`) for now. A running job/report will also enable
  it when Q2 lands the jobs endpoint. `isActive()` is `document.visibilityState === "visible"`, so
  a hidden tab never heartbeats even on step 3.
- **The hook is the only DOM wiring** (`use-session-heartbeat.ts`): `pointerdown`, `keydown`,
  `scroll`, `touchstart`, all `{ passive: true }`, removed on unmount. It calls
  `heartbeatSession()` from the typed client — no `fetch` outside `client.ts`.
- **Gating is pure** (`src/lib/wizard.ts`): `canAdvance`, `nextStep`, `previousStep`, tested with
  `node:test`. Step state stays in the workbench, so Back keeps a valid upload/JD.
- **The test script glob changed** to `node --test "src/lib/**/*.test.ts"` so the new
  `src/lib/session` and `src/lib/wizard` tests run (Node 24 expands the glob itself). This is the
  only `package.json` change.
- **No `beforeunload`:** `grep beforeunload src/` → 0. The `pagehide` beacon from T-013 remains the
  only "leave" path; the words live in the banner.
- Browser evidence: a fresh load sent **0** heartbeats; a `pointerdown` after the upload produced
  exactly one `POST /api/v1/session/heartbeat` → 200; Next was disabled on step 1 and step 2 until
  valid; Back preserved the uploaded file.

## Work log

- 2026-11-08 s-20261108-0900: claimed; reshaped the workbench into a three-step wizard, added the
  pure activity scheduler + hook, the wizard gating module and 10 new tests; verified the flow in
  the browser and the heartbeat on interaction.

## Report

### 2026-11-08 · worker s-20261108-0900

- changed:
  - `apps/web/src/lib/session/heartbeat.ts` (new) — pure scheduler: throttle, trailing send, keep-alive, visibility gate, dispose.
  - `apps/web/src/lib/session/use-session-heartbeat.ts` (new) — passive activity listeners + the scheduler, sends via the typed client.
  - `apps/web/src/lib/wizard.ts` (new) — `canAdvance` / `nextStep` / `previousStep`.
  - `apps/web/src/lib/session/heartbeat.test.ts`, `apps/web/src/lib/wizard.test.ts` (new) — 6 scheduler tests + 4 wizard tests.
  - `apps/web/src/components/upload-workbench.tsx` — three-step wizard (stepper, gating, Back/Next, review step, disabled Analyse, heartbeat with keep-alive on step 3).
  - `apps/web/package.json` — test glob covers `src/lib/**`.
- verified:
  - `pnpm test` → `tests 29, pass 29, fail 0`.
  - `pnpm lint` → exit 0; `pnpm typecheck` → exit 0; `pnpm build` → exit 0.
  - Browser: fresh load → 0 heartbeat requests; stepper shows step 1; Next disabled.
  - Browser: synthetic PDF drop → file shown, Next enabled; `pointerdown` → `POST /api/v1/session/heartbeat` 200.
  - Browser: Next → step 2 (Next disabled); Back → step 1 with the file still present and Next enabled.
  - Browser: paste JD → Next → step 3; Analyse disabled, Back present, banner visible, pasted-text summary shown.
  - Scheduler tests cover: many events → one per interval; idle 10 intervals → 0; trailing send near the window edge; keep-alive every interval; hidden tab silent; dispose clears timers.
- issues:
  - The running-analysis keep-alive is implemented but not exercisable until the jobs endpoint exists
    (Q2); step 3 (the analysis view) uses it now.
  - `package.json`'s test script changed (outside the listed source dirs) so the new tests run.
- next: T-018 (status page), then Q2.

## Blocker

## Manager diagnosis

## Manager review
