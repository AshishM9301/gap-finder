# T-005 · Web scaffold (T3-style) + typed API client

- status: done
- quest: Q0
- depends: T-002
- owner: s-20261106-1950
- updated: 2026-11-06 21:49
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

### 2026-11-06 · manager s-20261106-2149
- verdict: **accepted** — this closes **Q0**.
- checked: all eight `## Done when` checks re-run by the manager.
  - `cd apps/web && pnpm install` → `Already up to date`, exit 0.
  - `pnpm lint` → exit 0, 0 errors. `pnpm typecheck` → `next typegen` ok + `tsc --noEmit` exit 0.
    `pnpm build` → `✓ Compiled successfully`, `Finished TypeScript`, 3 static pages, exit 0.
    `pnpm test` → `ℹ pass 6 / ℹ fail 0`.
  - **`pnpm api:types` twice** → exit 0 both times, and the SHA-256 of `src/lib/api/types.ts` was
    `523D56EA…DCFB848` before, after run 1 and after run 2 — **deterministic and byte-identical to
    the committed file**, so `git status` shows no diff.
  - **The ESLint ban really works.** The manager added a temporary `src/components/__lint_probe.tsx`
    containing a `fetch(` call: `pnpm lint` → **1 error**, `fetch() lives only in
    src/lib/api/client.ts. Add a typed call there instead.` (`no-restricted-syntax`), exit 1. The
    probe was removed and lint returned to exit 0 — the working tree is clean.
  - `docker compose up -d --build web` → web `Up` on 3000. `GET /` → **200**, and the served HTML
    contains `gap-finder` **and** the `API status` panel (with its `Checking…` loading state).
  - **The rewrite proxy works**: `GET http://localhost:3000/api/v1/health` → **200**
    `{"status":"ok","db":"ok","redis":"ok"}`, and a 404 through the same proxy keeps the envelope
    (`{"error":{"code":"not_found","message":"Not Found"}}`).
- notes:
  - **The proxy design is right.** The browser calls the API **same-origin** (`resolveBaseUrl()`
    returns `""` in the browser), so the API origin never reaches the bundle and there is no CORS
    preflight; server-side code uses the trusted `API_INTERNAL_URL`. The rewrite destination comes
    **only** from the environment — `next.config.ts` never reads `host` or `x-forwarded-host`, which
    is the rule the brief set.
  - **The generated types are real.** `HealthResponse` in `types.ts` is generated from the live
    spec and carries the literal types `status: "ok"`, `db: "ok"`, `redis: "ok"`. The built client
    chunk contains the `/api/v1/health` call, and `QueryClientProvider` is in the bundle.
  - **One check I could not run myself:** no browser is attached to this session, so the manager
    could not watch the pills paint. The manager verified every step the rendering depends on —
    the served shell, the same-origin call the browser makes, the generated response type, the
    component that renders `data.status`/`data.db`/`data.redis`, and the error path (the component
    shows the API's own `code: message`, not a generic string). The worker reported the painted
    result in a browser.
  - **Environment note, not a defect:** the Docker Desktop engine was **stopped** when the manager
    began, which made `pnpm api:types` fail with `ECONNREFUSED` — a false alarm that looks like a
    broken script. The manager started Docker Desktop (per-user install at
    `%LOCALAPPDATA%\Programs\DockerDesktop`) and the check passed unchanged. Recorded in
    `docs/SETUP.md` §9 so the next session does not chase it.
  - **Scope held:** no Prisma, no tRPC, no NextAuth, no component library, no extra state library
    (`@tanstack/react-query` only). The app shell is a shell — no upload UI (T-013), no report page
    (T-040).
- next: **Q0 is complete.** Q1 opens: **T-010** (session lifecycle) → **T-011** (document upload) →
  **T-012** (delete-on-leave), with **T-013** (web upload UI) and **T-014** (typed client wiring)
  alongside. T-014 depends on this task's `client.ts` and `types.ts`.
