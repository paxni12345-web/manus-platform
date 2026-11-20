# Local Development Guide

This guide walks through setting up **Manus Platform** from scratch on a local workstation, running the core backing services with Docker Compose, verifying self-hosted SearXNG JSON search, and running both the Phase 1 CLI and full async web/worker stack.

---

## 1. Prerequisites

| Tool | Minimum Version | Purpose |
|---|---|---|
| Python | 3.12+ | Backend services (`apps/api`, `apps/worker`, `apps/cli`, `packages/*`) |
| `uv` | Latest | Fast virtual environment & dependency management |
| Node.js | 22+ | Next.js 15 frontend (`apps/web`) & `@agent/contracts` |
| `pnpm` | 10.6.5+ | TypeScript monorepo workspace manager |
| Docker & Compose v2 | Docker 24+ | Backing services (`postgres`, `redis`, `minio`, `searxng`) & hardened `SANDBOX_PROVIDER=docker` |
| GNU Make | 4.x | Standard workflow targets (`Makefile`) |

---

## 2. Environment Configuration

Copy the template and configure local values:

```bash
cp .env.example .env
```

Key local development defaults (see `.env.example` and `packages/config/settings.py`):

| Variable | Local Value | Notes |
|---|---|---|
| `APP_ENV` | `development` | Enables dev defaults; `production`/`staging` forbid auth bypass |
| `DEV_SINGLE_USER_BYPASS` | `true` | **Phase 1 CLI & local dev ONLY.** Rejected when `APP_ENV` is `staging` or `production` |
| `DEFAULT_LOCALE` / `NEXT_PUBLIC_DEFAULT_LOCALE` | `th` | UI defaults to Thai (`th`) with an English (`en`) switcher |
| `SANDBOX_PROVIDER` | `docker` | Hardened local Docker default (`docker \| e2b \| fly`) |
| `SEARXNG_URL` | `http://localhost:8080` (host CLI) or `http://searxng:8080` (Compose) | **Admin-only** config; never passed to sandboxes or user inputs |
| `DEFAULT_TASK_BUDGET_USD` | `1.00` | Cost Guard default (`$1.00 USD / 80 steps / 1800s`) |
| `DEFAULT_TASK_MAX_STEPS` | `80` | Cost Guard step cap |
| `DEFAULT_TASK_MAX_SECONDS` | `1800` | Cost Guard 30-minute wall-clock cap |

Set at least one LLM key (`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or `OPENAI_API_KEY`) for live runs, plus local credentials for `POSTGRES_PASSWORD`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `JWT_SECRET`, `SANDBOX_TOKEN_SECRET`, and `SEARXNG_SECRET_KEY` (e.g., `openssl rand -hex 32`).

> [!IMPORTANT]
> Never commit `.env` or real API keys. Unit tests and mock/replay evals run without external LLM or search credentials using `MockProvider`, `ReplayProvider`, `FakeSandboxProvider`, and `respx`.

---

## 3. Install Dependencies & Build Shared Contracts

### Python environment

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

### TypeScript workspace (`@agent/contracts` + `apps/web`)

```bash
pnpm install
pnpm --filter @agent/contracts run build
```

Verify contract parity between Python (`packages/contracts`) and TypeScript (`packages/contracts-ts`):

```bash
.venv/bin/python scripts/gen_ts_types.py --check
```

---

## 4. Build the Hardened Sandbox Image

Local tasks execute inside an isolated container built from `packages/sandbox/image/Dockerfile` (non-root user, `cap_drop=ALL`, `seccomp.json`, read-only rootfs, Thai fonts `Noto Sans Thai` + `Sarabun`, Playwright, Python/Node tooling):

```bash
make sandbox-image
```

This tags `manus-sandbox:latest`, matching `SANDBOX_DOCKER_IMAGE`.

---

## 5. Start Backing Services & Verify SearXNG

Start PostgreSQL 16, Redis 7, MinIO (+ bucket initialization), and self-hosted SearXNG:

```bash
make up
```

`infra/searxng/settings.yml` configures `search.formats: [html, json]`, `server.limiter: false`, and `server.public_instance: false`. Confirm that SearXNG responds with JSON before running search tasks:

```bash
curl -fsS "http://127.0.0.1:8080/search?q=ping&format=json" | head -c 400
```

Run database migrations and load development seed data:

```bash
make migrate
make seed
```

---

## 6. Run the Platform

### Option A: Full Stack via Docker Compose (API + Worker + Web)

```bash
make dev
```

This combines `infra/docker-compose.yml` and `infra/docker-compose.override.yml`:
- Binds Postgres (`5432`), Redis (`6379`), MinIO (`9000`/`9001`), SearXNG (`8080`), API (`8000`), and Web (`3000`) to `127.0.0.1` / local dev ports.
- Enables hot reload for `apps/api` and `apps/web`.
- Mounts `/var/run/docker.sock` **only** in `infra/docker-compose.override.yml` so local `DockerProvider` can launch sandbox containers. Multi-tenant production (`infra/docker-compose.yml` alone) strictly prohibits mounting `docker.sock` on the worker.

Check health endpoints once started:

```bash
curl -fsS http://localhost:8000/healthz
curl -fsS http://localhost:8000/readyz
```

### Option B: Phase 1 CLI (In-Process Dev Loop)

With `DEV_SINGLE_USER_BYPASS=true` in `.env`, you can run single-task execution directly from the terminal:

```bash
.venv/bin/python -m apps.cli.main run "Write a Python script to find primes 1-1000 and save to primes.txt" --mode fast --budget 1.0
```

---

## 7. Cloud-Agnostic Deployment Topologies (Reference)

While Docker Compose is the primary local workflow, the codebase supports three cloud-agnostic targets without vendor lock-in:

1. **Docker Compose (`infra/docker-compose.yml`)**: Self-hosted VPS / local dev with `SANDBOX_PROVIDER=docker` and optional SearXNG container (`:8080`).
2. **Lightning AI Studio (`infra/lightning/start.sh`)**: Single-Studio supervisor launching API (`:8000`), Worker, Web (`:3000`), and optional internal SearXNG on `:8099` (`ENABLE_SEARXNG=true`, `SEARXNG_PORT=8099`, `SEARXNG_BIND_ADDRESS=127.0.0.1`).
   - **Non-Docker Fallback Note**: Lightning AI Studios do not provide a Docker daemon. Use a remote `SandboxProvider` (`e2b` or `fly`, or a remote TLS `DOCKER_HOST`) for multi-tenant isolation, or set `ALLOW_LOCAL_SUBPROCESS_FALLBACK=true` strictly for single-user dev (rejected when `APP_ENV=production`).
3. **Render (`infra/render/render.yaml`)**: Managed Postgres + Redis + API + Worker + Web blueprint with `sync: false` secrets, external admin-only `SEARXNG_URL` (or fallback search APIs), and optional remote `SandboxProvider`.

See [Sandbox Providers](sandbox-providers.md) for detailed configuration.

---

## 8. Daily Verification Commands

Run these gates before opening a pull request:

```bash
make manifest      # Validate docs/plan/manifest.json DAG & layers
make lint          # ruff check, lint-imports, pnpm lint
make typecheck     # mypy --strict (packages & apps) + pnpm typecheck
make test          # pytest -m unit + vitest run
.venv/bin/python scripts/loc_report.py --strict   # Enforce <= 300 LOC per file
```

Additional test suites:

```bash
make test-int      # Integration tests (Postgres, Redis, MinIO, Docker roundtrip)
make test-e2e      # Playwright E2E (Desktop Chromium & Mobile iPhone 13)
make eval          # Deterministic mock 25-task agent eval suite
```
