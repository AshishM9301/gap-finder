# T-005 · Web scaffold (T3-style) + typed API client

- status: ready
- quest: Q0
- depends: T-002
- owner: -
- updated: -
- files: apps/web/**

## Goal

The web app is a real Next.js app: App Router, TypeScript, Tailwind v4, TanStack Query, a T3-style
folder layout, an app shell that shows the API's health, and **one** place where `fetch` is allowed
to live.

## Context you need

- **No Prisma, no tRPC, no NextAuth.** The API owns the data (`AD-006d` in
  [`docs/DECISIONS.md`](../DECISIONS.md)). The browser is a plain REST client.
- The API is at `http://localhost:8000` from the browser and `http://api:8000` from inside the
  container. `NEXT_PUBLIC_API_URL` is the browser-facing one; `API_INTERNAL_URL` is the
  server-only one. **Never build a URL from the request's `host` or `x-forwarded-host` header.**
- The typed client is generated from the live OpenAPI spec (`docs/API.md` is the contract):
  `openapi-typescript` → `apps/web/src/lib/api/types.ts`, and a hand-written
  `apps/web/src/lib/api/client.ts` that is the **only** file allowed to call `fetch`.
- An ESLint rule must ban `fetch(` anywhere under `src/` except `client.ts`, so a second call site
  fails `pnpm lint`. This is how we keep the API surface in one place.
- Tailwind v4 uses the CSS-variable syntax (`text-(--ink)`, `bg-(--pill)`, `border-border`) — match
  the existing files, do not invent a token.

## Done when

- [ ] `cd apps/web && pnpm install` → installs cleanly
- [ ] `pnpm lint` → 0 errors
- [ ] `pnpm typecheck` → 0 errors
- [ ] `pnpm build` → succeeds
- [ ] `docker compose up -d` → `http://localhost:3000` serves the app shell and shows the API status
      fetched from `GET /api/v1/health` (through the Next rewrite proxy)
- [ ] `pnpm api:types` regenerates `src/lib/api/types.ts` from the running api's `/openapi.json`
      and the diff is empty when run twice
- [ ] **the ESLint rule works**: add a temporary `fetch(` call in another file under `src/`,
      `pnpm lint` fails, then remove it
- [ ] `pnpm test` (or `node --test`) covers the client's base-URL resolution and error envelope
      handling

## Files you may touch

- `apps/web/**` (everything in it)

## Do not touch

- `apps/api/**`, `apps/ai/**`, `docker-compose.yml`.
- `docs/**` except your own task file.

## Notes / gotchas

- **The app shell is not the product yet.** No upload UI, no report page — that is T-013 and T-040.
  A shell that shows "gap-finder" + the API health + a link to the API docs is enough.
- The web container is built in the compose file; the Dockerfile must build and run in production
  mode (`pnpm build` → `pnpm start`), not `pnpm dev`.
- Do not add a state library beyond TanStack Query, and do not add a component library in this task.
- If `typescript@7` breaks the Next 16 types, pin the 5.x line and record the deviation in
  `docs/research/00-versions.md` (T-001 owns that file — append a line, don't rewrite it).

## Research notes

## Work log

## Report

## Blocker

## Manager diagnosis

## Manager review
