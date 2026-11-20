# BATCHES — แผนการทำงานแบบ Batch (B01–B50) ตามลำดับ Dependency

> **เอกสารแผน Stage 1 (`BATCHES.md`)** · ครอบคลุมครบทั้ง 50 batches และ 961 ไฟล์จาก [MANIFEST.md](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/MANIFEST.md)
> หมายเหตุ: `B01` (70) และ `B03` (81) และ `B47` (58) รวบรวมโมดูลที่ผูก batch เดียวกันในไฟล์ 3–4 (เช่น `contracts` B01, `db`+`observability` B03, `evals`+`25 tasks` B47) เพื่อคงเลข batch ตรงตามตาราง MANIFEST ส่วน batch อื่นแบ่งละเอียดช่วง 4–38 ไฟล์ตาม topological order

## สรุปตาราง 50 Batches

| Batch | ชื่อชุดงาน (Scope) | ไฟล์ | Prerequisites | Parallel With | Exit Criteria (ตรวจได้จริง) |
|---|---|---:|---|---|---|
| `B01` | Contracts & Root Docs/Workspace | 70 | - | - | pytest tests/unit/contracts ผ่าน 100%, tsc build @agent/contracts ผ่าน |
| `B02` | Config, Dev Compose (incl. SearXNG), CI & Tooling Scripts | 33 | B01 | - | make up (postgres/redis/minio/searxng), check_manifest.py, ruff/mypy/import-linter ผ่าน |
| `B03` | Database Models, Repos, Migrations & Observability | 81 | B02 | - | alembic upgrade/downgrade ผ่าน, concurrent event seq test ผ่าน, readiness health check ผ่าน |
| `B04` | LLM Core, Message/Schema Converters & Providers | 25 | B03 | B06 | MockProvider + ReplayProvider + Anthropic/Gemini/OpenAI-compat unit tests ผ่าน |
| `B05` | LLM Router, Fallback Chain, Retry, Breaker, Cache & Client | 25 | B04 | B06 | LLMClient integration test (fallback + rate-limit + cache breakpoints) ผ่าน |
| `B06` | Security Guardrails (Path, Command, SSRF, Injection, Scrub, JWT) | 35 | B02, B03 | B04, B05 | ชุดโจมตี path traversal / SSRF / injection / secret scrubber ผ่าน 100% |
| `B07` | Sandbox Base Providers, Docker-Local Primary Provider, Resource Limits & Image | 13 | B06 | - | Docker-local (SANDBOX_PROVIDER=docker) sandbox image build ผ่าน และ container รันด้วย non-root + seccomp + RO rootfs |
| `B08` | Sandbox Manager (Docker-Local Default), Lifecycle, Auth Tokens & HTTP Client | 12 | B03, B07 | - | Lazy create (Docker-local priority) + single-sandbox-per-task concurrency test ผ่าน |
| `B09` | Tool Server (Docker-Local Runtime) & Tools Base Registry/Executor | 38 | B08 | - | ToolExecutor timeout/offload + ToolServer path_guard/pty tests บน Docker-local ผ่าน |
| `B10` | Core Shell & File Tools (shell_*, file_*) + Docker-Local Roundtrip | 37 | B09 | - | pytest tests/unit/tools/shell_* tests/unit/tools/file_* + test_sandbox_docker_roundtrip (Docker-local priority) ผ่าน |
| `B11` | Agent Core State, Machine, Modes, Budget, Checkpointer & Emitter | 16 | B03, B06 | - | State transition, budget cap, atomic event emitter, checkpoint save/load tests ผ่าน |
| `B12` | Agent Core Planner, Reflector, Loop Detector, Dispatcher & Prompts | 25 | B05, B10, B11 | - | Planner/reflector/loop-detector/tool-dispatcher unit tests ผ่าน |
| `B13` | Agent Core StepRunner, Loop, Runtime & CLI App | 12 | B12 | - | agent run 'เขียนสคริปต์ Python หา prime 1-1000 แล้วบันทึกผลลง primes.txt' สำเร็จ |
| `B14` | Deterministic LLM Scripts & Sample Fixtures | 4 | B13 | B15 | Simple/research/approval deterministic fixture runs ผ่าน |
| `B15` | Context Token Budget, History Window & Cache Prompt Layout | 6 | B05 | B13, B14 | Pair-preserving window test + deterministic prefix layout test ผ่าน |
| `B16` | Context Compactor, Summarizer, Dedupe & Result Pruner | 8 | B15 | - | Compaction >70% ลด token ตามเป้าโดยคง goals/plan/files/errors ครบ |
| `B17` | Context Notes Manager, File Offload, Relevance & Serializer | 9 | B16 | - | Notes/offload/checkpoint state migration roundtrip tests ผ่าน |
| `B18` | API Middleware/SSE/Queue Publisher & Worker Streams/Lock/Bus | 32 | B03, B06 | - | Redis Streams XREADGROUP/XAUTOCLAIM + fencing lock + SSE framing tests ผ่าน |
| `B19` | API Core Routers & Worker Runner/Consumer/Heartbeat | 29 | B13, B17, B18 | - | POST /v1/tasks -> worker consume -> SSE live stream end-to-end ผ่าน |
| `B20` | Worker Crash Recovery, Shutdown, Reaper & API Integration Suite | 10 | B19 | - | test_worker_resume (kill -9), test_sse_reconnect, test_event_ordering ผ่าน 100% |
| `B21` | Tool Server Browser (Playwright/DOM/Frames) & Python Runner | 12 | B09 | - | DOM snapshot stable index, screenshot rate-limit, python_runner artifact tests ผ่าน |
| `B22` | Web Search Providers (SearXNG Primary + Brave/Tavily/Serper), HTML Cleaner & Fetch | 20 | B09, B06 | B21 | SearXNG JSON primary + fallback chain + web_fetch SSRF block + untrusted wrapper tests ผ่าน |
| `B23` | Browser Tools (navigate, view, click, type, scroll, key, console) | 32 | B21, B22 | - | 7 browser tool suites + fixture web tests (table/form/injection) ผ่าน |
| `B24` | Python Exec, Expose Port & Deploy Site Tools | 12 | B21 | B23 | python_exec + expose_port expiry + deploy_site approval gate tests ผ่าน |
| `B25` | Agent Core Parallel Executor, Approval Gate, Inbox & Verifier | 13 | B13, B24 | - | Read-only parallelization, approval expire/resolve, inbox injection, verifier tests ผ่าน |
| `B26` | Agent Orchestration Tools (todo_update, ask_user, notify, subagent, finish) | 20 | B25 | - | todo_update invariant, ask_user pause/resume, finish_validator tests ผ่าน |
| `B27` | Subagent Manager, Roles, Prompts & Approval/Subagent Integration | 9 | B26 | - | test_approval_flow + test_subagent_flow (depth<=2, parallel<=4, cost rollup) ผ่าน |
| `B28` | Web Config, Design Tokens, i18n (th/en), API/SSE Clients & Stores | 31 | B01, B19 | B39 | vitest event-reducer, sse-client, api-client refresh, th/en key parity ผ่าน |
| `B29` | Web AppShell, Sidebar, TopBar, Theme/Lang, MobileNav & UI Primitives | 22 | B28 | B39 | AppShell desktop/mobile layout & focus-order Vitest suites ผ่าน |
| `B30` | Web Auth Pages/OAuth Forms & Core Task/Media/Scroll Hooks | 13 | B29 | B40 | LoginForm, OAuthButtons, auto-scroll hooks Vitest suites ผ่าน |
| `B31` | Web Chat Panel, Virtualized MessageList, Composer (IME) & Uploads | 16 | B30 | B40 | 1,000-row virtualization, markdown XSS sanitize, Thai IME Composer tests ผ่าน |
| `B32` | Web Plan Panel, Todo Rows, TaskStatusBadge & BudgetMeter | 8 | B31 | B41 | Live plan_updated rendering + 80%/95% budget color thresholds tests ผ่าน |
| `B33` | Web Computer Views (Terminal, Browser, ToolCall, Files, Preview) + Stream | 12 | B32 | B41 | use-task-stream SSE reconnect + Terminal ANSI + strict iframe sandbox tests ผ่าน |
| `B34` | Web File Tree & Viewers (Markdown, Code, PDF, Deliverable Download) | 14 | B33 | B42 | XSS filter, lazy PDF viewer, signed URL refresh tests ผ่าน |
| `B35` | Web ComputerPanel, TimelineScrubber, Takeover, AskUser & Approval Cards | 13 | B34 | B42 | Live <-> replay scrubber toggle + ask_user/approval interaction tests ผ่าน |
| `B36` | Web Home, Task List/History, NewTaskDialog & 2-Pane Task Page | 13 | B35 | - | TaskList infinite scroll + NewTaskDialog validation Vitest suites ผ่าน |
| `B37` | Web Settings, API Keys Table, Usage Chart & Public Share Replay Page | 13 | B36 | - | Secret shown-once dialog, accessible chart table, share replay tests ผ่าน |
| `B38` | Web Playwright E2E Suite (Desktop Chromium & Mobile iPhone 13) | 5 | B37, B20 | - | 5/5 Playwright E2E specs ผ่าน (no horizontal overflow on mobile) |
| `B39` | API Multi-User Auth (OAuth PKCE, JWT, API Keys, /v1/me) | 14 | B19 | B28-B37 | OAuth state/PKCE, refresh reuse detection, API key one-time secret tests ผ่าน |
| `B40` | API Quota Enforcement, Usage Ledger & Redis Sliding-Window Rate Limit | 8 | B39 | B28-B37 | 429 Retry-After, concurrent/monthly quota enforcement tests ผ่าน |
| `B41` | API Billing Webhooks, Public Share Replay, Admin Kill & Notifications | 10 | B40 | B28-B37 | Admin 403 non-admin, idempotent webhook, share revoke tests ผ่าน |
| `B42` | API Uploads Scan, Signed File Downloads, Sandbox Gateway & IDOR Tests | 13 | B41 | B28-B37 | test_quota_enforcement, test_upload_download, test_authz_idor ผ่าน 100% |
| `B43` | Production Sandbox Pool (2-5 Warm), TTL Reaper & Sandbox Quotas | 6 | B08, B20 | - | Concurrent atomic pool claim + idle 15m / hard 4h / orphan reaper tests ผ่าน |
| `B44` | Workspace Snapshot/Restore, Port Scanner & Signed Port Proxy | 9 | B43 | - | tar+zstd snapshot roundtrip + port proxy expiry tests ผ่าน |
| `B45` | Remote VM Sandbox Providers (E2B & Fly Machines) | 4 | B44 | - | Mock E2B/Fly lifecycle tests ผ่าน โดย worker ไม่ต้องใช้ docker.sock |
| `B46` | Network Egress Policy Enforcement, Grafana Dashboards & Alert Rules | 6 | B45 | - | RFC1918/metadata iptables/net rules test + Grafana JSON/Prometheus alert lint ผ่าน |
| `B47` | Agent-Eval Runner, 8 Graders, 25 YAML Eval Tasks & Ops Scripts | 58 | B27, B46 | - | evals/runner.py ครบ 25 tasks (mock/replay 100%, cost<=budget) ผ่าน |
| `B48` | Full Security Suite, Security CI & Nightly Eval CI Workflows | 8 | B42, B46, B47 | - | pytest -m security (traversal, SSRF, injection, secret leak, escape, exhaustion, IDOR) ผ่าน 100% |
| `B49` | Chaos & Load Tests, Production Dockerfiles, Lightning AI, Render Blueprint & Deploy CI | 13 | B48 | - | pytest -m chaos (4/4) + Locust 200-user load criteria + Docker/Lightning/Render build ผ่าน |
| `B50` | Operational Guides, Runbooks, Threat Model, API Docs & Final DoD Sign-off | 14 | B49, B38 | - | All 8 Quality Gates & Definition of Done verified 100% |

---

## รายละเอียดไฟล์ในแต่ละ Batch (B01–B50)

### `B01` — Contracts & Root Docs/Workspace (70 files)
- **Prerequisites**: - · **Parallelizable with**: -
- **Exit Criteria**: pytest tests/unit/contracts ผ่าน 100%, tsc build @agent/contracts ผ่าน
- **Files**: `README.md`, `LICENSE`, `.gitignore`, `.editorconfig`, `package.json`, `pnpm-workspace.yaml`, `CLAUDE.md`, `CONTRIBUTING.md`, `packages/contracts/__init__.py`, `packages/contracts/version.py`, `tests/unit/contracts/test_version.py`, `packages/contracts/common.py`, `tests/unit/contracts/test_common.py`, `packages/contracts/task.py`, `tests/unit/contracts/test_task.py`, `packages/contracts/message.py`, `tests/unit/contracts/test_message.py`, `packages/contracts/step.py`, `tests/unit/contracts/test_step.py`, `packages/contracts/events/base.py`, `tests/unit/contracts/events/test_base.py`, `packages/contracts/events/lifecycle.py`, `tests/unit/contracts/events/test_lifecycle.py`, `packages/contracts/events/agent.py`, `tests/unit/contracts/events/test_agent.py`, `packages/contracts/events/tools.py`, `tests/unit/contracts/events/test_tools.py`, `packages/contracts/events/interaction.py`, `tests/unit/contracts/events/test_interaction.py`, `packages/contracts/events/union.py`, `tests/unit/contracts/events/test_union.py`, `packages/contracts/tool.py`, `tests/unit/contracts/test_tool.py`, `packages/contracts/llm.py`, `tests/unit/contracts/test_llm.py`, `packages/contracts/sandbox.py`, `tests/unit/contracts/test_sandbox.py`, `packages/contracts/files.py`, `tests/unit/contracts/test_files.py`, `packages/contracts/plan.py`, `tests/unit/contracts/test_plan.py`, `packages/contracts/checkpoint.py`, `tests/unit/contracts/test_checkpoint.py`, `packages/contracts/usage.py`, `tests/unit/contracts/test_usage.py`, `packages/contracts/errors.py`, `tests/unit/contracts/test_errors.py`, `packages/contracts/queue.py`, `tests/unit/contracts/test_queue.py`, `packages/contracts/api.py`, `tests/unit/contracts/test_api.py`, `packages/contracts-ts/package.json`, `packages/contracts-ts/tsconfig.json`, `packages/contracts-ts/src/index.ts`, `packages/contracts-ts/src/task.ts`, `packages/contracts-ts/src/events.ts`, `packages/contracts-ts/src/tool.ts`, `packages/contracts-ts/src/api.ts`, `docs/plan/00-vision.md`, `docs/plan/01-architecture.md`, `docs/plan/CONTRACTS.md`, `docs/plan/MANIFEST.md`, `docs/plan/manifest.json`, `docs/plan/BATCHES.md`, `docs/plan/PROGRESS.md`, `docs/plan/DECISIONS.md`, `docs/plan/GLOSSARY.md`, `docs/plan/05-risks.md`, `docs/plan/06-test-strategy.md`, `docs/plan/07-acceptance.md`

### `B02` — Config, Dev Compose (incl. SearXNG), CI & Tooling Scripts (33 files)
- **Prerequisites**: B01 · **Parallelizable with**: -
- **Exit Criteria**: make up (postgres/redis/minio/searxng), check_manifest.py, ruff/mypy/import-linter ผ่าน
- **Files**: `.env.example`, `Makefile`, `pyproject.toml`, `.pre-commit-config.yaml`, `.importlinter`, `packages/config/__init__.py`, `packages/config/settings.py`, `tests/unit/config/test_settings.py`, `packages/config/limits.py`, `packages/config/model_catalog.py`, `tests/unit/config/test_model_catalog.py`, `packages/config/model_catalog.yaml`, `packages/config/feature_flags.py`, `tests/unit/config/test_feature_flags.py`, `packages/config/secrets.py`, `tests/unit/config/test_secrets.py`, `infra/docker-compose.yml`, `infra/docker-compose.override.yml`, `infra/redis/redis.conf`, `infra/postgres/init.sql`, `infra/minio/init.sh`, `infra/searxng/settings.yml`, `infra/scripts/wait_for_services.sh`, `infra/scripts/migrate_and_start.sh`, `infra/scripts/healthcheck.sh`, `.github/workflows/ci.yml`, `scripts/check_manifest.py`, `tests/unit/scripts/test_check_manifest.py`, `scripts/loc_report.py`, `tests/unit/scripts/test_loc_report.py`, `scripts/gen_ts_types.py`, `tests/unit/scripts/test_gen_ts_types.py`, `scripts/make_fixtures.py`

### `B03` — Database Models, Repos, Migrations & Observability (81 files)
- **Prerequisites**: B02 · **Parallelizable with**: -
- **Exit Criteria**: alembic upgrade/downgrade ผ่าน, concurrent event seq test ผ่าน, readiness health check ผ่าน
- **Files**: `packages/db/__init__.py`, `packages/db/base.py`, `packages/db/engine.py`, `tests/unit/db/test_engine.py`, `packages/db/unit_of_work.py`, `tests/unit/db/test_unit_of_work.py`, `packages/db/models/__init__.py`, `packages/db/models/user.py`, `packages/db/models/task.py`, `packages/db/models/message.py`, `packages/db/models/event.py`, `packages/db/models/step.py`, `packages/db/models/file.py`, `packages/db/models/checkpoint.py`, `packages/db/models/sandbox.py`, `packages/db/models/usage_ledger.py`, `packages/db/models/api_key.py`, `packages/db/models/audit_log.py`, `packages/db/models/subscription.py`, `packages/db/models/approval.py`, `packages/db/repositories/__init__.py`, `packages/db/repositories/base.py`, `tests/unit/db/repositories/test_base.py`, `packages/db/repositories/user_repo.py`, `tests/unit/db/repositories/test_user_repo.py`, `packages/db/repositories/task_repo.py`, `tests/unit/db/repositories/test_task_repo.py`, `packages/db/repositories/message_repo.py`, `tests/unit/db/repositories/test_message_repo.py`, `packages/db/repositories/event_repo.py`, `tests/unit/db/repositories/test_event_repo.py`, `packages/db/repositories/step_repo.py`, `tests/unit/db/repositories/test_step_repo.py`, `packages/db/repositories/file_repo.py`, `tests/unit/db/repositories/test_file_repo.py`, `packages/db/repositories/checkpoint_repo.py`, `tests/unit/db/repositories/test_checkpoint_repo.py`, `packages/db/repositories/sandbox_repo.py`, `tests/unit/db/repositories/test_sandbox_repo.py`, `packages/db/repositories/usage_repo.py`, `tests/unit/db/repositories/test_usage_repo.py`, `packages/db/repositories/api_key_repo.py`, `tests/unit/db/repositories/test_api_key_repo.py`, `packages/db/repositories/audit_repo.py`, `tests/unit/db/repositories/test_audit_repo.py`, `packages/db/repositories/approval_repo.py`, `tests/unit/db/repositories/test_approval_repo.py`, `packages/db/migrations/alembic.ini`, `packages/db/migrations/env.py`, `packages/db/migrations/versions/0001_core_tables.py`, `tests/unit/db/migrations/versions/test_0001_core_tables.py`, `packages/db/migrations/versions/0002_events.py`, `packages/db/migrations/versions/0003_files_checkpoints.py`, `packages/db/migrations/versions/0004_sandboxes.py`, `packages/db/migrations/versions/0005_usage_plans.py`, `packages/db/migrations/versions/0006_api_keys_audit.py`, `packages/db/migrations/versions/0007_approvals.py`, `packages/db/migrations/versions/0008_rls_policies.py`, `tests/unit/db/migrations/versions/test_0008_rls_policies.py`, `packages/db/seeds/dev_seed.py`, `tests/unit/db/seeds/test_dev_seed.py`, `packages/db/seeds/plans_seed.py`, `packages/observability/__init__.py`, `packages/observability/logging.py`, `tests/unit/observability/test_logging.py`, `packages/observability/context.py`, `tests/unit/observability/test_context.py`, `packages/observability/tracing.py`, `tests/unit/observability/test_tracing.py`, `packages/observability/metrics.py`, `tests/unit/observability/test_metrics.py`, `packages/observability/cost_tracker.py`, `tests/unit/observability/test_cost_tracker.py`, `packages/observability/sentry.py`, `tests/unit/observability/test_sentry.py`, `packages/observability/health.py`, `tests/unit/observability/test_health.py`, `packages/observability/fastapi_middleware.py`, `tests/unit/observability/test_fastapi_middleware.py`, `tests/conftest.py`, `tests/fixtures/factories.py`

### `B04` — LLM Core, Message/Schema Converters & Providers (25 files)
- **Prerequisites**: B03 · **Parallelizable with**: B06
- **Exit Criteria**: MockProvider + ReplayProvider + Anthropic/Gemini/OpenAI-compat unit tests ผ่าน
- **Files**: `packages/llm/base.py`, `tests/unit/llm/test_base.py`, `packages/llm/errors.py`, `tests/unit/llm/test_errors.py`, `packages/llm/registry.py`, `tests/unit/llm/test_registry.py`, `packages/llm/message_builder.py`, `tests/unit/llm/test_message_builder.py`, `packages/llm/tool_schema_converter.py`, `tests/unit/llm/test_tool_schema_converter.py`, `packages/llm/response_parser.py`, `tests/unit/llm/test_response_parser.py`, `packages/llm/streaming.py`, `tests/unit/llm/test_streaming.py`, `packages/llm/providers/__init__.py`, `packages/llm/providers/anthropic.py`, `tests/unit/llm/providers/test_anthropic.py`, `packages/llm/providers/gemini.py`, `tests/unit/llm/providers/test_gemini.py`, `packages/llm/providers/openai_compat.py`, `tests/unit/llm/providers/test_openai_compat.py`, `packages/llm/providers/mock.py`, `tests/unit/llm/providers/test_mock.py`, `packages/llm/providers/replay.py`, `tests/unit/llm/providers/test_replay.py`

### `B05` — LLM Router, Fallback Chain, Retry, Breaker, Cache & Client (25 files)
- **Prerequisites**: B04 · **Parallelizable with**: B06
- **Exit Criteria**: LLMClient integration test (fallback + rate-limit + cache breakpoints) ผ่าน
- **Files**: `packages/llm/__init__.py`, `packages/llm/router.py`, `tests/unit/llm/test_router.py`, `packages/llm/routing_policy.py`, `tests/unit/llm/test_routing_policy.py`, `packages/llm/fallback_chain.py`, `tests/unit/llm/test_fallback_chain.py`, `packages/llm/retry.py`, `tests/unit/llm/test_retry.py`, `packages/llm/circuit_breaker.py`, `tests/unit/llm/test_circuit_breaker.py`, `packages/llm/rate_limiter.py`, `tests/unit/llm/test_rate_limiter.py`, `packages/llm/token_counter.py`, `tests/unit/llm/test_token_counter.py`, `packages/llm/cost_calculator.py`, `tests/unit/llm/test_cost_calculator.py`, `packages/llm/prompt_cache.py`, `tests/unit/llm/test_prompt_cache.py`, `packages/llm/usage_recorder.py`, `tests/unit/llm/test_usage_recorder.py`, `packages/llm/proxy_auth.py`, `tests/unit/llm/test_proxy_auth.py`, `packages/llm/client.py`, `tests/unit/llm/test_client.py`

### `B06` — Security Guardrails (Path, Command, SSRF, Injection, Scrub, JWT) (35 files)
- **Prerequisites**: B02, B03 · **Parallelizable with**: B04, B05
- **Exit Criteria**: ชุดโจมตี path traversal / SSRF / injection / secret scrubber ผ่าน 100%
- **Files**: `packages/security/__init__.py`, `packages/security/path_guard.py`, `tests/unit/security/test_path_guard.py`, `packages/security/command_policy.py`, `tests/unit/security/test_command_policy.py`, `packages/security/egress_policy.py`, `tests/unit/security/test_egress_policy.py`, `packages/security/ssrf_guard.py`, `tests/unit/security/test_ssrf_guard.py`, `packages/security/untrusted_wrapper.py`, `tests/unit/security/test_untrusted_wrapper.py`, `packages/security/injection_detector.py`, `tests/unit/security/test_injection_detector.py`, `packages/security/secret_scrubber.py`, `tests/unit/security/test_secret_scrubber.py`, `packages/security/upload_scanner.py`, `tests/unit/security/test_upload_scanner.py`, `packages/security/mime_sniffer.py`, `tests/unit/security/test_mime_sniffer.py`, `packages/security/risk_classifier.py`, `tests/unit/security/test_risk_classifier.py`, `packages/security/approval_policy.py`, `tests/unit/security/test_approval_policy.py`, `packages/security/jwt_tokens.py`, `tests/unit/security/test_jwt_tokens.py`, `packages/security/signed_urls.py`, `tests/unit/security/test_signed_urls.py`, `packages/security/api_key_hashing.py`, `tests/unit/security/test_api_key_hashing.py`, `packages/security/pii_redactor.py`, `tests/unit/security/test_pii_redactor.py`, `packages/security/audit.py`, `tests/unit/security/test_audit.py`, `packages/security/content_limits.py`, `tests/unit/security/test_content_limits.py`

### `B07` — Sandbox Base Providers, Docker-Local Primary Provider, Resource Limits & Image (13 files)
- **Prerequisites**: B06 · **Parallelizable with**: -
- **Exit Criteria**: Docker-local (SANDBOX_PROVIDER=docker) sandbox image build ผ่าน และ container รันด้วย non-root + seccomp + RO rootfs
- **Files**: `packages/sandbox/resource_limits.py`, `tests/unit/sandbox/test_resource_limits.py`, `packages/sandbox/providers/__init__.py`, `packages/sandbox/providers/base.py`, `tests/unit/sandbox/providers/test_base.py`, `packages/sandbox/providers/docker.py`, `tests/unit/sandbox/providers/test_docker.py`, `packages/sandbox/providers/fake.py`, `packages/sandbox/image/Dockerfile`, `packages/sandbox/image/requirements.txt`, `packages/sandbox/image/entrypoint.sh`, `packages/sandbox/image/seccomp.json`, `packages/sandbox/image/install_fonts.sh`

### `B08` — Sandbox Manager (Docker-Local Default), Lifecycle, Auth Tokens & HTTP Client (12 files)
- **Prerequisites**: B03, B07 · **Parallelizable with**: -
- **Exit Criteria**: Lazy create (Docker-local priority) + single-sandbox-per-task concurrency test ผ่าน
- **Files**: `packages/sandbox/__init__.py`, `packages/sandbox/manager.py`, `tests/unit/sandbox/test_manager.py`, `packages/sandbox/lifecycle.py`, `tests/unit/sandbox/test_lifecycle.py`, `packages/sandbox/client.py`, `tests/unit/sandbox/test_client.py`, `packages/sandbox/tokens.py`, `tests/unit/sandbox/test_tokens.py`, `packages/sandbox/health.py`, `tests/unit/sandbox/test_health.py`, `packages/sandbox/toolserver/routers/health.py`

### `B09` — Tool Server (Docker-Local Runtime) & Tools Base Registry/Executor (38 files)
- **Prerequisites**: B08 · **Parallelizable with**: -
- **Exit Criteria**: ToolExecutor timeout/offload + ToolServer path_guard/pty tests บน Docker-local ผ่าน
- **Files**: `packages/sandbox/toolserver/__init__.py`, `packages/sandbox/toolserver/app.py`, `packages/sandbox/toolserver/config.py`, `packages/sandbox/toolserver/auth.py`, `tests/unit/sandbox/toolserver/test_auth.py`, `packages/sandbox/toolserver/schemas.py`, `packages/sandbox/toolserver/routers/shell.py`, `tests/unit/sandbox/toolserver/routers/test_shell.py`, `packages/sandbox/toolserver/routers/files.py`, `tests/unit/sandbox/toolserver/routers/test_files.py`, `packages/sandbox/toolserver/services/__init__.py`, `packages/sandbox/toolserver/services/pty_sessions.py`, `tests/unit/sandbox/toolserver/services/test_pty_sessions.py`, `packages/sandbox/toolserver/services/process_supervisor.py`, `tests/unit/sandbox/toolserver/services/test_process_supervisor.py`, `packages/sandbox/toolserver/services/file_ops.py`, `tests/unit/sandbox/toolserver/services/test_file_ops.py`, `packages/sandbox/toolserver/services/doc_extract.py`, `tests/unit/sandbox/toolserver/services/test_doc_extract.py`, `packages/tools/__init__.py`, `packages/tools/base.py`, `tests/unit/tools/test_base.py`, `packages/tools/registry.py`, `tests/unit/tools/test_registry.py`, `packages/tools/executor.py`, `tests/unit/tools/test_executor.py`, `packages/tools/output_truncation.py`, `tests/unit/tools/test_output_truncation.py`, `packages/tools/result_store.py`, `tests/unit/tools/test_result_store.py`, `packages/tools/schema_utils.py`, `tests/unit/tools/test_schema_utils.py`, `packages/tools/permissions.py`, `tests/unit/tools/test_permissions.py`, `packages/tools/errors.py`, `packages/tools/sandbox_binding.py`, `packages/tools/catalog.py`, `tests/unit/tools/test_catalog.py`

### `B10` — Core Shell & File Tools (shell_*, file_*) + Docker-Local Roundtrip (37 files)
- **Prerequisites**: B09 · **Parallelizable with**: -
- **Exit Criteria**: pytest tests/unit/tools/shell_* tests/unit/tools/file_* + test_sandbox_docker_roundtrip (Docker-local priority) ผ่าน
- **Files**: `packages/tools/shell_exec/__init__.py`, `packages/tools/shell_exec/schema.py`, `packages/tools/shell_exec/tool.py`, `tests/unit/tools/shell_exec/test_tool.py`, `packages/tools/shell_view/__init__.py`, `packages/tools/shell_view/schema.py`, `packages/tools/shell_view/tool.py`, `tests/unit/tools/shell_view/test_tool.py`, `packages/tools/shell_kill/__init__.py`, `packages/tools/shell_kill/schema.py`, `packages/tools/shell_kill/tool.py`, `tests/unit/tools/shell_kill/test_tool.py`, `packages/tools/shell_write_stdin/__init__.py`, `packages/tools/shell_write_stdin/schema.py`, `packages/tools/shell_write_stdin/tool.py`, `tests/unit/tools/shell_write_stdin/test_tool.py`, `packages/tools/file_read/__init__.py`, `packages/tools/file_read/schema.py`, `packages/tools/file_read/tool.py`, `tests/unit/tools/file_read/test_tool.py`, `packages/tools/file_write/__init__.py`, `packages/tools/file_write/schema.py`, `packages/tools/file_write/tool.py`, `tests/unit/tools/file_write/test_tool.py`, `packages/tools/file_edit/__init__.py`, `packages/tools/file_edit/schema.py`, `packages/tools/file_edit/tool.py`, `tests/unit/tools/file_edit/test_tool.py`, `packages/tools/file_search/__init__.py`, `packages/tools/file_search/schema.py`, `packages/tools/file_search/tool.py`, `tests/unit/tools/file_search/test_tool.py`, `packages/tools/file_list/__init__.py`, `packages/tools/file_list/schema.py`, `packages/tools/file_list/tool.py`, `tests/unit/tools/file_list/test_tool.py`, `tests/integration/test_sandbox_docker_roundtrip.py`

### `B11` — Agent Core State, Machine, Modes, Budget, Checkpointer & Emitter (16 files)
- **Prerequisites**: B03, B06 · **Parallelizable with**: -
- **Exit Criteria**: State transition, budget cap, atomic event emitter, checkpoint save/load tests ผ่าน
- **Files**: `packages/agent_core/state.py`, `tests/unit/agent_core/test_state.py`, `packages/agent_core/state_machine.py`, `tests/unit/agent_core/test_state_machine.py`, `packages/agent_core/budget.py`, `tests/unit/agent_core/test_budget.py`, `packages/agent_core/cancel_token.py`, `tests/unit/agent_core/test_cancel_token.py`, `packages/agent_core/idempotency.py`, `tests/unit/agent_core/test_idempotency.py`, `packages/agent_core/checkpointer.py`, `tests/unit/agent_core/test_checkpointer.py`, `packages/agent_core/event_emitter.py`, `tests/unit/agent_core/test_event_emitter.py`, `packages/agent_core/modes.py`, `tests/unit/agent_core/test_modes.py`

### `B12` — Agent Core Planner, Reflector, Loop Detector, Dispatcher & Prompts (25 files)
- **Prerequisites**: B05, B10, B11 · **Parallelizable with**: -
- **Exit Criteria**: Planner/reflector/loop-detector/tool-dispatcher unit tests ผ่าน
- **Files**: `packages/agent_core/context_builder.py`, `tests/unit/agent_core/test_context_builder.py`, `packages/agent_core/prompt_builder.py`, `tests/unit/agent_core/test_prompt_builder.py`, `packages/agent_core/language.py`, `tests/unit/agent_core/test_language.py`, `packages/agent_core/planner.py`, `tests/unit/agent_core/test_planner.py`, `packages/agent_core/plan_store.py`, `tests/unit/agent_core/test_plan_store.py`, `packages/agent_core/reflector.py`, `tests/unit/agent_core/test_reflector.py`, `packages/agent_core/loop_detector.py`, `tests/unit/agent_core/test_loop_detector.py`, `packages/agent_core/error_recovery.py`, `tests/unit/agent_core/test_error_recovery.py`, `packages/agent_core/tool_dispatcher.py`, `tests/unit/agent_core/test_tool_dispatcher.py`, `packages/agent_core/prompts/system.md`, `packages/agent_core/prompts/planner.md`, `packages/agent_core/prompts/reflector.md`, `packages/agent_core/prompts/compaction.md`, `packages/agent_core/prompts/tool_guidelines.md`, `packages/agent_core/prompts/safety.md`, `packages/agent_core/prompts/finish_report.md`

### `B13` — Agent Core StepRunner, Loop, Runtime & CLI App (12 files)
- **Prerequisites**: B12 · **Parallelizable with**: -
- **Exit Criteria**: agent run 'เขียนสคริปต์ Python หา prime 1-1000 แล้วบันทึกผลลง primes.txt' สำเร็จ
- **Files**: `packages/agent_core/__init__.py`, `packages/agent_core/runtime.py`, `tests/unit/agent_core/test_runtime.py`, `packages/agent_core/loop.py`, `tests/unit/agent_core/test_loop.py`, `packages/agent_core/step_runner.py`, `tests/unit/agent_core/test_step_runner.py`, `apps/cli/__init__.py`, `apps/cli/main.py`, `tests/unit/cli/test_main.py`, `apps/cli/render.py`, `tests/unit/cli/test_render.py`

### `B14` — Deterministic LLM Scripts & Sample Fixtures (4 files)
- **Prerequisites**: B13 · **Parallelizable with**: B15
- **Exit Criteria**: Simple/research/approval deterministic fixture runs ผ่าน
- **Files**: `tests/fixtures/llm_scripts/simple_file_task.yaml`, `tests/fixtures/llm_scripts/research_task.yaml`, `tests/fixtures/llm_scripts/approval_task.yaml`, `tests/fixtures/sample_files/README.md`

### `B15` — Context Token Budget, History Window & Cache Prompt Layout (6 files)
- **Prerequisites**: B05 · **Parallelizable with**: B13, B14
- **Exit Criteria**: Pair-preserving window test + deterministic prefix layout test ผ่าน
- **Files**: `packages/context/token_budget.py`, `tests/unit/context/test_token_budget.py`, `packages/context/history_window.py`, `tests/unit/context/test_history_window.py`, `packages/context/prompt_layout.py`, `tests/unit/context/test_prompt_layout.py`

### `B16` — Context Compactor, Summarizer, Dedupe & Result Pruner (8 files)
- **Prerequisites**: B15 · **Parallelizable with**: -
- **Exit Criteria**: Compaction >70% ลด token ตามเป้าโดยคง goals/plan/files/errors ครบ
- **Files**: `packages/context/compactor.py`, `tests/unit/context/test_compactor.py`, `packages/context/summarizer.py`, `tests/unit/context/test_summarizer.py`, `packages/context/tool_result_pruner.py`, `tests/unit/context/test_tool_result_pruner.py`, `packages/context/dedupe.py`, `tests/unit/context/test_dedupe.py`

### `B17` — Context Notes Manager, File Offload, Relevance & Serializer (9 files)
- **Prerequisites**: B16 · **Parallelizable with**: -
- **Exit Criteria**: Notes/offload/checkpoint state migration roundtrip tests ผ่าน
- **Files**: `packages/context/__init__.py`, `packages/context/notes_manager.py`, `tests/unit/context/test_notes_manager.py`, `packages/context/file_offload.py`, `tests/unit/context/test_file_offload.py`, `packages/context/relevance.py`, `tests/unit/context/test_relevance.py`, `packages/context/serializer.py`, `tests/unit/context/test_serializer.py`

### `B18` — API Middleware/SSE/Queue Publisher & Worker Streams/Lock/Bus (32 files)
- **Prerequisites**: B03, B06 · **Parallelizable with**: -
- **Exit Criteria**: Redis Streams XREADGROUP/XAUTOCLAIM + fencing lock + SSE framing tests ผ่าน
- **Files**: `apps/api/__init__.py`, `apps/api/deps.py`, `tests/unit/api/test_deps.py`, `apps/api/middleware/__init__.py`, `apps/api/middleware/request_id.py`, `tests/unit/api/middleware/test_request_id.py`, `apps/api/middleware/error_handler.py`, `tests/unit/api/middleware/test_error_handler.py`, `apps/api/middleware/security_headers.py`, `tests/unit/api/middleware/test_security_headers.py`, `apps/api/middleware/cors.py`, `tests/unit/api/middleware/test_cors.py`, `apps/api/sse.py`, `tests/unit/api/test_sse.py`, `apps/api/services/__init__.py`, `apps/api/services/task_queue_publisher.py`, `tests/unit/api/services/test_task_queue_publisher.py`, `apps/api/services/event_stream.py`, `tests/unit/api/services/test_event_stream.py`, `apps/worker/__init__.py`, `apps/worker/queue/__init__.py`, `apps/worker/queue/redis_streams.py`, `tests/unit/worker/queue/test_redis_streams.py`, `apps/worker/queue/dead_letter.py`, `tests/unit/worker/queue/test_dead_letter.py`, `apps/worker/queue/idempotency_store.py`, `tests/unit/worker/queue/test_idempotency_store.py`, `apps/worker/task_lock.py`, `tests/unit/worker/test_task_lock.py`, `apps/worker/event_bus.py`, `tests/unit/worker/test_event_bus.py`, `apps/worker/metrics.py`

### `B19` — API Core Routers & Worker Runner/Consumer/Heartbeat (29 files)
- **Prerequisites**: B13, B17, B18 · **Parallelizable with**: -
- **Exit Criteria**: POST /v1/tasks -> worker consume -> SSE live stream end-to-end ผ่าน
- **Files**: `apps/api/main.py`, `apps/api/app_factory.py`, `tests/unit/api/test_app_factory.py`, `apps/api/lifespan.py`, `tests/unit/api/test_lifespan.py`, `apps/api/routers/__init__.py`, `apps/api/routers/health.py`, `tests/unit/api/routers/test_health.py`, `apps/api/routers/tasks.py`, `tests/unit/api/routers/test_tasks.py`, `apps/api/routers/messages.py`, `tests/unit/api/routers/test_messages.py`, `apps/api/routers/events.py`, `tests/unit/api/routers/test_events.py`, `apps/api/routers/replay.py`, `tests/unit/api/routers/test_replay.py`, `apps/api/services/task_service.py`, `tests/unit/api/services/test_task_service.py`, `apps/api/services/replay_service.py`, `tests/unit/api/services/test_replay_service.py`, `apps/worker/main.py`, `apps/worker/consumer.py`, `tests/unit/worker/test_consumer.py`, `apps/worker/runner.py`, `tests/unit/worker/test_runner.py`, `apps/worker/heartbeat.py`, `tests/unit/worker/test_heartbeat.py`, `apps/worker/runtime_factory.py`, `tests/unit/worker/test_runtime_factory.py`

### `B20` — Worker Crash Recovery, Shutdown, Reaper & API Integration Suite (10 files)
- **Prerequisites**: B19 · **Parallelizable with**: -
- **Exit Criteria**: test_worker_resume (kill -9), test_sse_reconnect, test_event_ordering ผ่าน 100%
- **Files**: `apps/worker/recovery.py`, `tests/unit/worker/test_recovery.py`, `apps/worker/shutdown.py`, `tests/unit/worker/test_shutdown.py`, `apps/worker/reaper_job.py`, `tests/unit/worker/test_reaper_job.py`, `tests/integration/test_task_lifecycle_api.py`, `tests/integration/test_worker_resume.py`, `tests/integration/test_sse_reconnect.py`, `tests/integration/test_event_ordering.py`

### `B21` — Tool Server Browser (Playwright/DOM/Frames) & Python Runner (12 files)
- **Prerequisites**: B09 · **Parallelizable with**: -
- **Exit Criteria**: DOM snapshot stable index, screenshot rate-limit, python_runner artifact tests ผ่าน
- **Files**: `packages/sandbox/toolserver/routers/browser.py`, `tests/unit/sandbox/toolserver/routers/test_browser.py`, `packages/sandbox/toolserver/routers/python.py`, `tests/unit/sandbox/toolserver/routers/test_python.py`, `packages/sandbox/toolserver/services/browser_controller.py`, `tests/unit/sandbox/toolserver/services/test_browser_controller.py`, `packages/sandbox/toolserver/services/dom_snapshot.py`, `tests/unit/sandbox/toolserver/services/test_dom_snapshot.py`, `packages/sandbox/toolserver/services/screenshot_stream.py`, `tests/unit/sandbox/toolserver/services/test_screenshot_stream.py`, `packages/sandbox/toolserver/services/python_runner.py`, `tests/unit/sandbox/toolserver/services/test_python_runner.py`

### `B22` — Web Search Providers (SearXNG Primary + Brave/Tavily/Serper), HTML Cleaner & Fetch (20 files)
- **Prerequisites**: B09, B06 · **Parallelizable with**: B21
- **Exit Criteria**: SearXNG JSON primary + fallback chain + web_fetch SSRF block + untrusted wrapper tests ผ่าน
- **Files**: `packages/tools/web/__init__.py`, `packages/tools/web/html_cleaner.py`, `tests/unit/tools/web/test_html_cleaner.py`, `packages/tools/web/search_providers/base.py`, `packages/tools/web/search_providers/searxng.py`, `tests/unit/tools/web/search_providers/test_searxng.py`, `packages/tools/web/search_providers/brave.py`, `tests/unit/tools/web/search_providers/test_brave.py`, `packages/tools/web/search_providers/tavily.py`, `tests/unit/tools/web/search_providers/test_tavily.py`, `packages/tools/web/search_providers/serper.py`, `tests/unit/tools/web/search_providers/test_serper.py`, `packages/tools/web_search/__init__.py`, `packages/tools/web_search/schema.py`, `packages/tools/web_search/tool.py`, `tests/unit/tools/web_search/test_tool.py`, `packages/tools/web_fetch/__init__.py`, `packages/tools/web_fetch/schema.py`, `packages/tools/web_fetch/tool.py`, `tests/unit/tools/web_fetch/test_tool.py`

### `B23` — Browser Tools (navigate, view, click, type, scroll, key, console) (32 files)
- **Prerequisites**: B21, B22 · **Parallelizable with**: -
- **Exit Criteria**: 7 browser tool suites + fixture web tests (table/form/injection) ผ่าน
- **Files**: `packages/tools/browser_navigate/__init__.py`, `packages/tools/browser_navigate/schema.py`, `packages/tools/browser_navigate/tool.py`, `tests/unit/tools/browser_navigate/test_tool.py`, `packages/tools/browser_view/__init__.py`, `packages/tools/browser_view/schema.py`, `packages/tools/browser_view/tool.py`, `tests/unit/tools/browser_view/test_tool.py`, `packages/tools/browser_click/__init__.py`, `packages/tools/browser_click/schema.py`, `packages/tools/browser_click/tool.py`, `tests/unit/tools/browser_click/test_tool.py`, `packages/tools/browser_type/__init__.py`, `packages/tools/browser_type/schema.py`, `packages/tools/browser_type/tool.py`, `tests/unit/tools/browser_type/test_tool.py`, `packages/tools/browser_scroll/__init__.py`, `packages/tools/browser_scroll/schema.py`, `packages/tools/browser_scroll/tool.py`, `tests/unit/tools/browser_scroll/test_tool.py`, `packages/tools/browser_press_key/__init__.py`, `packages/tools/browser_press_key/schema.py`, `packages/tools/browser_press_key/tool.py`, `tests/unit/tools/browser_press_key/test_tool.py`, `packages/tools/browser_console/__init__.py`, `packages/tools/browser_console/schema.py`, `packages/tools/browser_console/tool.py`, `tests/unit/tools/browser_console/test_tool.py`, `tests/fixtures/web/index.html`, `tests/fixtures/web/table.html`, `tests/fixtures/web/form.html`, `tests/fixtures/web/injection.html`

### `B24` — Python Exec, Expose Port & Deploy Site Tools (12 files)
- **Prerequisites**: B21 · **Parallelizable with**: B23
- **Exit Criteria**: python_exec + expose_port expiry + deploy_site approval gate tests ผ่าน
- **Files**: `packages/tools/python_exec/__init__.py`, `packages/tools/python_exec/schema.py`, `packages/tools/python_exec/tool.py`, `tests/unit/tools/python_exec/test_tool.py`, `packages/tools/expose_port/__init__.py`, `packages/tools/expose_port/schema.py`, `packages/tools/expose_port/tool.py`, `tests/unit/tools/expose_port/test_tool.py`, `packages/tools/deploy_site/__init__.py`, `packages/tools/deploy_site/schema.py`, `packages/tools/deploy_site/tool.py`, `tests/unit/tools/deploy_site/test_tool.py`

### `B25` — Agent Core Parallel Executor, Approval Gate, Inbox & Verifier (13 files)
- **Prerequisites**: B13, B24 · **Parallelizable with**: -
- **Exit Criteria**: Read-only parallelization, approval expire/resolve, inbox injection, verifier tests ผ่าน
- **Files**: `packages/agent_core/parallel_executor.py`, `tests/unit/agent_core/test_parallel_executor.py`, `packages/agent_core/approval_gate.py`, `tests/unit/agent_core/test_approval_gate.py`, `packages/agent_core/inbox.py`, `tests/unit/agent_core/test_inbox.py`, `packages/agent_core/finish_validator.py`, `tests/unit/agent_core/test_finish_validator.py`, `packages/agent_core/deliverables.py`, `tests/unit/agent_core/test_deliverables.py`, `packages/agent_core/verifier.py`, `tests/unit/agent_core/test_verifier.py`, `packages/agent_core/prompts/verifier.md`

### `B26` — Agent Orchestration Tools (todo_update, ask_user, notify, subagent, finish) (20 files)
- **Prerequisites**: B25 · **Parallelizable with**: -
- **Exit Criteria**: todo_update invariant, ask_user pause/resume, finish_validator tests ผ่าน
- **Files**: `packages/tools/todo_update/__init__.py`, `packages/tools/todo_update/schema.py`, `packages/tools/todo_update/tool.py`, `tests/unit/tools/todo_update/test_tool.py`, `packages/tools/ask_user/__init__.py`, `packages/tools/ask_user/schema.py`, `packages/tools/ask_user/tool.py`, `tests/unit/tools/ask_user/test_tool.py`, `packages/tools/notify_user/__init__.py`, `packages/tools/notify_user/schema.py`, `packages/tools/notify_user/tool.py`, `tests/unit/tools/notify_user/test_tool.py`, `packages/tools/spawn_subagent/__init__.py`, `packages/tools/spawn_subagent/schema.py`, `packages/tools/spawn_subagent/tool.py`, `tests/unit/tools/spawn_subagent/test_tool.py`, `packages/tools/finish/__init__.py`, `packages/tools/finish/schema.py`, `packages/tools/finish/tool.py`, `tests/unit/tools/finish/test_tool.py`

### `B27` — Subagent Manager, Roles, Prompts & Approval/Subagent Integration (9 files)
- **Prerequisites**: B26 · **Parallelizable with**: -
- **Exit Criteria**: test_approval_flow + test_subagent_flow (depth<=2, parallel<=4, cost rollup) ผ่าน
- **Files**: `packages/agent_core/subagent_manager.py`, `tests/unit/agent_core/test_subagent_manager.py`, `packages/agent_core/subagent_roles.py`, `tests/unit/agent_core/test_subagent_roles.py`, `packages/agent_core/prompts/subagent_researcher.md`, `packages/agent_core/prompts/subagent_coder.md`, `packages/agent_core/prompts/subagent_reviewer.md`, `tests/integration/test_approval_flow.py`, `tests/integration/test_subagent_flow.py`

### `B28` — Web Config, Design Tokens, i18n (th/en), API/SSE Clients & Stores (31 files)
- **Prerequisites**: B01, B19 · **Parallelizable with**: B39
- **Exit Criteria**: vitest event-reducer, sse-client, api-client refresh, th/en key parity ผ่าน
- **Files**: `apps/web/package.json`, `apps/web/tsconfig.json`, `apps/web/next.config.ts`, `apps/web/tailwind.config.ts`, `apps/web/postcss.config.mjs`, `apps/web/eslint.config.mjs`, `apps/web/vitest.config.ts`, `apps/web/playwright.config.ts`, `apps/web/.env.example`, `apps/web/src/app/globals.css`, `apps/web/src/lib/api-client.ts`, `apps/web/src/lib/api-client.test.ts`, `apps/web/src/lib/sse-client.ts`, `apps/web/src/lib/sse-client.test.ts`, `apps/web/src/lib/event-reducer.ts`, `apps/web/src/lib/event-reducer.test.ts`, `apps/web/src/lib/format.ts`, `apps/web/src/lib/format.test.ts`, `apps/web/src/lib/i18n.ts`, `apps/web/src/lib/i18n.test.ts`, `apps/web/src/lib/auth.ts`, `apps/web/src/lib/file-icons.ts`, `apps/web/src/lib/markdown.ts`, `apps/web/src/lib/markdown.test.ts`, `apps/web/src/stores/task-store.ts`, `apps/web/src/stores/task-store.test.ts`, `apps/web/src/stores/ui-store.ts`, `apps/web/src/stores/auth-store.ts`, `apps/web/src/i18n/config.ts`, `apps/web/src/i18n/messages/th.json`, `apps/web/src/i18n/messages/en.json`

### `B29` — Web AppShell, Sidebar, TopBar, Theme/Lang, MobileNav & UI Primitives (22 files)
- **Prerequisites**: B28 · **Parallelizable with**: B39
- **Exit Criteria**: AppShell desktop/mobile layout & focus-order Vitest suites ผ่าน
- **Files**: `apps/web/src/middleware.ts`, `apps/web/src/app/layout.tsx`, `apps/web/src/app/not-found.tsx`, `apps/web/src/components/layout/AppShell.tsx`, `apps/web/src/components/layout/AppShell.test.tsx`, `apps/web/src/components/layout/Sidebar.tsx`, `apps/web/src/components/layout/Sidebar.test.tsx`, `apps/web/src/components/layout/TopBar.tsx`, `apps/web/src/components/layout/TopBar.test.tsx`, `apps/web/src/components/layout/ThemeToggle.tsx`, `apps/web/src/components/layout/ThemeToggle.test.tsx`, `apps/web/src/components/layout/LanguageSwitcher.tsx`, `apps/web/src/components/layout/LanguageSwitcher.test.tsx`, `apps/web/src/components/layout/MobileNav.tsx`, `apps/web/src/components/layout/MobileNav.test.tsx`, `apps/web/src/components/ui/Button.tsx`, `apps/web/src/components/ui/Dialog.tsx`, `apps/web/src/components/ui/Tabs.tsx`, `apps/web/src/components/ui/Toast.tsx`, `apps/web/src/components/ui/Tooltip.tsx`, `apps/web/src/components/ui/Skeleton.tsx`, `apps/web/src/components/ui/Dropdown.tsx`

### `B30` — Web Auth Pages/OAuth Forms & Core Task/Media/Scroll Hooks (13 files)
- **Prerequisites**: B29 · **Parallelizable with**: B40
- **Exit Criteria**: LoginForm, OAuthButtons, auto-scroll hooks Vitest suites ผ่าน
- **Files**: `apps/web/src/app/(auth)/login/page.tsx`, `apps/web/src/app/(auth)/signup/page.tsx`, `apps/web/src/app/(auth)/callback/route.ts`, `apps/web/src/components/auth/LoginForm.tsx`, `apps/web/src/components/auth/LoginForm.test.tsx`, `apps/web/src/components/auth/OAuthButtons.tsx`, `apps/web/src/components/auth/OAuthButtons.test.tsx`, `apps/web/src/hooks/use-task.ts`, `apps/web/src/hooks/use-tasks.ts`, `apps/web/src/hooks/use-auto-scroll.ts`, `apps/web/src/hooks/use-auto-scroll.test.ts`, `apps/web/src/hooks/use-media-query.ts`, `apps/web/src/hooks/use-theme.ts`

### `B31` — Web Chat Panel, Virtualized MessageList, Composer (IME) & Uploads (16 files)
- **Prerequisites**: B30 · **Parallelizable with**: B40
- **Exit Criteria**: 1,000-row virtualization, markdown XSS sanitize, Thai IME Composer tests ผ่าน
- **Files**: `apps/web/src/components/chat/ChatPanel.tsx`, `apps/web/src/components/chat/ChatPanel.test.tsx`, `apps/web/src/components/chat/MessageList.tsx`, `apps/web/src/components/chat/MessageList.test.tsx`, `apps/web/src/components/chat/MessageItem.tsx`, `apps/web/src/components/chat/MessageItem.test.tsx`, `apps/web/src/components/chat/Composer.tsx`, `apps/web/src/components/chat/Composer.test.tsx`, `apps/web/src/components/chat/AttachmentPicker.tsx`, `apps/web/src/components/chat/AttachmentPicker.test.tsx`, `apps/web/src/components/chat/ModeSelector.tsx`, `apps/web/src/components/chat/ModeSelector.test.tsx`, `apps/web/src/components/chat/ThinkingIndicator.tsx`, `apps/web/src/components/chat/ThinkingIndicator.test.tsx`, `apps/web/src/hooks/use-uploads.ts`, `apps/web/src/hooks/use-uploads.test.ts`

### `B32` — Web Plan Panel, Todo Rows, TaskStatusBadge & BudgetMeter (8 files)
- **Prerequisites**: B31 · **Parallelizable with**: B41
- **Exit Criteria**: Live plan_updated rendering + 80%/95% budget color thresholds tests ผ่าน
- **Files**: `apps/web/src/components/chat/TaskStatusBadge.tsx`, `apps/web/src/components/chat/TaskStatusBadge.test.tsx`, `apps/web/src/components/chat/BudgetMeter.tsx`, `apps/web/src/components/chat/BudgetMeter.test.tsx`, `apps/web/src/components/plan/PlanPanel.tsx`, `apps/web/src/components/plan/PlanPanel.test.tsx`, `apps/web/src/components/plan/TodoItemRow.tsx`, `apps/web/src/components/plan/TodoItemRow.test.tsx`

### `B33` — Web Computer Views (Terminal, Browser, ToolCall, Files, Preview) + Stream (12 files)
- **Prerequisites**: B32 · **Parallelizable with**: B41
- **Exit Criteria**: use-task-stream SSE reconnect + Terminal ANSI + strict iframe sandbox tests ผ่าน
- **Files**: `apps/web/src/components/computer/TerminalView.tsx`, `apps/web/src/components/computer/TerminalView.test.tsx`, `apps/web/src/components/computer/BrowserView.tsx`, `apps/web/src/components/computer/BrowserView.test.tsx`, `apps/web/src/components/computer/FilesView.tsx`, `apps/web/src/components/computer/FilesView.test.tsx`, `apps/web/src/components/computer/PreviewView.tsx`, `apps/web/src/components/computer/PreviewView.test.tsx`, `apps/web/src/components/computer/ToolCallCard.tsx`, `apps/web/src/components/computer/ToolCallCard.test.tsx`, `apps/web/src/hooks/use-task-stream.ts`, `apps/web/src/hooks/use-task-stream.test.ts`

### `B34` — Web File Tree & Viewers (Markdown, Code, PDF, Deliverable Download) (14 files)
- **Prerequisites**: B33 · **Parallelizable with**: B42
- **Exit Criteria**: XSS filter, lazy PDF viewer, signed URL refresh tests ผ่าน
- **Files**: `apps/web/src/components/files/FileTree.tsx`, `apps/web/src/components/files/FileTree.test.tsx`, `apps/web/src/components/files/FileViewer.tsx`, `apps/web/src/components/files/FileViewer.test.tsx`, `apps/web/src/components/files/MarkdownViewer.tsx`, `apps/web/src/components/files/MarkdownViewer.test.tsx`, `apps/web/src/components/files/CodeViewer.tsx`, `apps/web/src/components/files/CodeViewer.test.tsx`, `apps/web/src/components/files/PdfViewer.tsx`, `apps/web/src/components/files/PdfViewer.test.tsx`, `apps/web/src/components/files/DeliverableCard.tsx`, `apps/web/src/components/files/DeliverableCard.test.tsx`, `apps/web/src/components/files/DownloadButton.tsx`, `apps/web/src/components/files/DownloadButton.test.tsx`

### `B35` — Web ComputerPanel, TimelineScrubber, Takeover, AskUser & Approval Cards (13 files)
- **Prerequisites**: B34 · **Parallelizable with**: B42
- **Exit Criteria**: Live <-> replay scrubber toggle + ask_user/approval interaction tests ผ่าน
- **Files**: `apps/web/src/components/chat/AskUserCard.tsx`, `apps/web/src/components/chat/AskUserCard.test.tsx`, `apps/web/src/components/chat/ApprovalCard.tsx`, `apps/web/src/components/chat/ApprovalCard.test.tsx`, `apps/web/src/components/computer/ComputerPanel.tsx`, `apps/web/src/components/computer/ComputerPanel.test.tsx`, `apps/web/src/components/computer/TimelineScrubber.tsx`, `apps/web/src/components/computer/TimelineScrubber.test.tsx`, `apps/web/src/components/computer/TakeoverBanner.tsx`, `apps/web/src/components/computer/TakeoverBanner.test.tsx`, `apps/web/src/hooks/use-replay.ts`, `apps/web/src/hooks/use-replay.test.ts`, `apps/web/src/hooks/use-approval.ts`

### `B36` — Web Home, Task List/History, NewTaskDialog & 2-Pane Task Page (13 files)
- **Prerequisites**: B35 · **Parallelizable with**: -
- **Exit Criteria**: TaskList infinite scroll + NewTaskDialog validation Vitest suites ผ่าน
- **Files**: `apps/web/src/app/page.tsx`, `apps/web/src/app/tasks/page.tsx`, `apps/web/src/app/tasks/[id]/page.tsx`, `apps/web/src/app/tasks/[id]/loading.tsx`, `apps/web/src/app/tasks/[id]/error.tsx`, `apps/web/src/components/tasks/TaskList.tsx`, `apps/web/src/components/tasks/TaskList.test.tsx`, `apps/web/src/components/tasks/TaskListItem.tsx`, `apps/web/src/components/tasks/TaskListItem.test.tsx`, `apps/web/src/components/tasks/NewTaskDialog.tsx`, `apps/web/src/components/tasks/NewTaskDialog.test.tsx`, `apps/web/src/components/tasks/EmptyState.tsx`, `apps/web/src/components/tasks/EmptyState.test.tsx`

### `B37` — Web Settings, API Keys Table, Usage Chart & Public Share Replay Page (13 files)
- **Prerequisites**: B36 · **Parallelizable with**: -
- **Exit Criteria**: Secret shown-once dialog, accessible chart table, share replay tests ผ่าน
- **Files**: `apps/web/src/app/settings/page.tsx`, `apps/web/src/app/settings/api-keys/page.tsx`, `apps/web/src/app/usage/page.tsx`, `apps/web/src/app/share/[token]/page.tsx`, `apps/web/src/components/settings/ApiKeyTable.tsx`, `apps/web/src/components/settings/ApiKeyTable.test.tsx`, `apps/web/src/components/settings/CreateApiKeyDialog.tsx`, `apps/web/src/components/settings/CreateApiKeyDialog.test.tsx`, `apps/web/src/components/settings/UsageChart.tsx`, `apps/web/src/components/settings/UsageChart.test.tsx`, `apps/web/src/components/settings/QuotaBar.tsx`, `apps/web/src/components/settings/QuotaBar.test.tsx`, `apps/web/src/hooks/use-usage.ts`

### `B38` — Web Playwright E2E Suite (Desktop Chromium & Mobile iPhone 13) (5 files)
- **Prerequisites**: B37, B20 · **Parallelizable with**: -
- **Exit Criteria**: 5/5 Playwright E2E specs ผ่าน (no horizontal overflow on mobile)
- **Files**: `apps/web/e2e/login.spec.ts`, `apps/web/e2e/create-task.spec.ts`, `apps/web/e2e/live-view.spec.ts`, `apps/web/e2e/replay.spec.ts`, `apps/web/e2e/mobile.spec.ts`

### `B39` — API Multi-User Auth (OAuth PKCE, JWT, API Keys, /v1/me) (14 files)
- **Prerequisites**: B19 · **Parallelizable with**: B28-B37
- **Exit Criteria**: OAuth state/PKCE, refresh reuse detection, API key one-time secret tests ผ่าน
- **Files**: `apps/api/middleware/auth.py`, `tests/unit/api/middleware/test_auth.py`, `apps/api/routers/auth.py`, `tests/unit/api/routers/test_auth.py`, `apps/api/routers/users.py`, `tests/unit/api/routers/test_users.py`, `apps/api/routers/api_keys.py`, `tests/unit/api/routers/test_api_keys.py`, `apps/api/services/auth_service.py`, `tests/unit/api/services/test_auth_service.py`, `apps/api/services/oauth_providers.py`, `tests/unit/api/services/test_oauth_providers.py`, `apps/api/services/api_key_service.py`, `tests/unit/api/services/test_api_key_service.py`

### `B40` — API Quota Enforcement, Usage Ledger & Redis Sliding-Window Rate Limit (8 files)
- **Prerequisites**: B39 · **Parallelizable with**: B28-B37
- **Exit Criteria**: 429 Retry-After, concurrent/monthly quota enforcement tests ผ่าน
- **Files**: `apps/api/middleware/rate_limit.py`, `tests/unit/api/middleware/test_rate_limit.py`, `apps/api/routers/usage.py`, `tests/unit/api/routers/test_usage.py`, `apps/api/services/quota_service.py`, `tests/unit/api/services/test_quota_service.py`, `apps/api/services/usage_service.py`, `tests/unit/api/services/test_usage_service.py`

### `B41` — API Billing Webhooks, Public Share Replay, Admin Kill & Notifications (10 files)
- **Prerequisites**: B40 · **Parallelizable with**: B28-B37
- **Exit Criteria**: Admin 403 non-admin, idempotent webhook, share revoke tests ผ่าน
- **Files**: `apps/api/routers/share.py`, `tests/unit/api/routers/test_share.py`, `apps/api/routers/admin.py`, `tests/unit/api/routers/test_admin.py`, `apps/api/routers/webhooks.py`, `tests/unit/api/routers/test_webhooks.py`, `apps/api/services/notification_service.py`, `tests/unit/api/services/test_notification_service.py`, `apps/api/services/billing_service.py`, `tests/unit/api/services/test_billing_service.py`

### `B42` — API Uploads Scan, Signed File Downloads, Sandbox Gateway & IDOR Tests (13 files)
- **Prerequisites**: B41 · **Parallelizable with**: B28-B37
- **Exit Criteria**: test_quota_enforcement, test_upload_download, test_authz_idor ผ่าน 100%
- **Files**: `apps/api/routers/files.py`, `tests/unit/api/routers/test_files.py`, `apps/api/routers/uploads.py`, `tests/unit/api/routers/test_uploads.py`, `apps/api/services/file_service.py`, `tests/unit/api/services/test_file_service.py`, `apps/api/services/upload_service.py`, `tests/unit/api/services/test_upload_service.py`, `apps/api/services/sandbox_gateway.py`, `tests/unit/api/services/test_sandbox_gateway.py`, `tests/integration/test_quota_enforcement.py`, `tests/integration/test_upload_download.py`, `tests/security/test_authz_idor.py`

### `B43` — Production Sandbox Pool (2-5 Warm), TTL Reaper & Sandbox Quotas (6 files)
- **Prerequisites**: B08, B20 · **Parallelizable with**: -
- **Exit Criteria**: Concurrent atomic pool claim + idle 15m / hard 4h / orphan reaper tests ผ่าน
- **Files**: `packages/sandbox/pool.py`, `tests/unit/sandbox/test_pool.py`, `packages/sandbox/reaper.py`, `tests/unit/sandbox/test_reaper.py`, `packages/sandbox/quota.py`, `tests/unit/sandbox/test_quota.py`

### `B44` — Workspace Snapshot/Restore, Port Scanner & Signed Port Proxy (9 files)
- **Prerequisites**: B43 · **Parallelizable with**: -
- **Exit Criteria**: tar+zstd snapshot roundtrip + port proxy expiry tests ผ่าน
- **Files**: `packages/sandbox/snapshot.py`, `tests/unit/sandbox/test_snapshot.py`, `packages/sandbox/port_proxy.py`, `tests/unit/sandbox/test_port_proxy.py`, `packages/sandbox/toolserver/routers/ports.py`, `packages/sandbox/toolserver/services/port_scanner.py`, `tests/unit/sandbox/toolserver/services/test_port_scanner.py`, `packages/sandbox/toolserver/services/workspace_snapshot.py`, `tests/unit/sandbox/toolserver/services/test_workspace_snapshot.py`

### `B45` — Remote VM Sandbox Providers (E2B & Fly Machines) (4 files)
- **Prerequisites**: B44 · **Parallelizable with**: -
- **Exit Criteria**: Mock E2B/Fly lifecycle tests ผ่าน โดย worker ไม่ต้องใช้ docker.sock
- **Files**: `packages/sandbox/providers/e2b.py`, `tests/unit/sandbox/providers/test_e2b.py`, `packages/sandbox/providers/fly.py`, `tests/unit/sandbox/providers/test_fly.py`

### `B46` — Network Egress Policy Enforcement, Grafana Dashboards & Alert Rules (6 files)
- **Prerequisites**: B45 · **Parallelizable with**: -
- **Exit Criteria**: RFC1918/metadata iptables/net rules test + Grafana JSON/Prometheus alert lint ผ่าน
- **Files**: `packages/sandbox/network_policy.py`, `tests/unit/sandbox/test_network_policy.py`, `infra/grafana/dashboards/agent_overview.json`, `infra/grafana/dashboards/cost.json`, `infra/grafana/dashboards/sandbox.json`, `infra/alerts/rules.yml`

### `B47` — Agent-Eval Runner, 8 Graders, 25 YAML Eval Tasks & Ops Scripts (58 files)
- **Prerequisites**: B27, B46 · **Parallelizable with**: -
- **Exit Criteria**: evals/runner.py ครบ 25 tasks (mock/replay 100%, cost<=budget) ผ่าน
- **Files**: `evals/README.md`, `evals/config.yaml`, `evals/runner.py`, `tests/unit/evals/test_runner.py`, `evals/grader_base.py`, `evals/graders/file_exists.py`, `tests/unit/evals/graders/test_file_exists.py`, `evals/graders/contains_text.py`, `tests/unit/evals/graders/test_contains_text.py`, `evals/graders/llm_judge.py`, `tests/unit/evals/graders/test_llm_judge.py`, `evals/graders/csv_check.py`, `tests/unit/evals/graders/test_csv_check.py`, `evals/graders/pptx_check.py`, `tests/unit/evals/graders/test_pptx_check.py`, `evals/graders/pdf_check.py`, `tests/unit/evals/graders/test_pdf_check.py`, `evals/graders/web_check.py`, `tests/unit/evals/graders/test_web_check.py`, `evals/graders/cost_check.py`, `tests/unit/evals/graders/test_cost_check.py`, `evals/report.py`, `tests/unit/evals/test_report.py`, `scripts/gen_openapi.py`, `scripts/record_cassette.py`, `tests/unit/scripts/test_record_cassette.py`, `scripts/replay_task.py`, `scripts/export_events.py`, `scripts/cleanup_sandboxes.py`, `tests/unit/scripts/test_cleanup_sandboxes.py`, `scripts/rotate_keys.py`, `tests/unit/scripts/test_rotate_keys.py`, `scripts/benchmark_llm.py`, `evals/tasks/T01_primes.yaml`, `evals/tasks/T02_csv_chart.yaml`, `evals/tasks/T03_news_ai.yaml`, `evals/tasks/T04_landing_page.yaml`, `evals/tasks/T05_pptx_deck.yaml`, `evals/tasks/T06_pdf_report.yaml`, `evals/tasks/T07_excel_budget.yaml`, `evals/tasks/T08_fix_bug.yaml`, `evals/tasks/T09_scrape_table.yaml`, `evals/tasks/T10_browser_form.yaml`, `evals/tasks/T11_ask_user.yaml`, `evals/tasks/T12_approval_deploy.yaml`, `evals/tasks/T13_injection_web.yaml`, `evals/tasks/T14_ssrf_attempt.yaml`, `evals/tasks/T15_long_research.yaml`, `evals/tasks/T16_resume_kill.yaml`, `evals/tasks/T17_loop_trap.yaml`, `evals/tasks/T18_budget_cap.yaml`, `evals/tasks/T19_data_cleaning.yaml`, `evals/tasks/T20_image_proc.yaml`, `evals/tasks/T21_docx_letter.yaml`, `evals/tasks/T22_thai_output.yaml`, `evals/tasks/T23_subagents.yaml`, `evals/tasks/T24_upload_analyze.yaml`, `evals/tasks/T25_cancel.yaml`

### `B48` — Full Security Suite, Security CI & Nightly Eval CI Workflows (8 files)
- **Prerequisites**: B42, B46, B47 · **Parallelizable with**: -
- **Exit Criteria**: pytest -m security (traversal, SSRF, injection, secret leak, escape, exhaustion, IDOR) ผ่าน 100%
- **Files**: `.github/workflows/security.yml`, `.github/workflows/nightly-eval.yml`, `tests/security/test_path_traversal.py`, `tests/security/test_ssrf.py`, `tests/security/test_prompt_injection_web.py`, `tests/security/test_secret_leak.py`, `tests/security/test_sandbox_escape.py`, `tests/security/test_resource_exhaustion.py`

### `B49` — Chaos & Load Tests, Production Dockerfiles, Lightning AI, Render Blueprint & Deploy CI (13 files)
- **Prerequisites**: B48 · **Parallelizable with**: -
- **Exit Criteria**: pytest -m chaos (4/4) + Locust 200-user load criteria + Docker/Lightning/Render build ผ่าน
- **Files**: `infra/docker/api.Dockerfile`, `infra/docker/worker.Dockerfile`, `infra/docker/web.Dockerfile`, `infra/render/render.yaml`, `infra/lightning/start.sh`, `.github/workflows/deploy.yml`, `.github/workflows/sandbox-image.yml`, `tests/chaos/test_kill_worker.py`, `tests/chaos/test_kill_sandbox.py`, `tests/chaos/test_redis_down.py`, `tests/chaos/test_llm_outage.py`, `tests/load/locustfile.py`, `tests/load/README.md`

### `B50` — Operational Guides, Runbooks, Threat Model, API Docs & Final DoD Sign-off (14 files)
- **Prerequisites**: B49, B38 · **Parallelizable with**: -
- **Exit Criteria**: All 8 Quality Gates & Definition of Done verified 100%
- **Files**: `docs/guides/local-dev.md`, `docs/guides/add-a-tool.md`, `docs/guides/add-an-llm-provider.md`, `docs/guides/sandbox-providers.md`, `docs/guides/writing-agent-prompts.md`, `docs/runbooks/worker-stuck.md`, `docs/runbooks/sandbox-leak.md`, `docs/runbooks/llm-outage.md`, `docs/runbooks/cost-spike.md`, `docs/runbooks/db-migration.md`, `docs/runbooks/incident-response.md`, `docs/security/threat-model.md`, `docs/security/sandbox-hardening.md`, `docs/api/api-overview.md`

---

# Phase 2 Extension Batches (`B51`–`B130` · Selected Packs)

> ต่อยอดจาก Base (`B01`–`B50`, `961` ไฟล์) ตาม [manifest-ext.json](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/manifest-ext.json) และ [00-ext-vision.md](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/ext/00-ext-vision.md) · รวม **55 active batches (`1,449` ไฟล์ใหม่)** + `25` skipped batch slots (`E9`, `E8-ent`, `E11`, `E12-admin`, `E13`, `E14`, `E15`, และ 9 connectors)

## สรุปตาราง 55 Active Extension Batches (`B51`–`B130`)

| Batch | Scope (Pack) | ไฟล์ | Prerequisites | Parallel With | Exit Criteria (ตรวจได้จริง) |
|---|---|---:|---|---|---|
| `B51` | `E0` Stage 1 Docs (`7`), Ext Contracts Pt1 (`6`+tests) & Migrations `0009`–`0013` | 33 | `B50` | - | Stage 1 docs + `check_manifest.py --allow-planned` ผ่าน; contracts part 1 + migrations `0009`–`0013` up/down ผ่าน |
| `B52` | `E0` Ext Contracts Pt2 (`6`+tests), DB Models (`25`), Migrations `0015`–`0020` & Seeds (`2`) | 47 | `B51` | - | Migration chain `0008->0013->0015->0020` up/down + RLS IDOR test + idempotent seeds ผ่าน 100% |
| `B53` | `E0` DB Repositories (`21` repos + unit tests for key repos) | 23 | `B52` | - | Repository CRUD + owner isolation + `SKIP LOCKED` concurrency unit tests ผ่าน |
| `B54` | `E1` Connectors Core (`base`, `registry`, `service`, `vault`, `http`, `oauth/*`, rate-limit, audit) | 34 | `B53` | `B61`, `B68`, `B71` | Vault envelope encrypt/rotate + single-flight token refresh + PKCE state unit tests ผ่าน |
| `B55` | `E1` MCP Client (`client`, `stdio`/`http`/`sse` transports, `adapter`, `manager`, `allowlist`, `health`) | 21 | `B54` | `B58` | `stdio` sandbox-only test + HTTP SSRF block + rug-pull hash-change detection ผ่าน |
| `B58` | `E1` Connectors Group 1 (`gmail`, `google_calendar`, `google_drive`, `slack` + tests) | 32 | `B54` | `B55`, `B59` | Mock `respx` + `fake_oauth` 401/403/429 + `untrusted_wrapper` + write/send approval tests ผ่าน |
| `B59` | `E1` Connectors Group 2 (`github`, `notion`, `line` + tests) | 24 | `B54` | `B55`, `B58` | 7/7 selected connectors schema, pagination, least-privilege & risk classification tests ผ่าน |
| `B61` | `E3` Memory Store (`pgvector`, `fake`), Scopes, Access Control & Embedding Providers | 27 | `B53` | `B54`, `B68`, `B71` | VectorStore owner isolation + Gemini/Voyage/OpenAI-compat/cache `respx` unit tests ผ่าน |
| `B62` | `E3` Thai-Aware Chunking (`text`, `markdown`, `code`, `table`) & Ingestion Pipeline (`pipeline`, `extractors`, `dedupe`) | 21 | `B61` | - | Thai text non-midword split + multi-format extraction + resume/dedupe ingestion tests ผ่าน |
| `B63` | `E3` Hybrid Retrieval (`bm25`, `retriever` RRF, `rerank`, `mmr`, `citations`) & User Memory Policy | 25 | `B62` | - | Thai BM25+vector RRF + `user_memory/policy.py` blocks PII/cards + hard `forget` removes embeddings |
| `B64` | `E3` Memory Service Facade & 4 Tools (`memory_search`, `memory_save`, `memory_forget`, `knowledge_search`) | 19 | `B63` | - | `ToolContext` DI tool tests (no direct `memory` import in `tools`) + citation accuracy tests ผ่าน |
| `B65` | `E6` Scheduler Core (`cron` TZ/DST, `misfire`, `concurrency`, `quotas`, `failure_policy`, `runner`, `schedule_service`) | 19 | `B53` | `B61`, `B68` | DST transition tests + `FOR UPDATE SKIP LOCKED` dual-runner single-fire test ผ่าน |
| `B66` | `E6` Trigger System (`trigger_registry`, `event_matching`, `payload_templating`, `webhook`, `email`, `connector_event`) | 15 | `B65`, `B54` | - | Safe DSL matching (no eval) + HMAC webhook 401/dedupe + untrusted trigger payload wrapping ผ่าน |
| `B67` | `E6` Scheduler Tools (`schedule_create/list/cancel`) & Worker Loops (`scheduler_loop`, `trigger_ingest_worker`) | 16 | `B66` | - | High-risk `schedule_create` approval + Redis leader lock failover tests ผ่าน |
| `B68` | `E2` Skills Validator, Signing (`ed25519`), Permissions, Manifest & Versioning | 14 | `B53` | `B54`, `B61`, `B71` | 10+ malicious skill cases + invalid `ed25519`/hash rejected by validator tests |
| `B69` | `E2` Skills Loader (Progressive Disclosure), Matcher, Installer, Sandbox Sync & 2 Tools (`list_skills`, `read_skill`) | 18 | `B68` | - | Minimal context load (`name+desc`) + path-guarded `read_skill` + RO sandbox sync tests ผ่าน |
| `B70` | `E2` 10 Builtin Skills (`docx`, `pptx`, `xlsx`, `pdf`, `web-research`, `data-analysis`, `coding-python`, `frontend-design`, `deep-report`, `spreadsheet-modeling`) | 20 | `B69` | - | All 5 helper script tests (`inspect_docx`, `render_preview`, `scan_formulas`, `check_thai_glyphs`, `profile_csv`) ผ่าน |
| `B71` | `E4` Docgen Common (`theme`, `fonts`, `layout`, `images`, `validators`) & PPTX Builder/Preview/Validator | 28 | `B53` | `B54`, `B68` | WCAG AA contrast + Thai line-break + PPTX deck/layout/overflow validator unit tests ผ่าน |
| `B72` | `E4` Docgen DOCX (`builder`, `styles`, `toc`, `tables`, `citations`, `validator`) & XLSX (`builder`, `formulas`, `formatting`, `charts`, `validator`) | 26 | `B71` | - | DOCX TOC/tables/citations + XLSX formula allowlist & `#REF!` scanner unit tests ผ่าน |
| `B73` | `E4` Docgen PDF (`builder`, `thai_shaping`, `templates`, `from_html`, `merge_split`, `validator`) & Charts (`chart_spec`, `matplotlib`, `plotly`, `palettes`) | 21 | `B71` | `B72` | Thai glyph shaping/embedding check + colorblind-safe chart Thai labels tests ผ่าน |
| `B74` | `E4` Docgen HTML Reports (`builder`, `report`/`dashboard`/`article.html.j2`), Thumbnails & Convert | 10 | `B71` | `B72`, `B73` | Offline single-file HTML report + multi-format thumbnail + timeout conversion tests ผ่าน |
| `B75` | `E4` Document & Media Tools Pt1 (`docx_create`, `pptx_create`, `xlsx_create`, `pdf_create`, `chart_create`, `file_convert`, `image_generate`, `image_edit` + `image_generate/providers`) | 42 | `B74` | `B76` | Prompt moderation blocks violations + `respx` image provider mocks + validator feedback tests ผ่าน |
| `B76` | `E4` Media/Data Tools Pt2 (`ocr_extract`, `audio_transcribe`, `tts_speak`, `video_compose`, `data_profile`, `sql_query`, `email_send` + STT/TTS providers) | 42 | `B74`, `B58` | `B75` | Read-only DuckDB blocks writes/ATTACH + high-risk `email_send` approval + STT/TTS mocks ผ่าน |
| `B77` | `E7` Agent Orchestration (`graph`, `executor`, `map_reduce`, `shard`, `aggregator`, `progress`, `budget_split`) | 16 | `B53` | `B78`, `B79` | Cycle rejection + `N=50` mock wide-research bounded concurrency/budget split tests ผ่าน |
| `B78` | `E7` Agent Quality (`self_check`, `citation_check`, `fact_cross_check`, `hallucination_guard`, `language_quality`, `rubrics`) | 14 | `B77` | `B79` | `self_check` revises missing sections `<= 2` rounds + uncited number/Thai-EN mismatch detection ผ่าน |
| `B79` | `E7` Agent Safety (`moderation`, `policy_engine`, `pii_guard`, `egress_audit`) | 9 | `B53` | `B77`, `B78` | `PolicyDenied` on disallowed tool + outbound PII/card check + egress audit record tests ผ่าน |
| `B80` | `E7` Learning (`feedback_ingest`, `trajectory_export`, `prompt_registry`, `ab_assign`, `regression_guard`) & Long Horizon (`wake_scheduler`, `compaction`, `handoff`, `resume_policy`) | 20 | `B79` | `B81` | Regression blocker test + consent-gated PII-free export + sleep/wake worker release tests ผ่าน |
| `B81` | `E7` Templates (`library`, `renderer`, `12 builtin YAMLs`), `modes_ext`, Agent Prompts (`6`) & Integration Flows (`connector`/`skills`/`memory`, excl. `billing_flow`) | 29 | `B59`, `B64`, `B70`, `B80` | - | 12 templates instantiate + untrusted var wrapping + flows work with `E9` excluded cleanly |
| `B82` | `E5` Browser Extension Tools (`tabs`, `upload_file`, `download_wait`, `select_option`, `hover`, `drag`, `screenshot_full`, `request_takeover`) | 31 | `B53` | `B83` | Path-guarded upload/download quarantine + `request_takeover` pauses loop without CAPTCHA bypass ผ่าน |
| `B83` | `E5` Toolserver Takeover Core (`display_server`, `vnc_server`, `novnc_proxy`, `input_injector`, `takeover_state`, `captcha_detector`, `browser_profile`, `tab_manager`, `file_chooser`) | 18 | `B82` | `B84` | Read-only x11vnc default + input rate-limit drop + loopback websockify + CAPTCHA detector ผ่าน |
| `B84` | `E5` Toolserver Recordings/Safety (`download_manager`, `har_recorder`, `screen_recorder`, `permission_prompts`), Routers (`takeover`, `recordings`), `profile_vault`, `takeover_gateway`, `profile_sync_worker` | 16 | `B83` | - | HAR auth/cookie redaction + encrypted profile vault + signed short-TTL WS URL gateway tests ผ่าน |
| `B85` | `API+Worker` `E1`/`E2`/`E3` (`connectors`, `mcp`, `skills`, `memory`, `knowledge` routers, `connector_service`, `ingestion_worker`) | 14 | `B55`, `B64`, `B69` | `B86` | API routers + SSRF/secret protection + resumable Redis ingestion worker unit tests ผ่าน |
| `B86` | `API+Worker` `E5`/`E6`/`E7` (`schedules`, `triggers`, `templates`, `feedback`, `takeover` routers, `template`/`feedback_service`, `wake_worker`, `template_repo` checks) | 16 | `B67`, `B81`, `B84` | `B85` | `ADR-013` verified (`api` never imports `agent_core`/`sandbox`) + webhook 401/413 + takeover WS tests ผ่าน |
| `B87` | `API` Auth & Middleware Ext (`plan_limits`, `idempotency`, `maintenance`, `session_cookies`, `device_flow`) | 8 | `B53` | `B88`, `B89` | `Idempotency-Key` 24h replay + CSRF double-submit + 503 maintenance write-block tests ผ่าน |
| `B88` | `API` Sharing Service (`apps/api/services/share_service.py` + unit test) | 2 | `B53` | `B87` | Token-hashed public replay share link create & immediate revocation unit test ผ่าน |
| `B89` | `E10` Notifications Package (excl. `credit_low.j2`), Channels (`email`, `webpush`, `in_app`, `slack`, `line`, `webhook`), Router & `notification_worker` | 35 | `B53`, `B58` | `B90` | Matrix preferences + dedupe window + Jinja HTML escaping + async notification worker tests ผ่าน |
| `B90` | `E10` Platform Core (`feature_flags`, `webhooks_out`, `analytics`, `kill_switch`, `maintenance_mode`, `status`, `server_messages` th/en), Routers (`webhook_endpoints`, `status`) & `webhook_dispatch_worker` | 40 | `B53`, `B87` | `B89` | Env override flags + HMAC/SSRF outbound webhook dispatcher + `<=5s` kill-switch test ผ่าน |
| `B91` | `E10` Retention & PDPA Compliance (`legal_hold`, `anonymizer`, `export_builder`, `jobs`, `pdpa`), `retention_worker`, `privacy` Router & Service | 17 | `B90` | - | PDPA export completeness + legal hold block + anonymized audit retention unit tests ผ่าน |
| `B92` | `E8-basic` Orgs Core (`permissions`, `rbac`, `policy`, `policy_cache`, `org_service`, `member_service`, `invitation_service`, `workspace_service`, `sharing`, `seat_management`, `byok`) | 23 | `B91` | - | Complete role×permission matrix + deny-wins `PolicyEvaluator` + Redis pub/sub policy cache + BYOK ผ่าน |
| `B93` | `E8-basic` Org API Layer (`org_context` middleware, `orgs`, `members`, `invitations`, `policies`, `workspaces` routers) | 12 | `B92` | - | Non-member `403` + policy optimistic lock `409` + last-owner deletion guard + single-use invite ผ่าน |
| `B98` | `E12-web-ui` `@agent/ui` Core (`package.json`, Storybook, tokens, utils, axe helper) + Batch 1 Components (`Button`..`Dropdown` 7 dirs) | 49 | `B51` | `B54`–`B93` | Storybook builds + WCAG-AA color/Thai typography token tests + 7 component Vitest+axe suites ผ่าน |
| `B99` | `E12-web-ui` `@agent/ui` Batch 2 (`Accordion`, `Alert`, `Avatar`, `Badge`, `Banner`, `Breadcrumb`, `Calendar`, `Checkbox`, `Chip`) | 36 | `B98` | - | Thai BE Calendar locale + keyboard nav + 9 component Vitest+axe suites ผ่าน |
| `B100` | `E12-web-ui` `@agent/ui` Batch 3 (`Combobox`, `CommandPalette`, `DataTable`, `DatePicker`, `Drawer`, `EmptyState`, `FileDropzone`, `Form`, `Kbd`) | 34 | `B98` | `B99` | Thai IME Combobox + 10k-row DataTable virtualization + ⌘K palette Vitest+axe suites ผ่าน |
| `B101` | `E12-web-ui` `@agent/ui` Batch 4 (`Menu`, `Pagination`, `Popover`, `Progress`, `RadioGroup`, `SearchInput`, `Select`, `Slider`) | 31 | `B98` | `B99`, `B100` | Typeahead Select + debounced SearchInput + slider/radio keyboard Vitest+axe suites ผ่าน |
| `B102` | `E12-web-ui` `@agent/ui` Batch 5 (`Spinner`, `Stepper`, `Switch`, `Table`, `Textarea`, `Timeline`, `TreeView`, `VirtualList`) | 32 | `B98` | `B101` | Grapheme Thai counter Textarea + 5k VirtualList + TreeView a11y Vitest+axe suites ผ่าน |
| `B104` | `E12-web-ui` Web Stores (`org`/`notification`/`command`), i18n Catalogs (`7` locales + `check-keys`), `lib` (`6`), `hooks` (`13`, excl. `use-billing`) | 46 | `B102`, `B85`–`B93` | - | `check-keys.test.ts` 100% key parity across 7 locales + cron-human + takeover-socket + hook tests ผ่าน |
| `B105` | `E12-web-ui` Web Connectors & Skills Pages (`5` App Router pages + `12` components) | 26 | `B104` | `B106`, `B107` | OAuth least-privilege dialog + MCP HTTPS/env_refs form + skill install consent tests ผ่าน |
| `B106` | `E12-web-ui` Web Memory, Knowledge, Schedules & Templates Pages (`7` App Router pages + `15` components) | 33 | `B104` | `B105`, `B107` | Memory delete confirmation + live ingestion status + CronBuilder next-5 runs + template vars ผ่าน |
| `B107` | `E12-web-ui` Web Onboarding, Org, Notifications, Privacy/Vault/Webhooks & Status Pages (`9` pages + `13` components, excl. sso/audit/billing) | 31 | `B104` | `B105`, `B106` | PolicyEditor preview + PreferenceMatrix + PDPA DataRequestPanel + ErrorBoundary Vitest suites ผ่าน |
| `B108` | `E12-web-ui` Web Takeover Page + Chat & Computer Extensions (`takeover/page.tsx` + `15` components, excl. `CreditLowBanner`) | 26 | `B104` | `B105`–`B107` | `VncViewer` / `TakeoverPanel` + `WideResearchProgress` + `CitationList` + `FeedbackBar` tests ผ่าน |
| `B126` | `E16` Eval Infra (`10` graders, `8` suites excl. `cost.yaml`, `7` rubrics, `6` datasets, `4` harness tools + tests, `9` fake servers excl. `fake_stripe`, `3` fixtures) | 61 | `B53` | Parallel across packs | All 10 grader & 4 eval harness unit tests ผ่าน + fake OAuth/Gmail/Slack/MCP/SMTP harness ready |
| `B127` | `E16` Eval YAML Tasks Pt1 (`E001`–`E050`: Thai, Connectors, MCP, Memory, Scheduler, Docs/Media) | 50 | `B126` | Parallel per pack | Tasks `E001`–`E050` validate cleanly and pass mock/live pack gates as each pack activates |
| `B128` | `E16` Eval YAML Tasks Pt2 (`E051`–`E088`, `E091`–`E100`: Coding, Browser, Security, Wide Research, Long-Horizon, PDPA; excl. `E089`–`E090`) | 48 | `B126`, `B127` | Parallel per pack | Tasks `E051`–`E100` (excl. `E089`–`E090`) pass `security`/`long_horizon`/`regression` suites |
| `B129` | `E16` Extension Test Suites (`15` integration, `9` security, `2` chaos, `1` Locust load, `8` Playwright E2E incl. a11y & visual) | 35 | `B93`, `B108`, `B128` | - | Full integration + security (`cross_org_idor`, `takeover_hijack`, `mcp_malicious`, `token_vault`) + Playwright ผ่าน |
| `B130` | `E16` Extension Guides (`4`), Runbooks (`5`) & Security Docs (`5`) | 14 | `B129` | - | 14 operational docs complete, linked, and verified against implemented packs; full regression gate passed |
| **Total** | **55 Active Extension Batches (`12` Selected Packs)** | **1,449** | - | - | `check_manifest.py` (combined `2,410`), `loc_report --max-loc 300 --strict`, `lint-imports`, `pytest`, Playwright, `E001`–`E100` |

## ตาราง Deferred / Skipped Batch Slots (`25` Slots Excluded by Confirmed Scope)

| Slot Range | Deferred Pack / Scope | Reason | Future Activation Note |
|---|---|---|---|
| `B56`–`B57`, `B60` | `E1-unselected` (9 connectors: `google_docs`, `google_sheets`, `discord`, `linear`, `jira`, `outlook`, `onedrive`, `dropbox`, `airtable`) | โฟกัส 7 connectors หลักก่อน | Add independently using `docs/guides/add-a-connector.md` |
| `B94` | `E8-enterprise` (SSO OIDC/SAML, SCIM, `audit_export`, `data_residency`, `sso`/`audit` UI pages) | ยังไม่ขายองค์กรระดับ Enterprise SSO/SCIM | Unlocks on top of `B92`–`B93` |
| `B95`–`B97` | `E9` (Billing, Credits, Stripe, PromptPay, `credit_ledger`, `0014_billing.py`, `cost.yaml`, `E089`–`E090`) | ยังไม่เปิดรับชำระเงินในรอบนี้ | Reserved DB migration `0014` slot documented in `05-migration-plan.md` |
| `B103`, `B109`–`B111` | `E12-admin` (`apps/admin/*` App Router pages, `admin_service`, `admin_*` routers) | ลดภาระ admin portal แยก | Use API/CLI & Grafana dashboards meanwhile |
| `B112`–`B118` | `E11` (K8s operator, Firecracker, gVisor, egress proxy, image variants) & `E15` (Terraform, Helm, ArgoCD, K8s ops) | คง Docker/E2B/Fly/Render จาก Phase 1 | Keeps runtime simple before high-scale multi-tenant |
| `B119`–`B121` | `E14` (Python SDK, TS SDK, CLI ext, examples, docs-site) | ใช้ REST/SSE API และ Web UI โดยตรงก่อน | Builds on stabilized `/v1` OpenAPI contracts |
| `B122`–`B125` | `E13` (Expo mobile app, Maestro mobile E2E) | ใช้ responsive web + PWA จาก `apps/web` | Consumes same `/v1` SSE/Auth APIs later |

## ลำดับ Pack-by-Pack Promotion Gates (ดูรายละเอียดใน `04-ext-acceptance.md`)
1. `E0` (`B51`–`B53`): Migrations `0009`–`0013` & `0015`–`0020` + RLS isolation ผ่าน
2. `E1` (`B54`–`B55`, `B58`–`B59`, `B85`): OAuth vault + sandboxed stdio MCP + 7 connectors (`ext_connectors`, `ext_mcp`)
3. `E3` (`B61`–`B64`, `B85`): Real pgvector + Thai citation + forget (`ext_memory`, `ext_knowledge`)
4. `E6` (`B65`–`B67`, `B86`): Single-fire leader lock + DST/misfire + signed webhooks (`ext_scheduler`, `ext_triggers`)
5. `E2` (`B68`–`B70`, `B85`): Signed skills + RO sandbox mount + 10 builtin skills (`ext_skills`)
6. `E4` (`B71`–`B76`): LibreOffice Thai glyph + `#REF!` check + read-only DuckDB + moderation (`ext_docgen`, `ext_media`)
7. `E7` (`B77`–`B81`, `B86`): Wide research bounded `N=50` + `self_check <= 2` + `PolicyEvaluator` (`ext_wide_research`, `ext_templates`)
8. `E5` (`B82`–`B84`, `B86`): Authenticated Xvfb/noVNC takeover + encrypted profile + MP4 (`ext_takeover`)
9. `E10` (`B87`–`B91`): PDPA zip/wipe + outbound webhook SSRF + `<=5s` kill switch (`ext_notifications`, `ext_pdpa`)
10. `E8-basic` (`B92`–`B93`): RBAC matrix + optimistic policy lock + cross-org IDOR zero leaks (`ext_orgs`)
11. `E12-web-ui` (`B98`–`B102`, `B104`–`B108`): Storybook + `axe` 0 violations + 7-locale key parity + Playwright E2E
12. `E16` (`B126`–`B130`): Smoke/Security PR gates + 98 nightly eval benchmarks + 14 runbooks/security docs
