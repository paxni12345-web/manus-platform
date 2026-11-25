# PROGRESS — สถานะความคืบหน้าราย Batch และรายไฟล์

> **เอกสารแผน Stage 1 (`PROGRESS.md`)** · อัปเดตอัตโนมัติใน Stage 2+ ด้วย `scripts/check_manifest.py`

## สถานะปัจจุบัน (Current Pointer)
- **Current Stage**: Phase 1 (`B01`–`B50`, `961` ไฟล์, `94e4bc4`), Phase 2 Ext1 (`B51`–`B130`, `1,449` ไฟล์, `74a0251`) และ **Phase 3 Ext2 Stage 1 (`B466`, `13` ไฟล์, `6a0c5df`)** เสร็จสมบูรณ์ — ยืนยันขอบเขตทั้งหมดแล้ว กำลังดำเนินการ `B467` (`E30`)
- **Next Batch**: `B467` (`E30` Blind Verifier Core & `contracts/verify.py`, `45` files) — กำลังเขียนโค้ด
- **Total Tracked Files**: 4226 (`written`: 4226, `planned`: 0, `tested`: 0, `reviewed`: 0)
- **Blockers / Open Questions**: ยืนยัน Stage 1 ครบ (`E17` 30 connectors โดย `stripe` เป็น read-only + approval ทุก write/send/pay, `E25` `web_widget`/`line_oa`/`telegram`/`discord`, `E27` 113 ไฟล์) · **Live Gate Waiver (`ADR-015`)**: คง feature flags ของ Ext1 และ Ext2 (`ext2_*`) ปิด (`False`) ทั้งหมดจนกว่า live Docker/LLM/pilot gates และ per-pack checklists จะผ่านครบ

## ความคืบหน้าตาม Batch (B01–B50)

| Batch | Scope | Total | Planned | Written | Tested | Reviewed | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `B01` | Contracts & Root Docs/Workspace | 70 | 0 | 70 | 0 | 0 | complete |
| `B02` | Config, Dev Compose (incl. SearXNG), CI & Tooling Scripts | 33 | 0 | 33 | 0 | 0 | complete |
| `B03` | Database Models, Repos, Migrations & Observability | 81 | 0 | 81 | 0 | 0 | complete |
| `B04` | LLM Core, Message/Schema Converters & Providers | 25 | 0 | 25 | 0 | 0 | complete |
| `B05` | LLM Router, Fallback Chain, Retry, Breaker, Cache & Client | 25 | 0 | 25 | 0 | 0 | complete |
| `B06` | Security Guardrails (Path, Command, SSRF, Injection, Scrub, JWT) | 35 | 0 | 35 | 0 | 0 | complete |
| `B07` | Sandbox Base Providers, Docker-Local Primary Provider, Resource Limits & Image | 13 | 0 | 13 | 0 | 0 | complete |
| `B08` | Sandbox Manager (Docker-Local Default), Lifecycle, Auth Tokens & HTTP Client | 12 | 0 | 12 | 0 | 0 | complete |
| `B09` | Tool Server (Docker-Local Runtime) & Tools Base Registry/Executor | 38 | 0 | 38 | 0 | 0 | complete |
| `B10` | Core Shell & File Tools (shell_*, file_*) + Docker-Local Roundtrip | 37 | 0 | 37 | 0 | 0 | complete |
| `B11` | Agent Core State, Machine, Modes, Budget, Checkpointer & Emitter | 16 | 0 | 16 | 0 | 0 | complete |
| `B12` | Agent Core Planner, Reflector, Loop Detector, Dispatcher & Prompts | 25 | 0 | 25 | 0 | 0 | complete |
| `B13` | Agent Core StepRunner, Loop, Runtime & CLI App | 12 | 0 | 12 | 0 | 0 | complete |
| `B14` | Deterministic LLM Scripts & Sample Fixtures | 4 | 0 | 4 | 0 | 0 | complete |
| `B15` | Context Token Budget, History Window & Cache Prompt Layout | 6 | 0 | 6 | 0 | 0 | complete |
| `B16` | Context Compactor, Summarizer, Dedupe & Result Pruner | 8 | 0 | 8 | 0 | 0 | complete |
| `B17` | Context Notes Manager, File Offload, Relevance & Serializer | 9 | 0 | 9 | 0 | 0 | complete |
| `B18` | API Middleware/SSE/Queue Publisher & Worker Streams/Lock/Bus | 32 | 0 | 32 | 0 | 0 | complete |
| `B19` | API Core Routers & Worker Runner/Consumer/Heartbeat | 29 | 0 | 29 | 0 | 0 | complete |
| `B20` | Worker Crash Recovery, Shutdown, Reaper & API Integration Suite | 10 | 0 | 10 | 0 | 0 | complete |
| `B21` | Tool Server Browser (Playwright/DOM/Frames) & Python Runner | 12 | 0 | 12 | 0 | 0 | complete |
| `B22` | Web Search Providers (SearXNG Primary + Brave/Tavily/Serper), HTML Cleaner & Fetch | 20 | 0 | 20 | 0 | 0 | complete |
| `B23` | Browser Tools (navigate, view, click, type, scroll, key, console) | 32 | 0 | 32 | 0 | 0 | complete |
| `B24` | Python Exec, Expose Port & Deploy Site Tools | 12 | 0 | 12 | 0 | 0 | complete |
| `B25` | Agent Core Parallel Executor, Approval Gate, Inbox & Verifier | 13 | 0 | 13 | 0 | 0 | complete |
| `B26` | Agent Orchestration Tools (todo_update, ask_user, notify, subagent, finish) | 20 | 0 | 20 | 0 | 0 | complete |
| `B27` | Subagent Manager, Roles, Prompts & Approval/Subagent Integration | 9 | 0 | 9 | 0 | 0 | complete |
| `B28` | Web Config, Design Tokens, i18n (th/en), API/SSE Clients & Stores | 31 | 0 | 31 | 0 | 0 | complete |
| `B29` | Web AppShell, Sidebar, TopBar, Theme/Lang, MobileNav & UI Primitives | 22 | 0 | 22 | 0 | 0 | complete |
| `B30` | Web Auth Pages/OAuth Forms & Core Task/Media/Scroll Hooks | 13 | 0 | 13 | 0 | 0 | complete |
| `B31` | Web Chat Panel, Virtualized MessageList, Composer (IME) & Uploads | 16 | 0 | 16 | 0 | 0 | complete |
| `B32` | Web Plan Panel, Todo Rows, TaskStatusBadge & BudgetMeter | 8 | 0 | 8 | 0 | 0 | complete |
| `B33` | Web Computer Views (Terminal, Browser, ToolCall, Files, Preview) + Stream | 12 | 0 | 12 | 0 | 0 | complete |
| `B34` | Web File Tree & Viewers (Markdown, Code, PDF, Deliverable Download) | 14 | 0 | 14 | 0 | 0 | complete |
| `B35` | Web ComputerPanel, TimelineScrubber, Takeover, AskUser & Approval Cards | 13 | 0 | 13 | 0 | 0 | complete |
| `B36` | Web Home, Task List/History, NewTaskDialog & 2-Pane Task Page | 13 | 0 | 13 | 0 | 0 | complete |
| `B37` | Web Settings, API Keys Table, Usage Chart & Public Share Replay Page | 13 | 0 | 13 | 0 | 0 | complete |
| `B38` | Web Playwright E2E Suite (Desktop Chromium & Mobile iPhone 13) | 5 | 0 | 5 | 0 | 0 | complete |
| `B39` | API Multi-User Auth (OAuth PKCE, JWT, API Keys, /v1/me) | 14 | 0 | 14 | 0 | 0 | complete |
| `B40` | API Quota Enforcement, Usage Ledger & Redis Sliding-Window Rate Limit | 8 | 0 | 8 | 0 | 0 | complete |
| `B41` | API Billing Webhooks, Public Share Replay, Admin Kill & Notifications | 10 | 0 | 10 | 0 | 0 | complete |
| `B42` | API Uploads Scan, Signed File Downloads, Sandbox Gateway & IDOR Tests | 13 | 0 | 13 | 0 | 0 | complete |
| `B43` | Production Sandbox Pool (2-5 Warm), TTL Reaper & Sandbox Quotas | 6 | 0 | 6 | 0 | 0 | complete |
| `B44` | Workspace Snapshot/Restore, Port Scanner & Signed Port Proxy | 9 | 0 | 9 | 0 | 0 | complete |
| `B45` | Remote VM Sandbox Providers (E2B & Fly Machines) | 4 | 0 | 4 | 0 | 0 | complete |
| `B46` | Network Egress Policy Enforcement, Grafana Dashboards & Alert Rules | 6 | 0 | 6 | 0 | 0 | complete |
| `B47` | Agent-Eval Runner, 8 Graders, 25 YAML Eval Tasks & Ops Scripts | 58 | 0 | 58 | 0 | 0 | complete |
| `B48` | Full Security Suite, Security CI & Nightly Eval CI Workflows | 8 | 0 | 8 | 0 | 0 | complete |
| `B49` | Chaos & Load Tests, Production Dockerfiles, Lightning AI, Render Blueprint & Deploy CI | 13 | 0 | 13 | 0 | 0 | complete |
| `B50` | Operational Guides, Runbooks, Threat Model, API Docs & Final DoD Sign-off | 14 | 0 | 14 | 0 | 0 | complete |

## ความคืบหน้าตาม Batch (Phase 2 Extension · B51–B130 Active)

| Batch | Scope | Total | Planned | Written | Tested | Reviewed | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `B51` | E0 Stage 1 Docs, Contracts Pt1 & Migrations 0009-0013 | 33 | 0 | 33 | 0 | 0 | complete |
| `B52` | E0 Contracts Pt2, DB Models, Migrations 0015-0020 & Seeds | 47 | 0 | 47 | 0 | 0 | complete |
| `B53` | E0 DB Repositories (21 repos + unit tests) | 23 | 0 | 23 | 0 | 0 | complete |
| `B54` | E1 Connectors Core, OAuth Flow & Encrypted Vault | 34 | 0 | 34 | 0 | 0 | complete |
| `B55` | E1 MCP Client, Sandboxed Stdio/HTTP/SSE & Rug-Pull Health | 21 | 0 | 21 | 0 | 0 | complete |
| `B58` | E1 Connectors Pt1 (Gmail, Google Calendar, Google Drive, Slack) | 32 | 0 | 32 | 0 | 0 | complete |
| `B59` | E1 Connectors Pt2 (GitHub, Notion, LINE) | 24 | 0 | 24 | 0 | 0 | complete |
| `B61` | E3 Memory Store (pgvector/Fake), Scopes & Embedding Providers | 27 | 0 | 27 | 0 | 0 | complete |
| `B62` | E3 Thai-Aware Chunking & Resumable Ingestion Pipeline | 21 | 0 | 21 | 0 | 0 | complete |
| `B63` | E3 Hybrid Retrieval (BM25 + RRF + MMR) & User Memory Policy | 25 | 0 | 25 | 0 | 0 | complete |
| `B64` | E3 MemoryService Facade & 4 Memory/Knowledge Tools | 19 | 0 | 19 | 0 | 0 | complete |
| `B65` | E6 Scheduler Core (TZ/DST Cron, SKIP LOCKED Runner, Misfire) | 19 | 0 | 19 | 0 | 0 | complete |
| `B66` | E6 Trigger Registry, Safe Event DSL, Webhook/Email/Connector Triggers | 15 | 0 | 15 | 0 | 0 | complete |
| `B67` | E6 Schedule Tools (create/list/cancel) & Scheduler/Trigger Workers | 16 | 0 | 16 | 0 | 0 | complete |
| `B68` | E2 Skills Manifest, Security Validator & ed25519 Signing | 14 | 0 | 14 | 0 | 0 | complete |
| `B69` | E2 Skills Loader, Matcher, Installer, Sandbox Sync & 2 Tools | 18 | 0 | 18 | 0 | 0 | complete |
| `B70` | E2 10 Builtin Skills & Inspector/Preview/Thai Helper Scripts | 20 | 0 | 20 | 0 | 0 | complete |
| `B71` | E4 Docgen Common (Themes/Thai Fonts/Layout) & PPTX Builder/Validator | 28 | 0 | 28 | 0 | 0 | complete |
| `B72` | E4 Docgen DOCX (TOC/Citations) & XLSX (Formulas/Calc Validator) | 26 | 0 | 26 | 0 | 0 | complete |
| `B73` | E4 Docgen PDF (Thai Shaping/HTML Print) & Matplotlib/Plotly Charts | 21 | 0 | 21 | 0 | 0 | complete |
| `B74` | E4 Docgen Single-File HTML Reports, Thumbnails & Converter | 10 | 0 | 10 | 0 | 0 | complete |
| `B75` | E4 Docgen & Image Tools Pt1 + Image Providers & Moderation | 42 | 0 | 42 | 0 | 0 | complete |
| `B76` | E4 Media/Audio/Video/Data Tools Pt2 + STT/TTS Providers & Email Send | 42 | 0 | 42 | 0 | 0 | complete |
| `B77` | E7 Agent DAG Orchestration & Wide Research Map-Reduce | 16 | 0 | 16 | 0 | 0 | complete |
| `B78` | E7 Agent Quality Self-Check, Citation/Fact Guard & Thai-EN Check | 14 | 0 | 14 | 0 | 0 | complete |
| `B79` | E7 Agent Safety Moderation, PolicyEngine, PII Guard & Egress Audit | 9 | 0 | 9 | 0 | 0 | complete |
| `B80` | E7 Learning Loop (Feedback/A-B/Regression) & Long-Horizon Wake/Sleep | 20 | 0 | 20 | 0 | 0 | complete |
| `B81` | E7 12 Builtin Task Templates, Modes Ext, Prompts & Pack Flows | 29 | 0 | 29 | 0 | 0 | complete |
| `B82` | E5 8 Browser Extension Tools (Tabs/Upload/Download/RequestTakeover) | 31 | 0 | 31 | 0 | 0 | complete |
| `B83` | E5 Toolserver Live Display, X11VNC/noVNC, Input Injector & CAPTCHA | 18 | 0 | 18 | 0 | 0 | complete |
| `B84` | E5 Toolserver Recordings, Profile Vault, Takeover Gateway & Sync Worker | 16 | 0 | 16 | 0 | 0 | complete |
| `B85` | API & Worker E1/E2/E3 (Connectors/MCP/Skills/Memory/Knowledge) | 14 | 0 | 14 | 0 | 0 | complete |
| `B86` | API & Worker E5/E6/E7 (Schedules/Triggers/Templates/Feedback/Takeover) | 16 | 0 | 16 | 0 | 0 | complete |
| `B87` | API Middleware & Auth Ext (PlanLimits/Idempotency/Maintenance/CSRF/Device) | 8 | 0 | 8 | 0 | 0 | complete |
| `B88` | API Public Replay Share Service | 2 | 0 | 2 | 0 | 0 | complete |
| `B89` | E10 Notifications Engine, 6 Channels, th/en Templates & Worker | 35 | 0 | 35 | 0 | 0 | complete |
| `B90` | E10 Platform Flags, Outbound Webhooks, Kill Switch, Status & Workers | 40 | 0 | 40 | 0 | 0 | complete |
| `B91` | E10 Retention/PDPA Hard-Delete, Export Builder, Privacy Router & Worker | 17 | 0 | 17 | 0 | 0 | complete |
| `B92` | E8-basic Orgs, RBAC Matrix, PolicyEvaluator, Workspaces & BYOK | 23 | 0 | 23 | 0 | 0 | complete |
| `B93` | E8-basic Org Context Middleware & Org/Member/Invite/Policy/Workspace API | 12 | 0 | 12 | 0 | 0 | complete |
| `B98` | E12-web-ui @agent/ui Core/Tokens/Storybook & Components Batch 1 | 49 | 0 | 49 | 0 | 0 | complete |
| `B99` | E12-web-ui @agent/ui Components Batch 2 (Accordion..Chip) | 36 | 0 | 36 | 0 | 0 | complete |
| `B100` | E12-web-ui @agent/ui Components Batch 3 (Combobox..Kbd) | 34 | 0 | 34 | 0 | 0 | complete |
| `B101` | E12-web-ui @agent/ui Components Batch 4 (Menu..Slider) | 31 | 0 | 31 | 0 | 0 | complete |
| `B102` | E12-web-ui @agent/ui Components Batch 5 (Spinner..VirtualList) | 32 | 0 | 32 | 0 | 0 | complete |
| `B104` | E12-web-ui Web Stores, 7-Locale i18n, Libs & 13 Custom Hooks | 46 | 0 | 46 | 0 | 0 | complete |
| `B105` | E12-web-ui Web Connectors/MCP & Skills Pages + Components | 26 | 0 | 26 | 0 | 0 | complete |
| `B106` | E12-web-ui Web Memory/Knowledge, Schedules & Templates Pages + Components | 33 | 0 | 33 | 0 | 0 | complete |
| `B107` | E12-web-ui Web Onboarding, Org, Notifications, Privacy & Status Pages | 31 | 0 | 31 | 0 | 0 | complete |
| `B108` | E12-web-ui Web Takeover Page + Chat & Computer Extensions | 26 | 0 | 26 | 0 | 0 | complete |
| `B126` | E16 Eval Graders (10), Suites (8), Rubrics (7), Datasets & 9 Fake Servers | 61 | 0 | 61 | 0 | 0 | complete |
| `B127` | E16 Eval YAML Tasks Pt1 (E001-E050) | 50 | 0 | 50 | 0 | 0 | complete |
| `B128` | E16 Eval YAML Tasks Pt2 (E051-E088, E091-E100) | 48 | 0 | 48 | 0 | 0 | complete |
| `B129` | E16 Integration (15), Security (9), Chaos (2), Load (1) & Playwright E2E (8) | 35 | 0 | 35 | 0 | 0 | complete |
| `B130` | E16 Extension Developer Guides, Ops Runbooks & Security Docs (14 files) | 14 | 0 | 14 | 0 | 0 | complete |

## Deferred / Skipped Batch Slots (`25` Slots)

| Slot Range | Deferred Pack / Scope | Reason |
|---|---|---|
| `B56`–`B57`, `B60` | `E1-unselected` (9 additional connectors) | Out of confirmed 7-connector scope |
| `B94` | `E8-enterprise` (SSO OIDC/SAML, SCIM, audit export, data residency) | Deferred (keeping `E8-basic` RBAC/Policy) |
| `B95`–`B97` | `E9` (Billing, Credits, Stripe, `0014_billing.py`, `E089`–`E090`) | Billing deferred (`0014` slot reserved) |
| `B103`, `B109`–`B111` | `E12-admin` (`apps/admin/*`, `admin_*` routers) | Admin portal deferred |
| `B112`–`B118` | `E11` (K8s sandbox/Firecracker/egress proxy) & `E15` (Terraform/Helm/ArgoCD) | Retain Phase 1 Docker/E2B/Fly/Render stack |
| `B119`–`B121` | `E14` (Python/TS SDK, CLI ext, examples, docs-site) | Deferred until `/v1` API stabilization |
| `B122`–`B125` | `E13` (Expo mobile app & Maestro E2E) | Use responsive web / PWA first |

## รายการไฟล์ที่เขียนแล้วใน Stage 1 (Base 12 + Extension 7)

### Phase 1 Stage 1 Files (`B01`, `12` files)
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

### Phase 2 Extension Stage 1 Files (`B51`, `7` files)
- [x] `docs/plan/manifest-ext.json` (`B51`) — `written` (Stage 1 Ext Plan, `1,449` files)
- [x] `docs/plan/ext/00-ext-vision.md` (`B51`) — `written` (Stage 1 Ext Plan)
- [x] `docs/plan/ext/01-ext-architecture.md` (`B51`) — `written` (Stage 1 Ext Plan)
- [x] `docs/plan/ext/02-ext-contracts.md` (`B51`) — `written` (Stage 1 Ext Plan)
- [x] `docs/plan/ext/03-ext-risks.md` (`B51`) — `written` (Stage 1 Ext Plan)
- [x] `docs/plan/ext/04-ext-acceptance.md` (`B51`) — `written` (Stage 1 Ext Plan)
- [x] `docs/plan/ext/05-migration-plan.md` (`B51`) — `written` (Stage 1 Ext Plan)

## ความคืบหน้าตาม Batch (Phase 3 Ext2 · `44` Active Batches เรียงตาม Layer A → B → C)

| Batch | Scope | Total | Planned | Written | Tested | Reviewed | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `B466` | Ext2 Stage 1 Plan (`docs/plan/ext2/00..11`) & `manifest-ext2.json` | 13 | 0 | 13 | 0 | 0 | complete |
| `B467` | E30 `contracts/verify.py`, Blind Verifier Core & `checkers/__init__.py` | 45 | 0 | 45 | 0 | 0 | complete |
| `B479` | E30 Builtin Checkers Group 1 (`10` × 3 files) | 30 | 0 | 30 | 0 | 0 | complete |
| `B482` | E30 Builtin Checkers Group 2 (`10` × 3 files) | 30 | 0 | 30 | 0 | 0 | complete |
| `B485` | E30 Verify DB `0028`, Model, Repo, API & Web UI (excl. admin) | 12 | 0 | 12 | 0 | 0 | complete |
| `B489` | E30 Verify Eval Tasks (`V01`–`V10`) | 10 | 0 | 10 | 0 | 0 | complete |
| `B611` | E37 `contracts/security_ext2.py`, Taint Core & Policy Lang Engine | 35 | 0 | 35 | 0 | 0 | complete |
| `B618` | E37 Redteam Core, 10 Detectors, Canary & Supply Chain | 49 | 0 | 49 | 0 | 0 | complete |
| `B624` | E37 Normalized DB `0032`, Model, Repo, API & Web UI (excl. admin) | 11 | 0 | 11 | 0 | 0 | complete |
| `B629` | E37 Attack Corpus Pt1 (`60` synthetic YAMLs) | 60 | 0 | 60 | 0 | 0 | complete |
| `B632` | E37 Attack Corpus Pt2 (`60` synthetic YAMLs) | 60 | 0 | 60 | 0 | 0 | complete |
| `B490` | E31 Eval Lab (`record_replay`, `bisect`, `flaky`) & Fakesites Framework | 38 | 0 | 38 | 0 | 0 | complete |
| `B492` | E31 Fakesites Group 1 (`10` sites × 5 files) | 50 | 0 | 50 | 0 | 0 | complete |
| `B495` | E31 Fakesites Group 2 (`10` sites × 5 files) | 50 | 0 | 50 | 0 | 0 | complete |
| `B498` | E31 Fakesites Group 3 (`10` sites × 5 files) | 50 | 0 | 50 | 0 | 0 | complete |
| `B501` | E31 Fakesites Group 4 (`10` sites × 5 files) | 50 | 0 | 50 | 0 | 0 | complete |
| `B673` | E39 `contracts/costplan.py` & Costplan Core (Decoupled from `E9`) | 29 | 0 | 29 | 0 | 0 | complete |
| `B679` | E39 Normalized DB `0033`, Model, Repo, API & Web Cost UI | 15 | 0 | 15 | 0 | 0 | complete |
| `B683` | E39 Cost Eval Tasks (`K01`–`K10`) | 10 | 0 | 10 | 0 | 0 | complete |
| `B503` | E32 Context Ext2 Core (`strategies`, `tiers`, `fact_pinning`, `world_diff`) | 54 | 0 | 54 | 0 | 0 | complete |
| `B517` | E32 Long-Context Scenarios (`LC01`–`LC25` × 3 files) | 75 | 0 | 75 | 0 | 0 | complete |
| `B539` | E34 Browser Ext2 Core (`fusion`, `handoff_triggers`, `input_thai`) | 37 | 0 | 37 | 0 | 0 | complete |
| `B551` | E34 Browser Patterns Group 1 (`20` patterns × 4 files) | 80 | 0 | 80 | 0 | 0 | complete |
| `B557` | E34 Browser Patterns Group 2 (`20` patterns × 4 files) | 80 | 0 | 80 | 0 | 0 | complete |
| `B131` | E17 Connectors `spec_engine`, `sql_guard`, `spec_lint` & Scripts | 42 | 0 | 42 | 0 | 0 | complete |
| `B133` | E17 Connectors Group 1 — Thai Commerce/Pay/Gov (`10` × 4 files) | 40 | 0 | 40 | 0 | 0 | complete |
| `B138` | E17 Connectors Group 2 — Productivity/Design (`10` × 4 files) | 40 | 0 | 40 | 0 | 0 | complete |
| `B143` | E17 Connectors Group 3 — Commerce/CRM/DB/Dev (`10` × 4 files) | 40 | 0 | 40 | 0 | 0 | complete |
| `B259` | E28 LLM Router Ext (`cascade`, `cache`, `key_pool`, `price_book`) | 52 | 0 | 52 | 0 | 0 | complete |
| `B263` | E28 Selected Providers (`groq`, `fireworks`, `freemodel_gateway`, `openrouter`) | 17 | 0 | 17 | 0 | 0 | complete |
| `B239` | E25 `contracts/channels.py` & Gateway Core (`gateway`, `dedupe`, `approval_ui`, `privacy`) | 40 | 0 | 40 | 0 | 0 | complete |
| `B244` | E25 Channels DB `0023`, Models, Repo, API, Worker & Web UI (excl. admin) | 20 | 0 | 20 | 0 | 0 | complete |
| `B248` | E25 Selected Adapters (`web_widget`, `line_oa`, `telegram`, `discord`) | 29 | 0 | 29 | 0 | 0 | complete |
| `B635` | E38 `packages/thai` Deep Core, PromptPay QR & 6 Normalized Thai Tools | 81 | 0 | 81 | 0 | 0 | complete |
| `B649` | E38 `packages/channels/line_ext` (Flex, Quick Reply, Rich Menu, LIFF) | 21 | 0 | 21 | 0 | 0 | complete |
| `B655` | E38 Thai Form Templates Pt1 (`15` templates × 4 files) | 60 | 0 | 60 | 0 | 0 | complete |
| `B660` | E38 Thai Form Templates Pt2 (`15` templates × 4 files) | 60 | 0 | 60 | 0 | 0 | complete |
| `B665` | E38 Thai Eval Bank Pt1 (`60` tasks) | 60 | 0 | 60 | 0 | 0 | complete |
| `B669` | E38 Thai Eval Bank Pt2 (`60` tasks) | 60 | 0 | 60 | 0 | 0 | complete |
| `B433` | E27 Scoped `th`/`en` Formatters, Plural, Coverage & Translation Workflow | 13 | 0 | 13 | 0 | 0 | complete |
| `B441` | E27 Scoped Docs (`36` pages) & Task Templates (`40` YAMLs) | 76 | 0 | 76 | 0 | 0 | complete |
| `B447` | E27 Scoped Runnable Examples (`12` examples × 2 files) | 24 | 0 | 24 | 0 | 0 | complete |
| `B459` | E29 Scoped Graders, Suites, `38` Eval YAMLs, License & LOC Scripts | 49 | 0 | 49 | 0 | 0 | complete |
| `B463` | E29 Scoped Integration, Security, Chaos, Load, E2E & 4 CI Workflows | 19 | 0 | 19 | 0 | 0 | complete |

### Phase 3 Ext2 Stage 1 Files (`B466`, `13` files)
- [x] `docs/plan/manifest-ext2.json` (`B466`) — `written` (Stage 1 Ext2 Plan, `1,816` new files)
- [x] `docs/plan/ext2/00-vision-scope.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/01-pack-dependencies.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/02-decisions-needed.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/03-risks.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/04-cost-and-effort.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/05-migration-plan.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/06-licensing-and-terms.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/07-privacy-by-design.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/08-support-and-operations.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/09-launch-checklist.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/10-pack-selection-guide.md` (`B466`) — `written` (Stage 1 Ext2 Plan)
- [x] `docs/plan/ext2/11-glossary.md` (`B466`) — `written` (Stage 1 Ext2 Plan)

## Session Handoff Notes
- ห้ามเขียนโค้ดส่วนขยายชุดที่ 2 (`packages/*`, `apps/*`, `evals/*`, `tests/*` นอก Stage 1) จนกว่าผู้ใช้จะยืนยัน 30 connectors + 4 channels + จบ Stage 1
- เมื่อเริ่ม `B467` (`E30`): เพิ่ม contract ใหม่ลง `.importlinter` พร้อมสร้างแพ็กเกจนั้น (ADR-017) และคง feature flags ทุกตัวเป็น `False` จนกว่า Base/Ext1 Live Gates + `docs/plan/ext2/09-launch-checklist.md` จะผ่านครบ
