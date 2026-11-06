FROM node:24-alpine

ENV NEXT_TELEMETRY_DISABLED=1

# Exact pnpm version (matches the lockfile's lockfileVersion and the local toolchain).
RUN npm install --global pnpm@11.3.0

WORKDIR /app

COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .
RUN pnpm build

EXPOSE 3000

CMD ["pnpm", "start"]
