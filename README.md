# Manus-Style Autonomous AI Agent Platform

A general-purpose autonomous AI agent platform built with a **Plan → Act → Observe → Reflect** architecture, asynchronous execution inside isolated Linux sandboxes, real-time SSE + timeline replay observability, and human-in-the-loop safety controls.

## Architecture Overview

```mermaid
flowchart LR
    UI["Web UI (Next.js 15 · th/en)"] -->|"REST + SSE"| API["API Gateway (FastAPI)"]
    CLI["CLI (Phase 1 Dev)"] -->|"In-Process"| CORE["Agent Core"]
    API -->|"PostgreSQL / S3 / Redis Streams"| WRK["Agent Worker"]
    WRK --> CORE
    CORE -->|"Context / LLM / Tools"| SBX["Sandbox (Hardened Docker / Pluggable)"]
    CORE -->|"Admin-only SEARXNG_URL + Fallback"| SRX["Self-Hosted SearXNG"]
```

### Key Architectural Defaults
- **Sandbox**: Hardened local/dev Docker first (`SANDBOX_PROVIDER=docker`: non-root, `cap_drop=ALL`, seccomp, read-only rootfs) behind a pluggable `SandboxProvider` protocol (optional E2B/Fly remote providers later).
- **Web Search**: Self-hosted SearXNG JSON API via admin-only `SEARXNG_URL` (`searxng` → `brave` → `tavily` → `serper` + optional `ddg` fallback). End users and tool arguments cannot override `SEARXNG_URL`.
- **Auth & Locale**: Multi-user + OAuth (Google/GitHub PKCE) + Quota enforced from the start (`DEV_SINGLE_USER_BYPASS=true` only for Phase 1 CLI/local dev); UI defaults to Thai (`th`) with English (`en`) switcher.
- **Cost Guard**: Default task budget is **`$1.00 USD / 80 steps / 1800s (30 min)`** with warnings at `80%` and `95%` and hard stop at `100%`.
- **Cloud-Agnostic Deployment**: Docker Compose (`infra/docker-compose.yml`), Lightning AI Studio (`infra/lightning/start.sh`), and Render (`infra/render/render.yaml`).

## Quickstart

```bash
# 1. Start local infrastructure (Postgres, Redis, MinIO, SearXNG)
make up

# 2. Run database migrations
make migrate

# 3. Start API, worker, and web dev servers
make dev
```

For workspace tooling setup:

```bash
# Install Node/TypeScript workspace dependencies
pnpm install

# Build shared TypeScript contracts (@agent/contracts)
pnpm --filter @agent/contracts run build
```

## Project Structure

```text
apps/
  api/                  # FastAPI gateway (REST + SSE, never imports agent_core)
  worker/               # Async Redis Streams consumer & task execution worker
  cli/                  # Phase 1 local CLI client
  web/                  # Next.js 15 App Router frontend (th/en, 2-pane live + replay)
packages/
  contracts/            # Python Pydantic v2 contracts & Protocol ports (bottom layer)
  contracts-ts/         # TypeScript @agent/contracts package (mirrored from CONTRACTS.md)
  config/               # Typed settings, limits, model catalog, secrets
  db/                   # SQLAlchemy 2 async models, repositories, Alembic migrations
  llm/                  # Model routing, converters, retry, breaker, prompt cache
  security/             # Path guard, SSRF guard, injection detector, secret scrubber, JWT
  sandbox/              # SandboxManager, DockerProvider, optional E2B/Fly, toolserver
  tools/                # 18+ tools (shell, files, browser, web_search, python, orchestration)
  context/              # Token budget, pair-preserving history window, compaction, offload
  agent_core/           # State machine, planner, reflector, loop detector, subagents
  observability/        # structlog, OpenTelemetry, metrics, cost tracking, Sentry
evals/                  # 25 deterministic/live evaluation tasks & graders
infra/                  # Docker Compose, SearXNG settings, Lightning AI, Render, Grafana
scripts/                # Manifest checker, TS type generator, LOC report, ops utilities
tests/                  # Unit, integration, security, chaos, and load tests
docs/                   # Stage 1 plan documents, guides, runbooks, security docs
```

## Documentation

- [Vision & Milestones](docs/plan/00-vision.md)
- [Architecture & Threat Model](docs/plan/01-architecture.md)
- [Contracts & Versioning](docs/plan/CONTRACTS.md)
- [File Manifest — Base 961 files](docs/plan/MANIFEST.md) · Ext1 1,449 files · Ext2 1,816 files
- [Execution Batches (B01–B502)](docs/plan/BATCHES.md)
- [Architecture Decision Records](docs/plan/DECISIONS.md)
- [Glossary & Naming](docs/plan/GLOSSARY.md)
- [Risk Register](docs/plan/05-risks.md)
- [Test Strategy](docs/plan/06-test-strategy.md)
- [Acceptance Checklists](docs/plan/07-acceptance.md)
- [AI Coding Rules](CLAUDE.md) · [Contributing Guide](CONTRIBUTING.md)
