# CLAUDE.md — Repository Rules for AI Agents

Follow these rules strictly whenever working in `manus-platform`.

## 1. Mandatory Reading Order Before Editing
1. `docs/plan/PROGRESS.md` — current stage, batch pointer, and file status.
2. `docs/plan/MANIFEST.md` & `docs/plan/manifest.json` — canonical 961-file registry and dependency DAG.
3. `docs/plan/CONTRACTS.md` — shared schemas, events, protocol ports, error codes, and REST/SSE DTOs.
4. `docs/plan/DECISIONS.md` & `docs/plan/GLOSSARY.md` — confirmed ADRs and naming conventions.
5. `docs/plan/BATCHES.md` — batch prerequisites and exit criteria.

## 2. Hard Constraints
- **Never create files outside `docs/plan/manifest.json`.** Every source, test, config, or doc file must match its manifested path, layer, and batch.
- **Keep files modular (`< 300 LOC`, `< 250 LOC` for `packages/contracts-ts`).**
- **Preserve strict dependency layering** (enforced by `.importlinter` and ESLint boundaries):
  - `apps/*` → `agent_core` → (`tools`, `llm`, `context`, `sandbox`) → (`security`, `db`, `observability`, `config`) → `contracts`
  - `packages/contracts` is the bottom layer and must never import any other repo package.
  - `apps/api` must never import `packages/agent_core` (enqueue via Redis Streams only).
  - `packages/tools` must never import `packages/agent_core` or `apps/api` (use Protocol ports in `packages/contracts/tool.py`).
  - `packages/sandbox/toolserver/*` must never import `packages/db` or `packages/config/secrets`.
- **Keep TypeScript contracts in sync**: `@agent/contracts` (`packages/contracts-ts`) must match `packages/contracts` and `docs/plan/CONTRACTS.md` 1:1 (generated/checked via `scripts/gen_ts_types.py`).

## 3. Confirmed Security & Product Invariants
- **Sandbox**: `SANDBOX_PROVIDER=docker` (hardened: non-root, `cap_drop=ALL`, seccomp, RO rootfs) by default; `SandboxProvider` remains pluggable. Never mount `docker.sock` in multi-tenant production workers.
- **Web Search**: Self-hosted SearXNG (`searxng` → `brave` → `tavily` → `serper`, plus optional `ddg` fallback). `SEARXNG_URL` is **admin-only config**; never expose `searxng_url` in `WebSearchArgs`, API requests, prompts, or sandbox env/secrets. Wrap external content with `<tool_result untrusted="true">`.
- **Auth & Locale**: Multi-user + OAuth + Quota enforced from the start (`DEV_SINGLE_USER_BYPASS=true` only for Phase 1 CLI/local dev). UI default locale is `th` with `en` switch (100% key parity).
- **Cost Guard**: Default task limits are `$1.00 USD / 80 steps / 1800s` (warn at `80%`/`95%`, stop at `100%`).

## 4. Naming & Typing Conventions
- **Python**: `snake_case.py`, strict type annotations (`mypy --strict`, `ruff`), `Decimal` for `Money` (reject `float`), `FileRef.path` relative under `/workspace`. Unit tests: `tests/unit/<pkg>/test_<name>.py`, functions `test_<behavior>_when_<condition>`.
- **TypeScript**: Components `PascalCase.tsx`, hooks/stores/lib `kebab-case.ts`, strict `tsconfig` (`strict: true`, `noUncheckedIndexedAccess: true`).

## 5. Standard Verification Commands
```bash
# Manifest & architecture checks
python scripts/check_manifest.py
lint-imports

# Python lint, typecheck & tests
ruff check .
mypy packages apps
pytest -m unit

# TypeScript / Web workspace checks
pnpm --filter @agent/contracts run build
pnpm lint
pnpm typecheck
pnpm test
```
