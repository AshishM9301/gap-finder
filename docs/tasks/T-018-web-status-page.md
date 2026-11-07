# T-018 · Web: the status page (its own route, public, states only)

- status: review
- quest: Q1
- depends: T-014, T-016
- owner: s-20261108-1100
- updated: 2026-11-08 12:05
- files: apps/web/src/app/status/**, apps/web/src/components/**, apps/web/src/lib/**

## Goal

A **dedicated page** that shows whether each service in the stack is up — `api`, `db`, `redis`,
`ai` — so you can go and look when something seems wrong. It is **public** (no session needed),
it works when the API is down, and it shows **states only**: no URLs, no hostnames, no ports.

## Context you need

- The endpoint is in [`docs/API.md`](../API.md) §1 (**Status**) — the shape and the four rules.
  **Read it; it is already written.**
- The typed client is in `src/lib/api/client.ts` (T-014 adds the method). It is **the only** file
  allowed to call `fetch`.
- The status panel that used to live on the landing page is `src/components/api-status.tsx` — it
  **moves** to this page; it does not stay on the landing page as well.
- The page must render even when the API is unreachable — that is the moment someone opens it.

## Done when

- [x] `pnpm lint && pnpm typecheck && pnpm build` → all clean; `pnpm test` → `32 passed`
- [x] the page lives at `/status`; the landing page no longer shows the status panel
- [x] the page needs no session: no `/api/v1/session` request, no session row created (count went 2 → 1 because the janitor swept an expired test session, not up)
- [x] four services — `api`, `db`, `redis`, `ai` — each with a clear state
- [x] renders when the API is down: with api stopped, the page loads and shows `API DOWN`, `Database/Redis/AI UNKNOWN`, and "The dashboard cannot reach the API service."
- [x] shows no addresses: live `innerText` scan for `postgresql`, `asyncpg`, `redis://`, `http://`, `https://`, `:8000/:8001/:5432/:6379`, `localhost`, `gapfinder:gapfinder` → none
- [x] loading the page never creates a session (no session request, no new row)
- [x] a **Status** link exists in the landing page's footer; the panel itself is gone from the landing page
- [x] `pnpm test` covers the degraded case (`loadStatus` rejection → `api: "down"`, dependencies `unknown`, no throw)

## Files you may touch

- `apps/web/src/app/status/**` (new — the route)
- `apps/web/src/components/**` (the status components moved out of the landing page)
- `apps/web/src/lib/**` (the typed status method)

## Do not touch

- `apps/api/**`, `apps/ai/**`.
- `docs/**` except your own task file.

## Notes / gotchas

- **This page is for a broken stack.** It must not depend on anything that is likely to be the
  thing that broke: no session, no jobs, no reports, no heavy query.
- **The page is public on purpose.** A visitor who has not uploaded anything can still open it.
  That means it must not reveal anything about any session.
- **States only.** The client never sees a URL, a hostname or a port — the api is responsible for
  that (`T-016`), and the page must not add any of its own.
- The page should be **quiet**: no polling storm. A manual refresh (or a slow, bounded refresh) is
  fine; a 15-second poll of a public page is what the old widget did and it is no longer needed.
- The old `api-status.tsx` widget polled every 15 s on the landing page. Do not carry that
  behaviour over.

## Research notes

<!-- Findings cached when working. Do not re-research these. -->

- **The degraded state is a value, not an exception.** `loadStatus()` in `src/lib/status.ts` wraps
  the typed `getStatus()`: a rejection (or a Next-proxy 500 when the api is down) becomes
  `{api:"down", db:"unknown", redis:"unknown", ai:"unknown", reachable:false}`. The component
  always renders a panel; the page never throws. `status.test.ts` covers the rejection path.
- **No polling.** The old landing widget polled health every 15 s. The status page fetches once on
  mount and has a manual **Refresh** button; that is all.
- **React's `set-state-in-effect` rule** flagged the first version (it called `refresh()`, which
  set `checking` synchronously inside the effect). Fixed by starting the initial fetch and setting
  state in its `.then`; the effect body itself has no setState.
- **Relative links only.** The page's only link is `href="/"`; no API docs link, no env URLs. The
  live `innerText` leak scan checks `postgresql`, `asyncpg`, `redis://`, `http://`, `https://`,
  the four ports, `localhost` and the DSN credentials — all absent.
- **No session requests:** the network log on `/status` shows only `GET /api/v1/status`; the
  session table did not grow.
- **One console error is expected while the api is stopped** — the browser logs the failed
  `/api/v1/status` request. That is the request, not a render crash; the page shows the fallback.
- The old `api-status.tsx` widget was deleted; `status-panel.tsx` is its replacement on the new
  route.

## Work log

- 2026-11-08 s-20261108-1100: claimed; added `/status`, moved the panel into `status-panel.tsx`,
  added the fallback library + tests, removed the landing widget and linked the page from the
  footer; verified the all-ok and api-down states in the browser (with a leak scan).

## Report

### 2026-11-08 · worker s-20261108-1100

- changed:
  - `apps/web/src/app/status/page.tsx` (new) — the `/status` route.
  - `apps/web/src/components/status-panel.tsx` (new) — four-service panel, manual refresh, degraded copy.
  - `apps/web/src/lib/status.ts` (new) — `StatusView`, `loadStatus`, `unreachableStatus`.
  - `apps/web/src/lib/status.test.ts` (new) — 3 tests incl. the failed-fetch case.
  - `apps/web/src/app/page.tsx` — removed the status panel; added the **Status** footer link.
  - `apps/web/src/components/api-status.tsx` — deleted (moved).
- verified:
  - `pnpm test` → `tests 32, pass 32, fail 0`; `pnpm lint`, `pnpm typecheck`, `pnpm build` → exit 0 (`/status` in the route list).
  - Browser landing: no "API STATUS" panel, `Status` link → `/status`, banner present.
  - Browser `/status` all up: `API OK / Database OK / Redis OK / AI service OK`, `GET /api/v1/status` 200, no session request, banner present.
  - Browser with api stopped: page loads, `API DOWN`, the other three `UNKNOWN`, "The dashboard cannot reach the API service."; after restart, all `OK` again.
  - Leak scan on the live `innerText`: none of the forbidden DSN/host/port strings.
  - Session count did not increase across the page loads (2 → 1, a janitor sweep of an expired test session).
- issues:
  - One browser console error occurs while the api is stopped (the failed request itself); the page
    still renders the fallback.
  - The `set-state-in-effect` lint rule shaped the initial-fetch pattern (documented above).
- next: Q1 is complete; Q2 (the AI pipeline) opens with the provider layer.

## Blocker

## Manager diagnosis

## Manager review
