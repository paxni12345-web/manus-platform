# Contributing to Manus Platform

Thank you for contributing. This repository follows a strict manifest-driven architecture (`docs/plan/MANIFEST.md`).

## Branch & Commit Conventions
- **Branches**: `feat/<scope>`, `fix/<scope>`, `docs/<scope>`, `refactor/<scope>`, `test/<scope>`
- **Commits**: [Conventional Commits](https://www.conventionalcommits.org/), e.g.:
  - `feat(contracts): add task transition guards`
  - `fix(tools): handle SearXNG format=json disabled error`
  - `docs(plan): update batch status`

## Local Development Setup
```bash
# Start Postgres, Redis, MinIO, and SearXNG
make up

# Run DB migrations and seed dev data
make migrate

# Start local dev services
make dev

# Install TS workspace dependencies and build @agent/contracts
pnpm install
pnpm --filter @agent/contracts run build
```

## Pull Request Checklist
- [ ] Every added/modified file is registered in `docs/plan/manifest.json` (`python scripts/check_manifest.py` exits `0`).
- [ ] All source files obey layer boundaries (`lint-imports`) and stay under 300 LOC (`< 250` LOC for `packages/contracts-ts`).
- [ ] Python checks pass: `ruff check .`, `mypy packages apps`, `pytest -m unit`.
- [ ] TypeScript checks pass: `pnpm lint`, `pnpm typecheck`, `pnpm test`.
- [ ] No real network calls in unit tests (use `MockProvider`, `FakeSandboxProvider`, or `respx`).
- [ ] Security boundaries preserved: no `SEARXNG_URL` overrides or secret leakage, path traversal & SSRF guards intact, `th.json`/`en.json` keys 100% matched.

## Developer Guides
- [Local Development Guide](docs/guides/local-dev.md)
- [Adding a New Tool](docs/guides/add-a-tool.md)
- [Adding an LLM Provider](docs/guides/add-an-llm-provider.md)
- [Sandbox Providers (Docker / E2B / Fly)](docs/guides/sandbox-providers.md)
- [Writing & Evaluating Agent Prompts](docs/guides/writing-agent-prompts.md)
- [Contracts Reference](docs/plan/CONTRACTS.md) · [Architecture Decisions](docs/plan/DECISIONS.md) · [Test Strategy](docs/plan/06-test-strategy.md)
