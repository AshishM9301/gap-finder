# T-005 · Web scaffold (T3-style) + typed API client

- status: review
- quest: Q0
- depends: T-002
- owner: s-20261106-1950
- updated: 2026-11-06 20:30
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

- [x] `cd apps/web && pnpm install` → installs cleanly
- [x] `pnpm lint` → 0 errors
- [x] `pnpm typecheck` → 0 errors
- [x] `pnpm build` → succeeds
- [x] `docker compose up -d` → `http://localhost:3000` serves the app shell and shows the API status
      fetched from `GET /api/v1/health` (through the Next rewrite proxy)
- [x] `pnpm api:types` regenerates `src/lib/api/types.ts` from the running api's `/openapi.json`
      and the diff is empty when run twice
- [x] **the ESLint rule works**: add a temporary `fetch(` call in another file under `src/`,
      `pnpm lint` fails, then remove it
- [x] `pnpm test` (or `node --test`) covers the client's base-URL resolution and error envelope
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

- **Next 16 rewrite is the browser's only path to the API.** `next.config.ts` rewrites
  `/api/v1/:path*` → `${API_INTERNAL_URL ?? (dev ? http://localhost:8000 : http://api:8000)}/api/v1/:path*`.
  The browser client resolves its base URL to `""` (same-origin), so the request goes to
  `localhost:3000/api/v1/health` and Next proxies it — no CORS, no API origin in the bundle. Server
  code uses `API_INTERNAL_URL` directly. `NEXT_PUBLIC_API_URL` is used for the API-docs link.
- **`eslint-config-next@16.4.5` exports a native flat-config array** (`core-web-vitals` → `Linter.Config[]`,
  CommonJS `export =`). `import next from "eslint-config-next/core-web-vitals"` + spread works; no
  `FlatCompat` and no extra dev dependency.
- **The fetch ban is `no-restricted-syntax`**, matching `CallExpression[callee.name='fetch']` and
  `CallExpression[callee.property.name='fetch']` under `src/**`, with an override that turns the rule
  off only in `src/lib/api/client.ts`. Verified by adding a temporary file: lint exit 1 with
  `fetch() lives only in src/lib/api/client.ts`.
- **Node 24.18 runs `.ts` tests natively** (type stripping): `node --test src/lib/api/*.test.ts`
  works. Two constraints: relative imports inside the test must include the `.ts` extension, and
  `tsconfig.json` needs `allowImportingTsExtensions` (valid because `noEmit` is on). Type-only
  imports (`import type`) are erased, so `client.ts`'s `./types` import does not need an extension at
  runtime. Avoid parameter properties/enums in files Node executes directly.
- **`openapi-typescript 7.13.0` output is deterministic** — two consecutive runs produced the same
  SHA-256. `src/lib/api/types.ts` is committed, so `pnpm build` does not need a running API.
- The `typecheck` script was already `next typegen && tsc --noEmit`; `next typegen` must run before
  `tsc` or the route types are missing.
- `src/app` (not root `app/`) is still auto-detected by Next 16; the old stub `app/` was removed.

## Work log

- 2026-11-06 s-20261106-1950: claimed; moved the stub to `src/app`, added the T3-style layout
  (`src/app`, `src/components`, `src/lib`, `src/styles`), the typed client + generated types, the
  Next rewrite proxy, the TanStack Query shell with live API status, the ESLint fetch ban and six
  node:test tests; verified lint/typecheck/build/tests and the running container in a browser.

## Report

### 2026-11-06 · worker s-20261106-1950

- changed:
  - `apps/web/src/app/{layout,page,providers}.tsx`, `apps/web/src/styles/globals.css` (new) — app shell, QueryClient provider, Tailwind v4 tokens.
  - `apps/web/src/components/api-status.tsx` (new) — TanStack Query `useQuery` polling `/api/v1/health` every 15 s and rendering api/db/redis pills (or the error envelope message).
  - `apps/web/src/lib/api/client.ts` (new) — base-URL resolution, `ApiError`, envelope parsing, `request<T>`, `health()`; the only `fetch` call site.
  - `apps/web/src/lib/api/types.ts` (new, generated) — `openapi-typescript` output from the live `/openapi.json`.
  - `apps/web/src/lib/api/client.test.ts` (new) — 6 `node:test` cases.
  - `apps/web/eslint.config.mjs` (new) — flat config from `eslint-config-next/core-web-vitals` + the fetch ban.
  - `apps/web/next.config.ts` — `/api/v1/:path*` rewrite to the trusted internal API URL.
  - `apps/web/tsconfig.json` — `@/*` → `./src/*`, `allowImportingTsExtensions`.
  - `apps/web/package.json` — added `test` and `api:types` scripts.
  - `apps/web/app/*` (deleted) — replaced by `src/app`.
- verified:
  - `pnpm install` → `Already up to date`, exit 0.
  - `pnpm lint` → exit 0, 0 errors (a temporary `fetch()` file produced exactly one error, then was removed).
  - `pnpm typecheck` → `next typegen` ok, `tsc --noEmit` exit 0.
  - `pnpm build` → compiled + TypeScript + static pages ok, exit 0.
  - `pnpm test` → `pass 6`, `fail 0`.
  - `pnpm api:types` twice → identical SHA-256 `523D56E…BFB848` both times.
  - `docker compose up -d --build web` → web `Up` on 3000; `GET /` → 200; browser shows `API ok / DB ok / REDIS ok` and the network log shows `GET http://localhost:3000/api/v1/health → 200` (the rewrite proxy), no console errors.
  - `curl http://localhost:3000/api/v1/health` → `{"status":"ok","db":"ok","redis":"ok"}`.
- issues:
  - The first `pnpm lint` had one warning (`import/no-anonymous-default-export`) from the config file itself; fixed by assigning the array before `export default`.
  - `eslint-config-next` must stay 9.x-compatible; no dependency changes were needed.
  - No Prisma/tRPC/NextAuth, no component library, no extra state library — as scoped.
- next: T-013 (upload UI) and T-014 (OpenAPI → TS types wiring) build on this client; T-040 the report page.

## Blocker

## Manager diagnosis

## Manager review
