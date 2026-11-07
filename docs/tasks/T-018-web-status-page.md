# T-018 · Web: the status page (its own route, public, states only)

- status: ready
- quest: Q1
- depends: T-014, T-016
- owner: -
- updated: 2026-11-07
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

- [ ] `cd apps/web && pnpm lint && pnpm typecheck && pnpm build` → all clean, and `pnpm test` passes
- [ ] the page lives at **its own route** (`/status`) and the landing page **no longer** shows the
      status panel — it moves entirely
- [ ] the page needs **no session**: it renders without a cookie, and a first-time visitor (no
      upload yet) sees it fine
- [ ] it shows the four services — `api`, `db`, `redis`, `ai` — each with a clear state
- [ ] **it renders when the API is down**: stop the api service and the page still loads, showing
      the api as unreachable/down rather than an error page or a blank screen
- [ ] **it shows no addresses**: the rendered page contains no URL, hostname, port or DSN — the
      states are the only thing that crosses the wire (`docs/API.md` §1, Status)
- [ ] it **never creates a session** — loading the page must not create a session row
- [ ] a link to it exists from the landing page's **footer** (so it is discoverable) — the panel
      itself stays off the landing page
- [ ] `pnpm test` covers the degraded case (the fetch fails → the page shows the api as
      unreachable, not as a crash)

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

<!-- Findings cached while working. Do not re-research these. -->

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
