# PROGRESS — สถานะความคืบหน้าราย Batch และรายไฟล์

> **เอกสารแผน Stage 1 (`PROGRESS.md`)** · อัปเดตอัตโนมัติใน Stage 2+ ด้วย `scripts/check_manifest.py`

## สถานะปัจจุบัน (Current Pointer)
- **Current Stage**: Stage 1 (PLAN) เสร็จสมบูรณ์ — รอผู้ใช้ยืนยันก่อนเข้า Stage 2 (SCAFFOLD)
- **Next Batch**: `B01` & `B02` (Scaffold + Contracts + Config + Dev Compose + `check_manifest.py`)
- **Total Tracked Files**: 961 (`written`: 12, `planned`: 949, `tested`: 0, `reviewed`: 0)
- **Blockers / Open Questions**: ไม่มี (ยืนยันครบแล้ว: Docker-local first + pluggable SandboxProvider, SearXNG primary + fallback, Cloud-agnostic Docker Compose / Lightning AI / Render, Multi-user + OAuth + Quota + DEV_SINGLE_USER_BYPASS, UI default th/en, Cost Guard $1.00 / 30 min / 80 steps)

## ความคืบหน้าตาม Batch (B01–B50)

| Batch | Scope | Total | Planned | Written | Tested | Reviewed | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `B01` | Contracts & Root Docs/Workspace | 70 | 58 | 12 | 0 | 0 | in_progress (Stage 1) |
| `B02` | Config, Dev Compose (incl. SearXNG), CI & Tooling Scripts | 33 | 33 | 0 | 0 | 0 | planned |
| `B03` | Database Models, Repos, Migrations & Observability | 81 | 81 | 0 | 0 | 0 | planned |
| `B04` | LLM Core, Message/Schema Converters & Providers | 25 | 25 | 0 | 0 | 0 | planned |
| `B05` | LLM Router, Fallback Chain, Retry, Breaker, Cache & Client | 25 | 25 | 0 | 0 | 0 | planned |
| `B06` | Security Guardrails (Path, Command, SSRF, Injection, Scrub, JWT) | 35 | 35 | 0 | 0 | 0 | planned |
| `B07` | Sandbox Base Providers, Docker-Local Primary Provider, Resource Limits & Image | 13 | 13 | 0 | 0 | 0 | planned |
| `B08` | Sandbox Manager (Docker-Local Default), Lifecycle, Auth Tokens & HTTP Client | 12 | 12 | 0 | 0 | 0 | planned |
| `B09` | Tool Server (Docker-Local Runtime) & Tools Base Registry/Executor | 38 | 38 | 0 | 0 | 0 | planned |
| `B10` | Core Shell & File Tools (shell_*, file_*) + Docker-Local Roundtrip | 37 | 37 | 0 | 0 | 0 | planned |
| `B11` | Agent Core State, Machine, Modes, Budget, Checkpointer & Emitter | 16 | 16 | 0 | 0 | 0 | planned |
| `B12` | Agent Core Planner, Reflector, Loop Detector, Dispatcher & Prompts | 25 | 25 | 0 | 0 | 0 | planned |
| `B13` | Agent Core StepRunner, Loop, Runtime & CLI App | 12 | 12 | 0 | 0 | 0 | planned |
| `B14` | Deterministic LLM Scripts & Sample Fixtures | 4 | 4 | 0 | 0 | 0 | planned |
| `B15` | Context Token Budget, History Window & Cache Prompt Layout | 6 | 6 | 0 | 0 | 0 | planned |
| `B16` | Context Compactor, Summarizer, Dedupe & Result Pruner | 8 | 8 | 0 | 0 | 0 | planned |
| `B17` | Context Notes Manager, File Offload, Relevance & Serializer | 9 | 9 | 0 | 0 | 0 | planned |
| `B18` | API Middleware/SSE/Queue Publisher & Worker Streams/Lock/Bus | 32 | 32 | 0 | 0 | 0 | planned |
| `B19` | API Core Routers & Worker Runner/Consumer/Heartbeat | 29 | 29 | 0 | 0 | 0 | planned |
| `B20` | Worker Crash Recovery, Shutdown, Reaper & API Integration Suite | 10 | 10 | 0 | 0 | 0 | planned |
| `B21` | Tool Server Browser (Playwright/DOM/Frames) & Python Runner | 12 | 12 | 0 | 0 | 0 | planned |
| `B22` | Web Search Providers (SearXNG Primary + Brave/Tavily/Serper), HTML Cleaner & Fetch | 20 | 20 | 0 | 0 | 0 | planned |
| `B23` | Browser Tools (navigate, view, click, type, scroll, key, console) | 32 | 32 | 0 | 0 | 0 | planned |
| `B24` | Python Exec, Expose Port & Deploy Site Tools | 12 | 12 | 0 | 0 | 0 | planned |
| `B25` | Agent Core Parallel Executor, Approval Gate, Inbox & Verifier | 13 | 13 | 0 | 0 | 0 | planned |
| `B26` | Agent Orchestration Tools (todo_update, ask_user, notify, subagent, finish) | 20 | 20 | 0 | 0 | 0 | planned |
| `B27` | Subagent Manager, Roles, Prompts & Approval/Subagent Integration | 9 | 9 | 0 | 0 | 0 | planned |
| `B28` | Web Config, Design Tokens, i18n (th/en), API/SSE Clients & Stores | 31 | 31 | 0 | 0 | 0 | planned |
| `B29` | Web AppShell, Sidebar, TopBar, Theme/Lang, MobileNav & UI Primitives | 22 | 22 | 0 | 0 | 0 | planned |
| `B30` | Web Auth Pages/OAuth Forms & Core Task/Media/Scroll Hooks | 13 | 13 | 0 | 0 | 0 | planned |
| `B31` | Web Chat Panel, Virtualized MessageList, Composer (IME) & Uploads | 16 | 16 | 0 | 0 | 0 | planned |
| `B32` | Web Plan Panel, Todo Rows, TaskStatusBadge & BudgetMeter | 8 | 8 | 0 | 0 | 0 | planned |
| `B33` | Web Computer Views (Terminal, Browser, ToolCall, Files, Preview) + Stream | 12 | 12 | 0 | 0 | 0 | planned |
| `B34` | Web File Tree & Viewers (Markdown, Code, PDF, Deliverable Download) | 14 | 14 | 0 | 0 | 0 | planned |
| `B35` | Web ComputerPanel, TimelineScrubber, Takeover, AskUser & Approval Cards | 13 | 13 | 0 | 0 | 0 | planned |
| `B36` | Web Home, Task List/History, NewTaskDialog & 2-Pane Task Page | 13 | 13 | 0 | 0 | 0 | planned |
| `B37` | Web Settings, API Keys Table, Usage Chart & Public Share Replay Page | 13 | 13 | 0 | 0 | 0 | planned |
| `B38` | Web Playwright E2E Suite (Desktop Chromium & Mobile iPhone 13) | 5 | 5 | 0 | 0 | 0 | planned |
| `B39` | API Multi-User Auth (OAuth PKCE, JWT, API Keys, /v1/me) | 14 | 14 | 0 | 0 | 0 | planned |
| `B40` | API Quota Enforcement, Usage Ledger & Redis Sliding-Window Rate Limit | 8 | 8 | 0 | 0 | 0 | planned |
| `B41` | API Billing Webhooks, Public Share Replay, Admin Kill & Notifications | 10 | 10 | 0 | 0 | 0 | planned |
| `B42` | API Uploads Scan, Signed File Downloads, Sandbox Gateway & IDOR Tests | 13 | 13 | 0 | 0 | 0 | planned |
| `B43` | Production Sandbox Pool (2-5 Warm), TTL Reaper & Sandbox Quotas | 6 | 6 | 0 | 0 | 0 | planned |
| `B44` | Workspace Snapshot/Restore, Port Scanner & Signed Port Proxy | 9 | 9 | 0 | 0 | 0 | planned |
| `B45` | Remote VM Sandbox Providers (E2B & Fly Machines) | 4 | 4 | 0 | 0 | 0 | planned |
| `B46` | Network Egress Policy Enforcement, Grafana Dashboards & Alert Rules | 6 | 6 | 0 | 0 | 0 | planned |
| `B47` | Agent-Eval Runner, 8 Graders, 25 YAML Eval Tasks & Ops Scripts | 58 | 58 | 0 | 0 | 0 | planned |
| `B48` | Full Security Suite, Security CI & Nightly Eval CI Workflows | 8 | 8 | 0 | 0 | 0 | planned |
| `B49` | Chaos & Load Tests, Production Dockerfiles, Lightning AI, Render Blueprint & Deploy CI | 13 | 13 | 0 | 0 | 0 | planned |
| `B50` | Operational Guides, Runbooks, Threat Model, API Docs & Final DoD Sign-off | 14 | 14 | 0 | 0 | 0 | planned |

## รายการไฟล์ที่เขียนแล้วใน Stage 1 (12 files)

- [x] `docs/plan/00-vision.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/01-architecture.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/CONTRACTS.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/MANIFEST.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/manifest.json` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/BATCHES.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/PROGRESS.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/DECISIONS.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/GLOSSARY.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/05-risks.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/06-test-strategy.md` (`B01`) — `written` (Stage 1 Plan)
- [x] `docs/plan/07-acceptance.md` (`B01`) — `written` (Stage 1 Plan)

## Session Handoff Notes
- ห้ามเขียนไฟล์โค้ดแอป (`packages/*`, `apps/*`) จนกว่าผู้ใช้จะอนุมัติ Stage 1 และเข้าสู่ Stage 2
- เมื่อเริ่ม Stage 2 (`B01`–`B02`): สร้างโครง monorepo + `scripts/check_manifest.py` + `pyproject.toml`/`package.json` + `packages/contracts` + `infra/docker-compose.yml` แล้วรายงานผลรันจริงก่อนเข้า Stage 3
