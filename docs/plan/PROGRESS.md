# PROGRESS — สถานะความคืบหน้าราย Batch และรายไฟล์

> **เอกสารแผน Stage 1 (`PROGRESS.md`)** · อัปเดตอัตโนมัติใน Stage 2+ ด้วย `scripts/check_manifest.py`

## สถานะปัจจุบัน (Current Pointer)
- **Current Stage**: Phase 1 (`B01`–`B50`, `961` ไฟล์, `94e4bc4`), Phase 2 Ext1 (`B51`–`B130`, `1,449` ไฟล์, `74a0251`) และ **Phase 3 Ext2 Stage 1 (`B466`, `13` ไฟล์, `6a0c5df`)** เสร็จสมบูรณ์ — ยืนยันขอบเขตทั้งหมดแล้ว ยืนยันขยายแผนครบทุก pack (`E0`–`E16` + `E17`–`E39` รวม `9,393` ไฟล์) — ลำดับ `A (เสร็จแล้ว) → B → C → Ext1 → D → E`
- **Next Batch**: `B467` (`E30` Blind Verifier Core & `contracts/verify.py`, `45` files) — กำลังเขียนโค้ด
- **Total Tracked Files**: 9393 (`written`: 9187, `planned`: 206, `tested`: 0, `reviewed`: 0)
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
| `B91` | E10 Retention/PDPA Hard-Delete, Export Builder, Privacy Router & Worker | 40 | 0 | 40 | 0 | 0 | complete |
| `B92` | E8-basic Orgs, RBAC Matrix, PolicyEvaluator, Workspaces & BYOK | 23 | 0 | 23 | 0 | 0 | complete |
| `B93` | E8-basic Org Context Middleware & Org/Member/Invite/Policy/Workspace API | 12 | 0 | 12 | 0 | 0 | complete |
| `B98` | E12-web-ui @agent/ui Core/Tokens/Storybook & Components Batch 1 | 49 | 0 | 49 | 0 | 0 | complete |
| `B99` | E12-web-ui @agent/ui Components Batch 2 (Accordion..Chip) | 36 | 0 | 36 | 0 | 0 | complete |
| `B100` | E12-web-ui @agent/ui Components Batch 3 (Combobox..Kbd) | 34 | 0 | 34 | 0 | 0 | complete |
| `B101` | E12-web-ui @agent/ui Components Batch 4 (Menu..Slider) | 31 | 0 | 31 | 0 | 0 | complete |
| `B102` | E12-web-ui @agent/ui Components Batch 5 (Spinner..VirtualList) | 32 | 0 | 32 | 0 | 0 | complete |
| `B104` | E12-web-ui Web Stores, 7-Locale i18n, Libs & 13 Custom Hooks | 46 | 0 | 46 | 0 | 0 | complete |
| `B105` | E12-web-ui Web Connectors/MCP & Skills Pages + Components | 32 | 0 | 32 | 0 | 0 | complete |
| `B106` | E12-web-ui Web Memory/Knowledge, Schedules & Templates Pages + Components | 33 | 0 | 33 | 0 | 0 | complete |
| `B107` | E12-web-ui Web Onboarding, Org, Notifications, Privacy & Status Pages | 31 | 0 | 31 | 0 | 0 | complete |
| `B108` | E12-web-ui Web Takeover Page + Chat & Computer Extensions | 26 | 0 | 26 | 0 | 0 | complete |
| `B126` | E16 Eval Graders (10), Suites (8), Rubrics (7), Datasets & 9 Fake Servers | 61 | 0 | 61 | 0 | 0 | complete |
| `B127` | E16 Eval YAML Tasks Pt1 (E001-E050) | 50 | 0 | 50 | 0 | 0 | complete |
| `B128` | E16 Eval YAML Tasks Pt2 (E051-E088, E091-E100) | 48 | 0 | 48 | 0 | 0 | complete |
| `B129` | E16 Integration (15), Security (9), Chaos (2), Load (1) & Playwright E2E (8) | 35 | 0 | 35 | 0 | 0 | complete |
| `B130` | E16 Extension Developer Guides, Ops Runbooks & Security Docs (14 files) | 97 | 0 | 97 | 0 | 0 | complete |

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
| `B466` | Ext2 Stage 1 Plan (`docs/plan/ext2/00..11`) & `manifest-ext2.json` | 22 | 9 | 13 | 0 | 0 | in_progress |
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
| `B131` | E17 Connectors `spec_engine`, `sql_guard`, `spec_lint` & Scripts | 46 | 4 | 42 | 0 | 0 | in_progress |
| `B133` | E17 Connectors Group 1 — Thai Commerce/Pay/Gov (`10` × 4 files) | 76 | 0 | 76 | 0 | 0 | complete |
| `B138` | E17 Connectors Group 2 — Productivity/Design (`10` × 4 files) | 72 | 0 | 72 | 0 | 0 | complete |
| `B143` | E17 Connectors Group 3 — Commerce/CRM/DB/Dev (`10` × 4 files) | 81 | 1 | 80 | 0 | 0 | in_progress |
| `B259` | E28 LLM Router Ext (`cascade`, `cache`, `key_pool`, `price_book`) | 64 | 0 | 64 | 0 | 0 | complete |
| `B263` | E28 Selected Providers (`groq`, `fireworks`, `freemodel_gateway`, `openrouter`) | 21 | 0 | 21 | 0 | 0 | complete |
| `B239` | E25 `contracts/channels.py` & Gateway Core (`gateway`, `dedupe`, `approval_ui`, `privacy`) | 40 | 0 | 40 | 0 | 0 | complete |
| `B244` | E25 Channels DB `0023`, Models, Repo, API, Worker & Web UI (excl. admin) | 27 | 0 | 27 | 0 | 0 | complete |
| `B248` | E25 Selected Adapters (`web_widget`, `line_oa`, `telegram`, `discord`) | 36 | 0 | 36 | 0 | 0 | complete |
| `B635` | E38 `packages/thai` Deep Core, PromptPay QR & 6 Normalized Thai Tools | 81 | 0 | 81 | 0 | 0 | complete |
| `B649` | E38 `packages/channels/line_ext` (Flex, Quick Reply, Rich Menu, LIFF) | 21 | 0 | 21 | 0 | 0 | complete |
| `B655` | E38 Thai Form Templates Pt1 (`15` templates × 4 files) | 60 | 0 | 60 | 0 | 0 | complete |
| `B660` | E38 Thai Form Templates Pt2 (`15` templates × 4 files) | 60 | 0 | 60 | 0 | 0 | complete |
| `B665` | E38 Thai Eval Bank Pt1 (`60` tasks) | 60 | 0 | 60 | 0 | 0 | complete |
| `B669` | E38 Thai Eval Bank Pt2 (`60` tasks) | 60 | 0 | 60 | 0 | 0 | complete |
| `B433` | E27 Scoped `th`/`en` Formatters, Plural, Coverage & Translation Workflow | 31 | 0 | 31 | 0 | 0 | complete |
| `B441` | E27 Scoped Docs (`36` pages) & Task Templates (`40` YAMLs) | 94 | 1 | 93 | 0 | 0 | in_progress |
| `B447` | E27 Scoped Runnable Examples (`12` examples × 2 files) | 38 | 0 | 38 | 0 | 0 | complete |
| `B459` | E29 Scoped Graders, Suites, `38` Eval YAMLs, License & LOC Scripts | 57 | 8 | 49 | 0 | 0 | in_progress |
| `B463` | E29 Scoped Integration, Security, Chaos, Load, E2E & 4 CI Workflows | 34 | 15 | 19 | 0 | 0 | in_progress |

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


## ความคืบหน้าตาม Batch (Full Expansion · Skipped Ext1 + Remaining Ext2 E17–E39)

| Batch | Scope | Total | Planned | Written | Tested | Reviewed | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `B57` | E1 Full-Scope Batch `B57` | 10 | 0 | 10 | 0 | 0 | complete |
| `B60` | E1 Full-Scope Batch `B60` | 15 | 0 | 15 | 0 | 0 | complete |
| `B96` | E9 Full-Scope Batch `B96` | 45 | 0 | 45 | 0 | 0 | complete |
| `B97` | E9 Full-Scope Batch `B97` | 18 | 0 | 18 | 0 | 0 | complete |
| `B109` | E12-admin Full-Scope Batch `B109` | 13 | 0 | 13 | 0 | 0 | complete |
| `B110` | E12-admin Full-Scope Batch `B110` | 22 | 0 | 22 | 0 | 0 | complete |
| `B111` | E12-admin Full-Scope Batch `B111` | 13 | 0 | 13 | 0 | 0 | complete |
| `B113` | E11, E15 Full-Scope Batch `B113` | 16 | 0 | 16 | 0 | 0 | complete |
| `B114` | E11, E15 Full-Scope Batch `B114` | 62 | 0 | 62 | 0 | 0 | complete |
| `B115` | E11 Full-Scope Batch `B115` | 22 | 0 | 22 | 0 | 0 | complete |
| `B116` | E15 Full-Scope Batch `B116` | 31 | 0 | 31 | 0 | 0 | complete |
| `B120` | E14 Full-Scope Batch `B120` | 31 | 0 | 31 | 0 | 0 | complete |
| `B121` | E14 Full-Scope Batch `B121` | 35 | 0 | 35 | 0 | 0 | complete |
| `B123` | E13 Full-Scope Batch `B123` | 20 | 0 | 20 | 0 | 0 | complete |
| `B124` | E13 Full-Scope Batch `B124` | 9 | 0 | 9 | 0 | 0 | complete |
| `B125` | E13 Full-Scope Batch `B125` | 26 | 0 | 26 | 0 | 0 | complete |
| `B134` | E17 Full-Scope Batch `B134` | 40 | 0 | 40 | 0 | 0 | complete |
| `B135` | E17 Full-Scope Batch `B135` | 44 | 0 | 44 | 0 | 0 | complete |
| `B136` | E17 Full-Scope Batch `B136` | 28 | 0 | 28 | 0 | 0 | complete |
| `B137` | E17 Full-Scope Batch `B137` | 40 | 0 | 40 | 0 | 0 | complete |
| `B139` | E17 Full-Scope Batch `B139` | 40 | 0 | 40 | 0 | 0 | complete |
| `B140` | E17 Full-Scope Batch `B140` | 40 | 0 | 40 | 0 | 0 | complete |
| `B141` | E17 Full-Scope Batch `B141` | 40 | 0 | 40 | 0 | 0 | complete |
| `B142` | E17 Full-Scope Batch `B142` | 32 | 0 | 32 | 0 | 0 | complete |
| `B144` | E17 Full-Scope Batch `B144` | 44 | 0 | 44 | 0 | 0 | complete |
| `B145` | E17 Full-Scope Batch `B145` | 40 | 0 | 40 | 0 | 0 | complete |
| `B146` | E17 Full-Scope Batch `B146` | 28 | 0 | 28 | 0 | 0 | complete |
| `B147` | E17 Full-Scope Batch `B147` | 36 | 0 | 36 | 0 | 0 | complete |
| `B148` | E17 Full-Scope Batch `B148` | 24 | 0 | 24 | 0 | 0 | complete |
| `B149` | E17 Full-Scope Batch `B149` | 32 | 0 | 32 | 0 | 0 | complete |
| `B150` | E17, E29 Full-Scope Batch `B150` | 45 | 1 | 44 | 0 | 0 | in_progress |
| `B151` | E17 Full-Scope Batch `B151` | 36 | 0 | 36 | 0 | 0 | complete |
| `B152` | E17 Full-Scope Batch `B152` | 36 | 0 | 36 | 0 | 0 | complete |
| `B153` | E17 Full-Scope Batch `B153` | 40 | 0 | 40 | 0 | 0 | complete |
| `B154` | E17 Full-Scope Batch `B154` | 36 | 0 | 36 | 0 | 0 | complete |
| `B155` | E17 Full-Scope Batch `B155` | 40 | 0 | 40 | 0 | 0 | complete |
| `B156` | E17 Full-Scope Batch `B156` | 36 | 0 | 36 | 0 | 0 | complete |
| `B157` | E17 Full-Scope Batch `B157` | 36 | 0 | 36 | 0 | 0 | complete |
| `B158` | E17 Full-Scope Batch `B158` | 36 | 0 | 36 | 0 | 0 | complete |
| `B160` | E18 Full-Scope Batch `B160` | 12 | 0 | 12 | 0 | 0 | complete |
| `B161` | E18 Full-Scope Batch `B161` | 12 | 0 | 12 | 0 | 0 | complete |
| `B162` | E18 Full-Scope Batch `B162` | 36 | 0 | 36 | 0 | 0 | complete |
| `B163` | E18 Full-Scope Batch `B163` | 33 | 0 | 33 | 0 | 0 | complete |
| `B164` | E18 Full-Scope Batch `B164` | 33 | 0 | 33 | 0 | 0 | complete |
| `B165` | E18 Full-Scope Batch `B165` | 33 | 0 | 33 | 0 | 0 | complete |
| `B166` | E18 Full-Scope Batch `B166` | 33 | 0 | 33 | 0 | 0 | complete |
| `B167` | E18 Full-Scope Batch `B167` | 33 | 0 | 33 | 0 | 0 | complete |
| `B168` | E18 Full-Scope Batch `B168` | 33 | 0 | 33 | 0 | 0 | complete |
| `B169` | E18, E29 Full-Scope Batch `B169` | 34 | 1 | 33 | 0 | 0 | in_progress |
| `B170` | E18 Full-Scope Batch `B170` | 33 | 0 | 33 | 0 | 0 | complete |
| `B171` | E18 Full-Scope Batch `B171` | 33 | 0 | 33 | 0 | 0 | complete |
| `B172` | E18 Full-Scope Batch `B172` | 33 | 0 | 33 | 0 | 0 | complete |
| `B173` | E18 Full-Scope Batch `B173` | 33 | 0 | 33 | 0 | 0 | complete |
| `B174` | E18 Full-Scope Batch `B174` | 33 | 0 | 33 | 0 | 0 | complete |
| `B175` | E18 Full-Scope Batch `B175` | 33 | 0 | 33 | 0 | 0 | complete |
| `B176` | E18, E29 Full-Scope Batch `B176` | 34 | 1 | 33 | 0 | 0 | in_progress |
| `B177` | E18 Full-Scope Batch `B177` | 33 | 0 | 33 | 0 | 0 | complete |
| `B178` | E18 Full-Scope Batch `B178` | 33 | 0 | 33 | 0 | 0 | complete |
| `B179` | E18 Full-Scope Batch `B179` | 33 | 0 | 33 | 0 | 0 | complete |
| `B180` | E18 Full-Scope Batch `B180` | 33 | 0 | 33 | 0 | 0 | complete |
| `B181` | E19 Full-Scope Batch `B181` | 10 | 0 | 10 | 0 | 0 | complete |
| `B182` | E19, E29 Full-Scope Batch `B182` | 11 | 1 | 10 | 0 | 0 | in_progress |
| `B183` | E19 Full-Scope Batch `B183` | 20 | 0 | 20 | 0 | 0 | complete |
| `B184` | E19 Full-Scope Batch `B184` | 18 | 0 | 18 | 0 | 0 | complete |
| `B185` | E19 Full-Scope Batch `B185` | 20 | 0 | 20 | 0 | 0 | complete |
| `B186` | E19 Full-Scope Batch `B186` | 18 | 0 | 18 | 0 | 0 | complete |
| `B187` | E19 Full-Scope Batch `B187` | 20 | 0 | 20 | 0 | 0 | complete |
| `B188` | E19 Full-Scope Batch `B188` | 18 | 0 | 18 | 0 | 0 | complete |
| `B189` | E19, E29 Full-Scope Batch `B189` | 21 | 1 | 20 | 0 | 0 | in_progress |
| `B190` | E19 Full-Scope Batch `B190` | 18 | 0 | 18 | 0 | 0 | complete |
| `B191` | E19 Full-Scope Batch `B191` | 18 | 0 | 18 | 0 | 0 | complete |
| `B192` | E19 Full-Scope Batch `B192` | 20 | 0 | 20 | 0 | 0 | complete |
| `B193` | E19 Full-Scope Batch `B193` | 18 | 0 | 18 | 0 | 0 | complete |
| `B194` | E19 Full-Scope Batch `B194` | 20 | 0 | 20 | 0 | 0 | complete |
| `B195` | E19, E29 Full-Scope Batch `B195` | 19 | 1 | 18 | 0 | 0 | in_progress |
| `B196` | E19 Full-Scope Batch `B196` | 20 | 0 | 20 | 0 | 0 | complete |
| `B197` | E19 Full-Scope Batch `B197` | 18 | 0 | 18 | 0 | 0 | complete |
| `B198` | E19 Full-Scope Batch `B198` | 18 | 0 | 18 | 0 | 0 | complete |
| `B199` | E20 Full-Scope Batch `B199` | 14 | 0 | 14 | 0 | 0 | complete |
| `B200` | E20 Full-Scope Batch `B200` | 13 | 0 | 13 | 0 | 0 | complete |
| `B201` | E20 Full-Scope Batch `B201` | 14 | 0 | 14 | 0 | 0 | complete |
| `B202` | E20, E29 Full-Scope Batch `B202` | 14 | 1 | 13 | 0 | 0 | in_progress |
| `B203` | E20 Full-Scope Batch `B203` | 13 | 0 | 13 | 0 | 0 | complete |
| `B204` | E20 Full-Scope Batch `B204` | 14 | 0 | 14 | 0 | 0 | complete |
| `B205` | E20 Full-Scope Batch `B205` | 13 | 0 | 13 | 0 | 0 | complete |
| `B206` | E20 Full-Scope Batch `B206` | 13 | 0 | 13 | 0 | 0 | complete |
| `B207` | E20 Full-Scope Batch `B207` | 30 | 0 | 30 | 0 | 0 | complete |
| `B208` | E20, E29 Full-Scope Batch `B208` | 21 | 1 | 20 | 0 | 0 | in_progress |
| `B209` | E20 Full-Scope Batch `B209` | 16 | 0 | 16 | 0 | 0 | complete |
| `B210` | E20 Full-Scope Batch `B210` | 16 | 0 | 16 | 0 | 0 | complete |
| `B211` | E20 Full-Scope Batch `B211` | 20 | 0 | 20 | 0 | 0 | complete |
| `B212` | E20 Full-Scope Batch `B212` | 16 | 0 | 16 | 0 | 0 | complete |
| `B213` | E20 Full-Scope Batch `B213` | 16 | 0 | 16 | 0 | 0 | complete |
| `B214` | E20 Full-Scope Batch `B214` | 16 | 0 | 16 | 0 | 0 | complete |
| `B215` | E20, E29 Full-Scope Batch `B215` | 8 | 1 | 7 | 0 | 0 | in_progress |
| `B216` | E20 Full-Scope Batch `B216` | 6 | 0 | 6 | 0 | 0 | complete |
| `B217` | E20 Full-Scope Batch `B217` | 6 | 0 | 6 | 0 | 0 | complete |
| `B218` | E20 Full-Scope Batch `B218` | 6 | 0 | 6 | 0 | 0 | complete |
| `B219` | E20 Full-Scope Batch `B219` | 6 | 0 | 6 | 0 | 0 | complete |
| `B220` | E20 Full-Scope Batch `B220` | 6 | 0 | 6 | 0 | 0 | complete |
| `B221` | E20, E29 Full-Scope Batch `B221` | 26 | 1 | 25 | 0 | 0 | in_progress |
| `B222` | E26 Full-Scope Batch `B222` | 10 | 0 | 10 | 0 | 0 | complete |
| `B223` | E26 Full-Scope Batch `B223` | 10 | 0 | 10 | 0 | 0 | complete |
| `B224` | E26 Full-Scope Batch `B224` | 10 | 0 | 10 | 0 | 0 | complete |
| `B225` | E26 Full-Scope Batch `B225` | 10 | 0 | 10 | 0 | 0 | complete |
| `B226` | E26 Full-Scope Batch `B226` | 10 | 0 | 10 | 0 | 0 | complete |
| `B227` | E26, E29 Full-Scope Batch `B227` | 11 | 1 | 10 | 0 | 0 | in_progress |
| `B228` | E26 Full-Scope Batch `B228` | 10 | 0 | 10 | 0 | 0 | complete |
| `B229` | E26 Full-Scope Batch `B229` | 10 | 0 | 10 | 0 | 0 | complete |
| `B230` | E26 Full-Scope Batch `B230` | 10 | 0 | 10 | 0 | 0 | complete |
| `B231` | E26 Full-Scope Batch `B231` | 10 | 0 | 10 | 0 | 0 | complete |
| `B232` | E26 Full-Scope Batch `B232` | 10 | 0 | 10 | 0 | 0 | complete |
| `B233` | E26 Full-Scope Batch `B233` | 6 | 0 | 6 | 0 | 0 | complete |
| `B234` | E26, E29 Full-Scope Batch `B234` | 7 | 1 | 6 | 0 | 0 | in_progress |
| `B235` | E26 Full-Scope Batch `B235` | 6 | 0 | 6 | 0 | 0 | complete |
| `B236` | E26 Full-Scope Batch `B236` | 6 | 0 | 6 | 0 | 0 | complete |
| `B237` | E26 Full-Scope Batch `B237` | 6 | 0 | 6 | 0 | 0 | complete |
| `B238` | E26 Full-Scope Batch `B238` | 6 | 0 | 6 | 0 | 0 | complete |
| `B240` | E25, E29 Full-Scope Batch `B240` | 8 | 1 | 7 | 0 | 0 | in_progress |
| `B241` | E25 Full-Scope Batch `B241` | 7 | 0 | 7 | 0 | 0 | complete |
| `B242` | E25 Full-Scope Batch `B242` | 7 | 0 | 7 | 0 | 0 | complete |
| `B243` | E25 Full-Scope Batch `B243` | 7 | 0 | 7 | 0 | 0 | complete |
| `B245` | E25 Full-Scope Batch `B245` | 7 | 0 | 7 | 0 | 0 | complete |
| `B246` | E25 Full-Scope Batch `B246` | 7 | 0 | 7 | 0 | 0 | complete |
| `B247` | E25 Full-Scope Batch `B247` | 16 | 0 | 16 | 0 | 0 | complete |
| `B249` | E25 Full-Scope Batch `B249` | 7 | 0 | 7 | 0 | 0 | complete |
| `B250` | E25 Full-Scope Batch `B250` | 7 | 0 | 7 | 0 | 0 | complete |
| `B251` | E25 Full-Scope Batch `B251` | 14 | 0 | 14 | 0 | 0 | complete |
| `B252` | E25 Full-Scope Batch `B252` | 7 | 0 | 7 | 0 | 0 | complete |
| `B253` | E25, E29 Full-Scope Batch `B253` | 8 | 1 | 7 | 0 | 0 | in_progress |
| `B254` | E25 Full-Scope Batch `B254` | 7 | 0 | 7 | 0 | 0 | complete |
| `B255` | E25 Full-Scope Batch `B255` | 14 | 0 | 14 | 0 | 0 | complete |
| `B256` | E25 Full-Scope Batch `B256` | 7 | 0 | 7 | 0 | 0 | complete |
| `B258` | E25 Full-Scope Batch `B258` | 7 | 0 | 7 | 0 | 0 | complete |
| `B260` | E28, E29 Full-Scope Batch `B260` | 13 | 1 | 12 | 0 | 0 | in_progress |
| `B262` | E28 Full-Scope Batch `B262` | 12 | 0 | 12 | 0 | 0 | complete |
| `B264` | E28 Full-Scope Batch `B264` | 12 | 0 | 12 | 0 | 0 | complete |
| `B265` | E28 Full-Scope Batch `B265` | 12 | 0 | 12 | 0 | 0 | complete |
| `B266` | E28, E29 Full-Scope Batch `B266` | 9 | 1 | 8 | 0 | 0 | in_progress |
| `B267` | E28 Full-Scope Batch `B267` | 12 | 0 | 12 | 0 | 0 | complete |
| `B268` | E28 Full-Scope Batch `B268` | 4 | 0 | 4 | 0 | 0 | complete |
| `B269` | E21 Full-Scope Batch `B269` | 18 | 0 | 18 | 0 | 0 | complete |
| `B270` | E21 Full-Scope Batch `B270` | 17 | 0 | 17 | 0 | 0 | complete |
| `B271` | E21 Full-Scope Batch `B271` | 18 | 0 | 18 | 0 | 0 | complete |
| `B272` | E21 Full-Scope Batch `B272` | 17 | 0 | 17 | 0 | 0 | complete |
| `B273` | E21 Full-Scope Batch `B273` | 51 | 0 | 51 | 0 | 0 | complete |
| `B274` | E21 Full-Scope Batch `B274` | 12 | 0 | 12 | 0 | 0 | complete |
| `B275` | E21 Full-Scope Batch `B275` | 12 | 0 | 12 | 0 | 0 | complete |
| `B276` | E21 Full-Scope Batch `B276` | 12 | 0 | 12 | 0 | 0 | complete |
| `B277` | E21 Full-Scope Batch `B277` | 12 | 0 | 12 | 0 | 0 | complete |
| `B278` | E21 Full-Scope Batch `B278` | 11 | 0 | 11 | 0 | 0 | complete |
| `B279` | E21 Full-Scope Batch `B279` | 12 | 0 | 12 | 0 | 0 | complete |
| `B280` | E21 Full-Scope Batch `B280` | 12 | 0 | 12 | 0 | 0 | complete |
| `B281` | E21 Full-Scope Batch `B281` | 12 | 0 | 12 | 0 | 0 | complete |
| `B282` | E21 Full-Scope Batch `B282` | 12 | 0 | 12 | 0 | 0 | complete |
| `B283` | E21 Full-Scope Batch `B283` | 11 | 0 | 11 | 0 | 0 | complete |
| `B284` | E21 Full-Scope Batch `B284` | 12 | 0 | 12 | 0 | 0 | complete |
| `B285` | E21 Full-Scope Batch `B285` | 12 | 0 | 12 | 0 | 0 | complete |
| `B286` | E21, E29 Full-Scope Batch `B286` | 13 | 1 | 12 | 0 | 0 | in_progress |
| `B287` | E21 Full-Scope Batch `B287` | 12 | 0 | 12 | 0 | 0 | complete |
| `B288` | E21 Full-Scope Batch `B288` | 11 | 0 | 11 | 0 | 0 | complete |
| `B289` | E21 Full-Scope Batch `B289` | 12 | 0 | 12 | 0 | 0 | complete |
| `B290` | E21 Full-Scope Batch `B290` | 12 | 0 | 12 | 0 | 0 | complete |
| `B291` | E21 Full-Scope Batch `B291` | 12 | 0 | 12 | 0 | 0 | complete |
| `B292` | E21, E29 Full-Scope Batch `B292` | 12 | 1 | 11 | 0 | 0 | in_progress |
| `B293` | E22 Full-Scope Batch `B293` | 7 | 0 | 7 | 0 | 0 | complete |
| `B294` | E22 Full-Scope Batch `B294` | 7 | 0 | 7 | 0 | 0 | complete |
| `B295` | E22 Full-Scope Batch `B295` | 6 | 0 | 6 | 0 | 0 | complete |
| `B296` | E22 Full-Scope Batch `B296` | 7 | 0 | 7 | 0 | 0 | complete |
| `B297` | E22 Full-Scope Batch `B297` | 7 | 0 | 7 | 0 | 0 | complete |
| `B298` | E22 Full-Scope Batch `B298` | 6 | 0 | 6 | 0 | 0 | complete |
| `B299` | E22, E29 Full-Scope Batch `B299` | 8 | 1 | 7 | 0 | 0 | in_progress |
| `B300` | E22 Full-Scope Batch `B300` | 6 | 0 | 6 | 0 | 0 | complete |
| `B301` | E22 Full-Scope Batch `B301` | 7 | 0 | 7 | 0 | 0 | complete |
| `B302` | E22 Full-Scope Batch `B302` | 7 | 0 | 7 | 0 | 0 | complete |
| `B303` | E22 Full-Scope Batch `B303` | 6 | 0 | 6 | 0 | 0 | complete |
| `B304` | E22 Full-Scope Batch `B304` | 7 | 0 | 7 | 0 | 0 | complete |
| `B305` | E22, E29 Full-Scope Batch `B305` | 8 | 1 | 7 | 0 | 0 | in_progress |
| `B306` | E22 Full-Scope Batch `B306` | 6 | 0 | 6 | 0 | 0 | complete |
| `B307` | E22 Full-Scope Batch `B307` | 7 | 0 | 7 | 0 | 0 | complete |
| `B308` | E22 Full-Scope Batch `B308` | 6 | 0 | 6 | 0 | 0 | complete |
| `B309` | E22 Full-Scope Batch `B309` | 7 | 0 | 7 | 0 | 0 | complete |
| `B310` | E22 Full-Scope Batch `B310` | 7 | 0 | 7 | 0 | 0 | complete |
| `B311` | E22 Full-Scope Batch `B311` | 6 | 0 | 6 | 0 | 0 | complete |
| `B312` | E22 Full-Scope Batch `B312` | 7 | 0 | 7 | 0 | 0 | complete |
| `B313` | E22 Full-Scope Batch `B313` | 7 | 0 | 7 | 0 | 0 | complete |
| `B314` | E22 Full-Scope Batch `B314` | 6 | 0 | 6 | 0 | 0 | complete |
| `B315` | E22 Full-Scope Batch `B315` | 7 | 0 | 7 | 0 | 0 | complete |
| `B316` | E22 Full-Scope Batch `B316` | 6 | 0 | 6 | 0 | 0 | complete |
| `B317` | E22 Full-Scope Batch `B317` | 12 | 0 | 12 | 0 | 0 | complete |
| `B318` | E22 Full-Scope Batch `B318` | 8 | 0 | 8 | 0 | 0 | complete |
| `B319` | E22 Full-Scope Batch `B319` | 12 | 0 | 12 | 0 | 0 | complete |
| `B320` | E22 Full-Scope Batch `B320` | 8 | 0 | 8 | 0 | 0 | complete |
| `B321` | E22 Full-Scope Batch `B321` | 12 | 0 | 12 | 0 | 0 | complete |
| `B322` | E22 Full-Scope Batch `B322` | 8 | 0 | 8 | 0 | 0 | complete |
| `B323` | E22 Full-Scope Batch `B323` | 12 | 0 | 12 | 0 | 0 | complete |
| `B324` | E22, E29 Full-Scope Batch `B324` | 9 | 1 | 8 | 0 | 0 | in_progress |
| `B325` | E22 Full-Scope Batch `B325` | 4 | 0 | 4 | 0 | 0 | complete |
| `B326` | E22 Full-Scope Batch `B326` | 4 | 0 | 4 | 0 | 0 | complete |
| `B327` | E22 Full-Scope Batch `B327` | 3 | 0 | 3 | 0 | 0 | complete |
| `B328` | E22 Full-Scope Batch `B328` | 4 | 0 | 4 | 0 | 0 | complete |
| `B329` | E22 Full-Scope Batch `B329` | 4 | 0 | 4 | 0 | 0 | complete |
| `B330` | E22 Full-Scope Batch `B330` | 3 | 0 | 3 | 0 | 0 | complete |
| `B331` | E22, E29 Full-Scope Batch `B331` | 5 | 1 | 4 | 0 | 0 | in_progress |
| `B332` | E22 Full-Scope Batch `B332` | 3 | 0 | 3 | 0 | 0 | complete |
| `B333` | E23 Full-Scope Batch `B333` | 6 | 0 | 6 | 0 | 0 | complete |
| `B334` | E23 Full-Scope Batch `B334` | 5 | 0 | 5 | 0 | 0 | complete |
| `B335` | E23 Full-Scope Batch `B335` | 5 | 0 | 5 | 0 | 0 | complete |
| `B336` | E23 Full-Scope Batch `B336` | 5 | 0 | 5 | 0 | 0 | complete |
| `B337` | E23, E29 Full-Scope Batch `B337` | 6 | 1 | 5 | 0 | 0 | in_progress |
| `B338` | E23 Full-Scope Batch `B338` | 5 | 0 | 5 | 0 | 0 | complete |
| `B339` | E23 Full-Scope Batch `B339` | 5 | 0 | 5 | 0 | 0 | complete |
| `B340` | E23 Full-Scope Batch `B340` | 5 | 0 | 5 | 0 | 0 | complete |
| `B341` | E23 Full-Scope Batch `B341` | 5 | 0 | 5 | 0 | 0 | complete |
| `B342` | E23 Full-Scope Batch `B342` | 5 | 0 | 5 | 0 | 0 | complete |
| `B343` | E23 Full-Scope Batch `B343` | 5 | 0 | 5 | 0 | 0 | complete |
| `B344` | E23, E29 Full-Scope Batch `B344` | 6 | 1 | 5 | 0 | 0 | in_progress |
| `B345` | E23 Full-Scope Batch `B345` | 6 | 0 | 6 | 0 | 0 | complete |
| `B346` | E23 Full-Scope Batch `B346` | 5 | 0 | 5 | 0 | 0 | complete |
| `B347` | E23 Full-Scope Batch `B347` | 5 | 0 | 5 | 0 | 0 | complete |
| `B348` | E23 Full-Scope Batch `B348` | 5 | 0 | 5 | 0 | 0 | complete |
| `B349` | E23 Full-Scope Batch `B349` | 5 | 0 | 5 | 0 | 0 | complete |
| `B350` | E23, E29 Full-Scope Batch `B350` | 6 | 1 | 5 | 0 | 0 | in_progress |
| `B351` | E23 Full-Scope Batch `B351` | 5 | 0 | 5 | 0 | 0 | complete |
| `B352` | E23 Full-Scope Batch `B352` | 5 | 0 | 5 | 0 | 0 | complete |
| `B353` | E23 Full-Scope Batch `B353` | 5 | 0 | 5 | 0 | 0 | complete |
| `B354` | E23 Full-Scope Batch `B354` | 5 | 0 | 5 | 0 | 0 | complete |
| `B355` | E23 Full-Scope Batch `B355` | 5 | 0 | 5 | 0 | 0 | complete |
| `B356` | E23 Full-Scope Batch `B356` | 5 | 0 | 5 | 0 | 0 | complete |
| `B357` | E23 Full-Scope Batch `B357` | 12 | 0 | 12 | 0 | 0 | complete |
| `B358` | E23 Full-Scope Batch `B358` | 9 | 0 | 9 | 0 | 0 | complete |
| `B359` | E23 Full-Scope Batch `B359` | 9 | 0 | 9 | 0 | 0 | complete |
| `B360` | E23 Full-Scope Batch `B360` | 9 | 0 | 9 | 0 | 0 | complete |
| `B361` | E23 Full-Scope Batch `B361` | 9 | 0 | 9 | 0 | 0 | complete |
| `B362` | E23 Full-Scope Batch `B362` | 9 | 0 | 9 | 0 | 0 | complete |
| `B363` | E23, E29 Full-Scope Batch `B363` | 10 | 1 | 9 | 0 | 0 | in_progress |
| `B364` | E23 Full-Scope Batch `B364` | 9 | 0 | 9 | 0 | 0 | complete |
| `B365` | E23 Full-Scope Batch `B365` | 5 | 0 | 5 | 0 | 0 | complete |
| `B366` | E23 Full-Scope Batch `B366` | 4 | 0 | 4 | 0 | 0 | complete |
| `B367` | E23 Full-Scope Batch `B367` | 4 | 0 | 4 | 0 | 0 | complete |
| `B368` | E23 Full-Scope Batch `B368` | 4 | 0 | 4 | 0 | 0 | complete |
| `B369` | E23 Full-Scope Batch `B369` | 5 | 0 | 5 | 0 | 0 | complete |
| `B370` | E23, E29 Full-Scope Batch `B370` | 5 | 1 | 4 | 0 | 0 | in_progress |
| `B371` | E23 Full-Scope Batch `B371` | 4 | 0 | 4 | 0 | 0 | complete |
| `B372` | E23 Full-Scope Batch `B372` | 4 | 0 | 4 | 0 | 0 | complete |
| `B373` | E23 Full-Scope Batch `B373` | 5 | 0 | 5 | 0 | 0 | complete |
| `B374` | E23 Full-Scope Batch `B374` | 4 | 0 | 4 | 0 | 0 | complete |
| `B375` | E23 Full-Scope Batch `B375` | 4 | 0 | 4 | 0 | 0 | complete |
| `B376` | E23 Full-Scope Batch `B376` | 4 | 0 | 4 | 0 | 0 | complete |
| `B377` | E24 Full-Scope Batch `B377` | 3 | 0 | 3 | 0 | 0 | complete |
| `B378` | E24 Full-Scope Batch `B378` | 2 | 0 | 2 | 0 | 0 | complete |
| `B379` | E24 Full-Scope Batch `B379` | 3 | 0 | 3 | 0 | 0 | complete |
| `B380` | E24 Full-Scope Batch `B380` | 2 | 0 | 2 | 0 | 0 | complete |
| `B381` | E24 Full-Scope Batch `B381` | 2 | 0 | 2 | 0 | 0 | complete |
| `B382` | E24 Full-Scope Batch `B382` | 3 | 0 | 3 | 0 | 0 | complete |
| `B383` | E24, E29 Full-Scope Batch `B383` | 3 | 1 | 2 | 0 | 0 | in_progress |
| `B384` | E24 Full-Scope Batch `B384` | 2 | 0 | 2 | 0 | 0 | complete |
| `B385` | E24 Full-Scope Batch `B385` | 3 | 0 | 3 | 0 | 0 | complete |
| `B386` | E24 Full-Scope Batch `B386` | 2 | 0 | 2 | 0 | 0 | complete |
| `B387` | E24 Full-Scope Batch `B387` | 3 | 0 | 3 | 0 | 0 | complete |
| `B388` | E24 Full-Scope Batch `B388` | 2 | 0 | 2 | 0 | 0 | complete |
| `B389` | E24 Full-Scope Batch `B389` | 2 | 0 | 2 | 0 | 0 | complete |
| `B390` | E24 Full-Scope Batch `B390` | 3 | 0 | 3 | 0 | 0 | complete |
| `B391` | E24 Full-Scope Batch `B391` | 2 | 0 | 2 | 0 | 0 | complete |
| `B392` | E24 Full-Scope Batch `B392` | 2 | 0 | 2 | 0 | 0 | complete |
| `B393` | E24 Full-Scope Batch `B393` | 3 | 0 | 3 | 0 | 0 | complete |
| `B394` | E24 Full-Scope Batch `B394` | 2 | 0 | 2 | 0 | 0 | complete |
| `B395` | E24, E29 Full-Scope Batch `B395` | 3 | 1 | 2 | 0 | 0 | in_progress |
| `B396` | E24 Full-Scope Batch `B396` | 2 | 0 | 2 | 0 | 0 | complete |
| `B397` | E24 Full-Scope Batch `B397` | 3 | 0 | 3 | 0 | 0 | complete |
| `B398` | E24 Full-Scope Batch `B398` | 2 | 0 | 2 | 0 | 0 | complete |
| `B399` | E24 Full-Scope Batch `B399` | 2 | 0 | 2 | 0 | 0 | complete |
| `B400` | E24 Full-Scope Batch `B400` | 2 | 0 | 2 | 0 | 0 | complete |
| `B401` | E24 Full-Scope Batch `B401` | 4 | 0 | 4 | 0 | 0 | complete |
| `B402` | E24, E29 Full-Scope Batch `B402` | 4 | 1 | 3 | 0 | 0 | in_progress |
| `B403` | E24 Full-Scope Batch `B403` | 4 | 0 | 4 | 0 | 0 | complete |
| `B404` | E24 Full-Scope Batch `B404` | 3 | 0 | 3 | 0 | 0 | complete |
| `B405` | E24 Full-Scope Batch `B405` | 4 | 0 | 4 | 0 | 0 | complete |
| `B406` | E24 Full-Scope Batch `B406` | 3 | 0 | 3 | 0 | 0 | complete |
| `B407` | E24 Full-Scope Batch `B407` | 4 | 0 | 4 | 0 | 0 | complete |
| `B408` | E24, E29 Full-Scope Batch `B408` | 4 | 1 | 3 | 0 | 0 | in_progress |
| `B409` | E24 Full-Scope Batch `B409` | 3 | 0 | 3 | 0 | 0 | complete |
| `B410` | E24 Full-Scope Batch `B410` | 3 | 0 | 3 | 0 | 0 | complete |
| `B411` | E24 Full-Scope Batch `B411` | 3 | 0 | 3 | 0 | 0 | complete |
| `B412` | E24 Full-Scope Batch `B412` | 3 | 0 | 3 | 0 | 0 | complete |
| `B413` | E24 Full-Scope Batch `B413` | 3 | 0 | 3 | 0 | 0 | complete |
| `B414` | E24 Full-Scope Batch `B414` | 3 | 0 | 3 | 0 | 0 | complete |
| `B415` | E24, E29 Full-Scope Batch `B415` | 4 | 1 | 3 | 0 | 0 | in_progress |
| `B416` | E24 Full-Scope Batch `B416` | 2 | 0 | 2 | 0 | 0 | complete |
| `B417` | E24 Full-Scope Batch `B417` | 4 | 0 | 4 | 0 | 0 | complete |
| `B418` | E24 Full-Scope Batch `B418` | 3 | 0 | 3 | 0 | 0 | complete |
| `B419` | E24 Full-Scope Batch `B419` | 4 | 0 | 4 | 0 | 0 | complete |
| `B420` | E24 Full-Scope Batch `B420` | 3 | 0 | 3 | 0 | 0 | complete |
| `B421` | E24 Full-Scope Batch `B421` | 4 | 0 | 4 | 0 | 0 | complete |
| `B422` | E24 Full-Scope Batch `B422` | 3 | 0 | 3 | 0 | 0 | complete |
| `B423` | E24 Full-Scope Batch `B423` | 4 | 0 | 4 | 0 | 0 | complete |
| `B424` | E24 Full-Scope Batch `B424` | 3 | 0 | 3 | 0 | 0 | complete |
| `B425` | E24 Full-Scope Batch `B425` | 4 | 0 | 4 | 0 | 0 | complete |
| `B426` | E24 Full-Scope Batch `B426` | 3 | 0 | 3 | 0 | 0 | complete |
| `B427` | E24 Full-Scope Batch `B427` | 4 | 0 | 4 | 0 | 0 | complete |
| `B428` | E24 Full-Scope Batch `B428` | 3 | 0 | 3 | 0 | 0 | complete |
| `B429` | E24 Full-Scope Batch `B429` | 4 | 0 | 4 | 0 | 0 | complete |
| `B430` | E24 Full-Scope Batch `B430` | 3 | 0 | 3 | 0 | 0 | complete |
| `B431` | E24 Full-Scope Batch `B431` | 4 | 0 | 4 | 0 | 0 | complete |
| `B432` | E24 Full-Scope Batch `B432` | 3 | 0 | 3 | 0 | 0 | complete |
| `B434` | E27, E29 Full-Scope Batch `B434` | 10 | 1 | 9 | 0 | 0 | in_progress |
| `B435` | E27 Full-Scope Batch `B435` | 14 | 0 | 14 | 0 | 0 | complete |
| `B436` | E27 Full-Scope Batch `B436` | 7 | 0 | 7 | 0 | 0 | complete |
| `B437` | E27 Full-Scope Batch `B437` | 14 | 0 | 14 | 0 | 0 | complete |
| `B438` | E27 Full-Scope Batch `B438` | 7 | 0 | 7 | 0 | 0 | complete |
| `B439` | E27 Full-Scope Batch `B439` | 14 | 0 | 14 | 0 | 0 | complete |
| `B440` | E27 Full-Scope Batch `B440` | 7 | 0 | 7 | 0 | 0 | complete |
| `B442` | E27 Full-Scope Batch `B442` | 16 | 0 | 16 | 0 | 0 | complete |
| `B443` | E27 Full-Scope Batch `B443` | 14 | 0 | 14 | 0 | 0 | complete |
| `B444` | E27 Full-Scope Batch `B444` | 16 | 0 | 16 | 0 | 0 | complete |
| `B445` | E27 Full-Scope Batch `B445` | 20 | 0 | 20 | 0 | 0 | complete |
| `B446` | E27 Full-Scope Batch `B446` | 22 | 0 | 22 | 0 | 0 | complete |
| `B448` | E27 Full-Scope Batch `B448` | 11 | 0 | 11 | 0 | 0 | complete |
| `B449` | E27 Full-Scope Batch `B449` | 14 | 0 | 14 | 0 | 0 | complete |
| `B450` | E27 Full-Scope Batch `B450` | 14 | 0 | 14 | 0 | 0 | complete |
| `B451` | E27 Full-Scope Batch `B451` | 10 | 0 | 10 | 0 | 0 | complete |
| `B452` | E27 Full-Scope Batch `B452` | 13 | 0 | 13 | 0 | 0 | complete |
| `B453` | E29 Full-Scope Batch `B453` | 15 | 15 | 0 | 0 | 0 | planned |
| `B454` | E29 Full-Scope Batch `B454` | 12 | 12 | 0 | 0 | 0 | planned |
| `B455` | E29 Full-Scope Batch `B455` | 11 | 11 | 0 | 0 | 0 | planned |
| `B456` | E29 Full-Scope Batch `B456` | 11 | 11 | 0 | 0 | 0 | planned |
| `B457` | E29 Full-Scope Batch `B457` | 11 | 11 | 0 | 0 | 0 | planned |
| `B458` | E29 Full-Scope Batch `B458` | 4 | 4 | 0 | 0 | 0 | planned |
| `B460` | E29 Full-Scope Batch `B460` | 18 | 18 | 0 | 0 | 0 | planned |
| `B461` | E29 Full-Scope Batch `B461` | 21 | 21 | 0 | 0 | 0 | planned |
| `B462` | E29 Full-Scope Batch `B462` | 4 | 4 | 0 | 0 | 0 | planned |
| `B464` | E29 Full-Scope Batch `B464` | 15 | 15 | 0 | 0 | 0 | planned |
| `B465` | E29 Full-Scope Batch `B465` | 13 | 13 | 0 | 0 | 0 | planned |
| `B488` | E30 Full-Scope Batch `B488` | 2 | 0 | 2 | 0 | 0 | complete |
| `B523` | E33 Full-Scope Batch `B523` | 5 | 0 | 5 | 0 | 0 | complete |
| `B524` | E33 Full-Scope Batch `B524` | 4 | 0 | 4 | 0 | 0 | complete |
| `B525` | E33 Full-Scope Batch `B525` | 4 | 0 | 4 | 0 | 0 | complete |
| `B526` | E33 Full-Scope Batch `B526` | 5 | 0 | 5 | 0 | 0 | complete |
| `B527` | E33 Full-Scope Batch `B527` | 4 | 0 | 4 | 0 | 0 | complete |
| `B528` | E33 Full-Scope Batch `B528` | 4 | 0 | 4 | 0 | 0 | complete |
| `B529` | E33 Full-Scope Batch `B529` | 5 | 0 | 5 | 0 | 0 | complete |
| `B530` | E33 Full-Scope Batch `B530` | 4 | 0 | 4 | 0 | 0 | complete |
| `B531` | E33 Full-Scope Batch `B531` | 4 | 0 | 4 | 0 | 0 | complete |
| `B532` | E33 Full-Scope Batch `B532` | 5 | 0 | 5 | 0 | 0 | complete |
| `B533` | E33 Full-Scope Batch `B533` | 4 | 0 | 4 | 0 | 0 | complete |
| `B534` | E33 Full-Scope Batch `B534` | 4 | 0 | 4 | 0 | 0 | complete |
| `B535` | E33 Full-Scope Batch `B535` | 15 | 0 | 15 | 0 | 0 | complete |
| `B536` | E33 Full-Scope Batch `B536` | 15 | 0 | 15 | 0 | 0 | complete |
| `B537` | E33 Full-Scope Batch `B537` | 15 | 0 | 15 | 0 | 0 | complete |
| `B538` | E33 Full-Scope Batch `B538` | 15 | 0 | 15 | 0 | 0 | complete |
| `B563` | E35 Full-Scope Batch `B563` | 6 | 0 | 6 | 0 | 0 | complete |
| `B564` | E35 Full-Scope Batch `B564` | 5 | 0 | 5 | 0 | 0 | complete |
| `B565` | E35 Full-Scope Batch `B565` | 5 | 0 | 5 | 0 | 0 | complete |
| `B566` | E35 Full-Scope Batch `B566` | 6 | 0 | 6 | 0 | 0 | complete |
| `B567` | E35 Full-Scope Batch `B567` | 5 | 0 | 5 | 0 | 0 | complete |
| `B568` | E35 Full-Scope Batch `B568` | 5 | 0 | 5 | 0 | 0 | complete |
| `B569` | E35 Full-Scope Batch `B569` | 5 | 0 | 5 | 0 | 0 | complete |
| `B570` | E35 Full-Scope Batch `B570` | 6 | 0 | 6 | 0 | 0 | complete |
| `B571` | E35 Full-Scope Batch `B571` | 5 | 0 | 5 | 0 | 0 | complete |
| `B572` | E35 Full-Scope Batch `B572` | 5 | 0 | 5 | 0 | 0 | complete |
| `B573` | E35 Full-Scope Batch `B573` | 6 | 0 | 6 | 0 | 0 | complete |
| `B574` | E35 Full-Scope Batch `B574` | 5 | 0 | 5 | 0 | 0 | complete |
| `B575` | E35 Full-Scope Batch `B575` | 5 | 0 | 5 | 0 | 0 | complete |
| `B576` | E35 Full-Scope Batch `B576` | 5 | 0 | 5 | 0 | 0 | complete |
| `B577` | E35 Full-Scope Batch `B577` | 6 | 0 | 6 | 0 | 0 | complete |
| `B578` | E35 Full-Scope Batch `B578` | 5 | 0 | 5 | 0 | 0 | complete |
| `B579` | E35 Full-Scope Batch `B579` | 5 | 0 | 5 | 0 | 0 | complete |
| `B580` | E35 Full-Scope Batch `B580` | 5 | 0 | 5 | 0 | 0 | complete |
| `B581` | E35 Full-Scope Batch `B581` | 9 | 0 | 9 | 0 | 0 | complete |
| `B582` | E35 Full-Scope Batch `B582` | 6 | 0 | 6 | 0 | 0 | complete |
| `B583` | E35 Full-Scope Batch `B583` | 9 | 0 | 9 | 0 | 0 | complete |
| `B584` | E35 Full-Scope Batch `B584` | 6 | 0 | 6 | 0 | 0 | complete |
| `B585` | E35 Full-Scope Batch `B585` | 9 | 0 | 9 | 0 | 0 | complete |
| `B586` | E35 Full-Scope Batch `B586` | 6 | 0 | 6 | 0 | 0 | complete |
| `B587` | E35 Full-Scope Batch `B587` | 9 | 0 | 9 | 0 | 0 | complete |
| `B588` | E35 Full-Scope Batch `B588` | 6 | 0 | 6 | 0 | 0 | complete |
| `B589` | E36 Full-Scope Batch `B589` | 5 | 0 | 5 | 0 | 0 | complete |
| `B590` | E36 Full-Scope Batch `B590` | 4 | 0 | 4 | 0 | 0 | complete |
| `B591` | E36 Full-Scope Batch `B591` | 4 | 0 | 4 | 0 | 0 | complete |
| `B592` | E36 Full-Scope Batch `B592` | 4 | 0 | 4 | 0 | 0 | complete |
| `B593` | E36 Full-Scope Batch `B593` | 4 | 0 | 4 | 0 | 0 | complete |
| `B594` | E36 Full-Scope Batch `B594` | 4 | 0 | 4 | 0 | 0 | complete |
| `B595` | E36 Full-Scope Batch `B595` | 4 | 0 | 4 | 0 | 0 | complete |
| `B596` | E36 Full-Scope Batch `B596` | 5 | 0 | 5 | 0 | 0 | complete |
| `B597` | E36 Full-Scope Batch `B597` | 4 | 0 | 4 | 0 | 0 | complete |
| `B598` | E36 Full-Scope Batch `B598` | 4 | 0 | 4 | 0 | 0 | complete |
| `B599` | E36 Full-Scope Batch `B599` | 4 | 0 | 4 | 0 | 0 | complete |
| `B600` | E36 Full-Scope Batch `B600` | 4 | 0 | 4 | 0 | 0 | complete |
| `B601` | E36 Full-Scope Batch `B601` | 4 | 0 | 4 | 0 | 0 | complete |
| `B602` | E36 Full-Scope Batch `B602` | 4 | 0 | 4 | 0 | 0 | complete |
| `B603` | E36 Full-Scope Batch `B603` | 12 | 0 | 12 | 0 | 0 | complete |
| `B604` | E36 Full-Scope Batch `B604` | 12 | 0 | 12 | 0 | 0 | complete |
| `B605` | E36 Full-Scope Batch `B605` | 12 | 0 | 12 | 0 | 0 | complete |
| `B606` | E36 Full-Scope Batch `B606` | 12 | 0 | 12 | 0 | 0 | complete |
| `B607` | E36 Full-Scope Batch `B607` | 12 | 0 | 12 | 0 | 0 | complete |
| `B608` | E36 Full-Scope Batch `B608` | 12 | 0 | 12 | 0 | 0 | complete |
| `B609` | E36 Full-Scope Batch `B609` | 12 | 0 | 12 | 0 | 0 | complete |
| `B610` | E36 Full-Scope Batch `B610` | 12 | 0 | 12 | 0 | 0 | complete |
| `B628` | E37 Full-Scope Batch `B628` | 2 | 0 | 2 | 0 | 0 | complete |

## Session Handoff Notes
- ห้ามเขียนโค้ดส่วนขยายชุดที่ 2 (`packages/*`, `apps/*`, `evals/*`, `tests/*` นอก Stage 1) จนกว่าผู้ใช้จะยืนยัน 30 connectors + 4 channels + จบ Stage 1
- เมื่อเริ่ม `B467` (`E30`): เพิ่ม contract ใหม่ลง `.importlinter` พร้อมสร้างแพ็กเกจนั้น (ADR-017) และคง feature flags ทุกตัวเป็น `False` จนกว่า Base/Ext1 Live Gates + `docs/plan/ext2/09-launch-checklist.md` จะผ่านครบ
