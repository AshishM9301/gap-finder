FROM node:24-alpine

ENV NEXT_TELEMETRY_DISABLED=1

# Exact pnpm version (matches the lockfile's lockfileVersion and the local toolchain).
RUN npm install --global pnpm@11.3.0

WORKDIR /app

COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .
# The browser's API origin for uploads and the SSE stream. Next **inlines** NEXT_PUBLIC_* when the
# image is built, so this has to be a build arg - setting it at runtime does nothing. Left unset,
# the bundle keeps its http://localhost:8000 fallback, which is right when the browser runs on the
# app's own host (the product's posture). A remote deployment builds with:
#     --build-arg NEXT_PUBLIC_API_URL=https://gap.example.com
# scripts/release.ps1 passes it automatically when the env sets NEXT_PUBLIC_API_URL.
ARG NEXT_PUBLIC_API_URL
RUN pnpm build

EXPOSE 3000

CMD ["pnpm", "start"]
