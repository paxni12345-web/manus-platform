# ==============================================================================
# Manus Platform — Production Next.js 15 Web UI Image (B49)
# ==============================================================================
# Multi-stage pnpm workspace build -> standalone Next.js server as non-root user.

FROM node:26-alpine AS base

ENV PNPM_HOME="/pnpm" \
    PATH="/pnpm:$PATH" \
    NEXT_TELEMETRY_DISABLED=1

RUN corepack enable && corepack prepare pnpm@10.6.5 --activate

FROM base AS deps
WORKDIR /app

COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY packages/contracts-ts/package.json ./packages/contracts-ts/package.json
COPY packages/ui/package.json ./packages/ui/package.json
COPY apps/web/package.json ./apps/web/package.json

RUN pnpm install --frozen-lockfile && \
    mkdir -p /app/packages/contracts-ts/node_modules /app/packages/ui/node_modules /app/apps/web/node_modules

FROM base AS builder
WORKDIR /app

ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ARG NEXT_PUBLIC_DEFAULT_LOCALE=th
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL} \
    NEXT_PUBLIC_DEFAULT_LOCALE=${NEXT_PUBLIC_DEFAULT_LOCALE}

COPY --from=deps /app/node_modules ./node_modules
COPY --from=deps /app/packages/contracts-ts/node_modules ./packages/contracts-ts/node_modules
COPY --from=deps /app/packages/ui/node_modules ./packages/ui/node_modules
COPY --from=deps /app/apps/web/node_modules ./apps/web/node_modules
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY packages/contracts-ts ./packages/contracts-ts
COPY packages/ui ./packages/ui
COPY apps/web ./apps/web

RUN pnpm --filter @agent/contracts run build && \
    pnpm --filter @agent/web run build && \
    mkdir -p /app/apps/web/public

FROM node:26-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

RUN addgroup --system --gid 10001 nodejs && \
    adduser --system --uid 10001 nextjs

COPY --from=builder --chown=nextjs:nodejs /app/apps/web/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/apps/web/.next/static ./apps/web/.next/static
COPY --from=builder --chown=nextjs:nodejs /app/apps/web/public ./apps/web/public

USER nextjs

EXPOSE 3000

CMD ["node", "apps/web/server.js"]
