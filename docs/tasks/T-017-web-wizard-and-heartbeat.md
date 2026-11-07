# T-017 · Web: the wizard (upload → Next → JD → Next → Analyse) + the activity heartbeat

- status: ready
- quest: Q1
- depends: T-013, T-014, T-015
- owner: -
- updated: 2026-11-07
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

- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean, and `pnpm test` passes
- [ ] the page has **three steps** in order — upload → JD → analyse — and **Next** moves forward;
      **Analyse** is the last step's button (it replaces the second Next)
- [ ] **Next is disabled until the step is valid**: you cannot advance without an uploaded file, or
      without a JD (pasted text or an uploaded file)
- [ ] the user can go **back** to a previous step and change it (the resume, the JD) without
      re-uploading what is still valid
- [ ] the privacy banner is visible on **every** step and every route
- [ ] **the heartbeat is activity-driven**: it fires on pointer / key / scroll / touch, **and** while
      the user is on the analysis/report view, **and** while an analysis is running for this
      session — and it is throttled to **at most one every 3 minutes** (a test asserts the
      throttle: many events in a row → one request)
- [ ] **an idle tab sends nothing**: with no interaction, the client stops heartbeating (a test
      asserts that no heartbeat is sent when nothing happens)
- [ ] the heartbeat goes to `POST /api/v1/session/heartbeat` **through the typed client**, with the
      session cookie, and it is **not** a `fetch` outside `client.ts`
- [ ] **no `beforeunload` dialog**: closing the tab deletes immediately and silently (the existing
      `pagehide` beacon). The *words* live in the banner, not in a browser prompt
- [ ] the **Analyse** button stays disabled with a clear label until the jobs endpoint exists
      (Q2) — do not fake a job
- [ ] `pnpm test` covers: the throttle, the idle rule, the "analysis view counts as activity" rule,
      and the wizard's step gating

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

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
