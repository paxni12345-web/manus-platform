# DECISIONS — Architecture Decision Records (ADRs)

> **เอกสารแผน Stage 1 (`DECISIONS.md`)** · บันทึกการตัดสินใจเชิงสถาปัตยกรรม ค่าเริ่มต้น และผลการตรวจ MANIFEST

---

### ADR-001: โครงสร้าง Monorepo และฐาน MANIFEST 957 → 961 ไฟล์ (+0.4%)
- **บริบท**: ตาราง A4 ในไฟล์ 1/4 ประมาณ ~807 ไฟล์ (±25%) ขณะที่ไฟล์ 3/4 และ 4/4 ระบุรายการละเอียดครบ 957 ไฟล์ (482 source, 360 test, 115 config/doc/asset) พร้อมคำสั่งให้ยึด 957 ไฟล์เป็นเกณฑ์หลัก ต่อมาผู้ใช้ยืนยันการใช้ self-hosted SearXNG และ Lightning AI Studio จึงเพิ่มไฟล์รองรับอีก 4 ไฟล์
- **การตัดสินใจ**: ใช้ฐาน 957 ไฟล์เป็นแกนหลักของ `docs/plan/MANIFEST.md` และ `docs/plan/manifest.json` แล้วขยายอย่างเป็นระบบเป็น **961 ไฟล์** (`483 source`, `361 test`, `117 config/doc/asset`) โดยเพิ่ม +4 ไฟล์ SearXNG & Lightning (`packages/tools/web/search_providers/searxng.py`, `tests/unit/tools/web/search_providers/test_searxng.py`, `infra/searxng/settings.yml`, `infra/lightning/start.sh`) แบ่งครบ 50 batches (`B01`–`B50`)
- **ผลกระทบ**: เพิ่มขึ้น `+0.4%` (`+4` จาก `957`) ซึ่งอยู่ในเกณฑ์ `±10%` อย่างชัดเจน และคง unit test คู่กับโค้ดทุกโมดูลตั้งแต่วันแรก

### ADR-002: Dependency Inversion ด้วย Protocol Ports เพื่อรักษา Layering
- **บริบท**: คำอธิบายบางไฟล์ในไฟล์ 3–4 อ้างถึงชั้นบนกว่า ซึ่งจะขัดกฎ `.importlinter`:
  1. `tools` (`todo_update`, `ask_user`, `notify_user`, `spawn_subagent`, `finish`) ห้าม import `agent_core` หรือ `apps/api`
  2. `security/audit.py` ต้องไม่ import `packages/db` (`security` import ได้แค่ `contracts, config`)
  3. `llm/usage_recorder.py` ต้องไม่ import `packages/db` (`llm` import ได้แค่ `contracts, config, security, observability`)
  4. `context/summarizer.py` ต้องไม่ import `agent_core/prompts/compaction.md` โดยตรง
- **การตัดสินใจ**: นิยาม Protocol ports ใน `packages/contracts/tool.py` (`EventEmitterPort`, `PlanPort`, `SubagentPort`, `FinishPort`, `AuditSink`, `UsageSink`) และส่ง `compaction_prompt: str` เข้า `summarizer` จาก `agent_core/context_builder.py`; `agent_core/runtime.py` และ `worker/runtime_factory.py` เป็นผู้ประกอบ concrete implementation เข้าด้วยกัน
- **ผลกระทบ**: Dependency graph เป็น DAG 100% ตรวจสอบผ่านตั้งแต่ Stage 1 และ `.importlinter` ใน CI

### ADR-003: แยก Tool Server ออกจาก DB และ Secrets ภายใน Sandbox
- **บริบท**: `packages/sandbox` มีทั้งฝั่ง host (`manager.py`, `pool.py`, `reaper.py`) ที่คุยกับ DB และฝั่งใน sandbox (`packages/sandbox/toolserver/*`) ที่รันใน container ที่ LLM เข้าถึงได้
- **การตัดสินใจ**: `packages/sandbox/toolserver/*` ห้าม import `packages/db` หรือ `packages/config/secrets` เด็ดขาด โดยใช้เฉพาะ `contracts/sandbox.py`, `security/path_guard.py`, และ stdlib/FastAPI ภายใน sandbox เท่านั้น; การเรียก LLM/Web Search จากภายใน sandbox ให้ผ่าน server-side proxy token อายุสั้น
- **ผลกระทบ**: ต่อให้ sandbox ถูกเจาะ จะไม่มี database credential หรือ LLM/Search API key ให้ขโมย

### ADR-004: ค่าเริ่มต้น LLM Layer และ Model Routing
- **การตัดสินใจ**:
  - Primary provider: `AnthropicProvider` (`claude-sonnet-4-6` / configurable), Secondary: `GeminiProvider`, Tertiary: `OpenAICompatProvider`
  - Role routing: `planner` และ `judge` ใช้โมเดลใหญ่; `executor` ใช้โมเดลหลัก; `summarizer` ใช้โมเดลเล็กเร็วราคาถูก — ทั้งหมดอ่านจาก `packages/config/model_catalog.yaml`
  - Prompt caching breakpoint วางหลัง `system` → `tools` → `notes/plan` เพื่อรักษา prefix คงที่ตลอด task

### ADR-005: Sandbox Provider — Hardened Docker Local/Dev First พร้อม Pluggable Protocol (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**:
  - ใช้ `DockerProvider` แบบ hardened เป็นค่าเริ่มต้นหลักตั้งแต่ local/dev/MVP (`SANDBOX_PROVIDER=docker`: non-root, `cap_drop=ALL`, `seccomp.json`, read-only rootfs + tmpfs, `pids`/`cpu`/`mem` limits, `network=restricted` ใน `B07`–`B14`)
  - คง `SandboxProvider` protocol (`packages/sandbox/providers/base.py`) แบบ pluggable ให้ remote providers (`E2B`, `Fly Machines` ใน `B45`) เป็นทางเลือกเสริมในภายหลัง (optional) แทนที่จะบังคับใช้ตั้งแต่ MVP
  - ห้ามเมานต์ `docker.sock` ใน worker container สำหรับ multi-tenant production และห้ามส่ง `SEARXNG_URL` หรือ search/system secrets เข้าไปใน sandbox (สอดคล้อง ADR-003 และ ADR-006; ดูหมายเหตุ non-Docker fallback สำหรับ Lightning AI Studio ใน ADR-007)

### ADR-006: Search Provider Chain — Self-hosted SearXNG (Admin-only) + Fallback (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**:
  - ใช้ **Self-hosted SearXNG** (JSON API ผ่าน `packages/tools/web/search_providers/searxng.py`, `GET {SEARXNG_URL}/search?format=json`) เป็น **primary `SearchProvider`** ก่อน provider อื่น (`B22`)
  - **`SEARXNG_URL` เป็น config ฝั่งผู้ดูแลระบบ (admin-only) เท่านั้น** ใน `packages/config/settings.py` (พร้อม `SEARXNG_LANG`, `SEARXNG_CATEGORIES`) — **ห้ามผู้ใช้ปลายทางหรือ LLM tool arguments ตั้งค่าหรือ override `SEARXNG_URL` เด็ดขาด** เพื่อป้องกัน SSRF
  - ใช้ `infra/searxng/settings.yml` (`search.formats: [html, json]`, `limiter: false`) สำหรับ Docker Compose / Lightning; หาก instance ปิด `format=json` ต้องคืน error ที่ระบุสาเหตุชัดเจน (ไม่ล้มเหลวเงียบ)
  - รองรับ **fallback chain** ใน `packages/tools/web_search/tool.py` ผ่าน `SearchProvider` modules ใน `packages/tools/web/search_providers/` (`searxng.py` → `brave.py` → `tavily.py` → `serper.py`) พร้อม **optional DuckDuckGo (`ddg`) fallback** ภายใน `web_search/tool.py` เมื่อ SearXNG ไม่ได้ตั้งค่าหรือ instance/tunnel ล่ม (และใช้ mock/`respx` ใน `tests/unit/tools/web/search_providers/test_searxng.py` และ `tests/unit/tools/web_search/test_tool.py`) — จึงคง provider modules 4 ตัว (`searxng`, `brave`, `tavily`, `serper`) โดยไม่เพิ่ม module ของ DuckDuckGo แยกต่างหากใน `search_providers/`
  - **ผลต่อ MANIFEST**: เพิ่ม +4 ไฟล์ (`searxng.py`, `test_searxng.py`, `infra/searxng/settings.yml`, `infra/lightning/start.sh`) ขยาย MANIFEST อย่างสะอาดจาก `957 → 961` ไฟล์ (`+0.4%` ภายในเป้า `±10%`)

### ADR-007: Cloud-Agnostic Deployment — Docker Compose, Lightning AI Studio และ Render (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**: ออกแบบระบบให้ **Cloud-agnostic** รองรับ 3 เป้าหมายหลักโดยไม่ผูกขาด vendor:
  1. **Docker Compose (`infra/docker-compose.yml`, `B02`)**: สำหรับ local dev และ self-hosted VPS (Postgres + Redis + MinIO + API + Worker + Web + optional SearXNG ใช้ `infra/searxng/settings.yml`) คู่กับ hardened `SANDBOX_PROVIDER=docker`
  2. **Lightning AI Studio (`infra/lightning/start.sh`, `B49`)**: Supervisor script รัน API, Worker, Web บน Studio เดียว พร้อมตัวเลือก **internal SearXNG `:8099`** (`format=json` เปิดอยู่ ลดการพึ่ง Colab/tunnel) — **Non-Docker Fallback Note**: เนื่องจาก Lightning AI Studio ไม่มี Docker daemon ภายใน Studio จึงไม่สามารถรัน `DockerProvider` ใน Studio โดยตรง; แนวทาง fallback คือต่อเชื่อม remote `SandboxProvider` (`E2B`/`Fly`/remote Docker host over TLS) สำหรับ multi-tenant หรือใช้โหมด local-subprocess แบบจำกัดสิทธิ์เฉพาะ single-user dev เท่านั้น
  3. **Render (`infra/render/render.yaml`, `B49`)**: Managed cloud Blueprint (web API + background worker + Next.js web + managed Redis + Postgres, `envVars` `sync: false` สำหรับ secrets) ใช้ external `SEARXNG_URL` (หรือ fallback search providers) คู่กับ optional remote `SandboxProvider`

### ADR-008: Multi-user + OAuth + Quota ตั้งแต่ต้น พร้อม DEV_SINGLE_USER_BYPASS สำหรับ Phase 1 (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**: ออกแบบและบังคับใช้ **Multi-user + OAuth (Google/GitHub PKCE) + Quota** ตั้งแต่เริ่มต้น (`users`, `api_keys`, `rls_policies`, quota & rate limit ใน `B03`, `B39`–`B42`) โดยมี `DEV_SINGLE_USER_BYPASS=true` เฉพาะสำหรับ Phase 1 CLI (`apps/cli`) และ local dev เท่านั้น (ต้องปิดเป็น `false` ใน deployment ที่เปิดให้ผู้ใช้หลายราย)

### ADR-009: ภาษา UI เริ่มต้น (th/en) และ Cost Guard (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**: ภาษา UI เริ่มต้น **`th`** พร้อมตัวสลับภาษา **`en`** ผ่าน `next-intl` (บังคับ key parity 100% ระหว่าง `th.json` และ `en.json`); Cost Guard ค่าเริ่มต้นต่อ task คือ **`$1.00 USD` / `30 minutes` (`1800s`) / `80 steps`** แจ้งเตือนที่ `80%` และ `95%` แล้วหยุดเมื่อครบ `100%`

### ADR-010: นโยบายการตรวจสอบ Manifest & Test Mapping
- **การตัดสินใจ**: ไฟล์ primary ทั้งหมด **637 ไฟล์** (`source 483 + config/doc/asset 117 + integration/security/e2e 37`) บวก unit test `🧪` **324 ไฟล์** = **961 ไฟล์** (ขยายจากฐาน 957 ไฟล์ +4 ไฟล์ = `+0.4%`); ไฟล์โค้ดที่ไม่มี test แยกต่างหาก (เช่น `schema.py`, `models/*.py`, `migrations/*`, `__init__.py`, `contracts-ts/*`, `app/*/page.tsx`, `components/ui/*`) ต้องระบุ `test_file` ร่วมหรือ `no_test_reason` ชัดเจนใน `manifest.json`

### ADR-011: Agent Core ContextPort & Dynamic Router Registration Across Batches
- **การตัดสินใจ**: เพื่อให้ `B11`–`B14` (`agent_core` CLI MVP) ทำงานได้ก่อน `B15`–`B17` (`context`) และ `B19` (`apps/api` core) ทำงานได้ก่อน `B39`–`B42` (auth/quota/billing/uploads):
  - `agent_core/context_builder.py` (`B12`) ใช้ `ContextPort` protocol พร้อม fallback window แบบง่ายใน B12–B14 และเชื่อม `packages/context/ContextManager` ใน `B17`/`B19`
  - `apps/api/routers/__init__.py` (`B19`) mount core routers (`health`, `tasks`, `messages`, `events`, `replay`) และเพิ่ม auth/usage/share/admin/uploads routers ใน `B39`–`B42`

### ADR-012: Confirmed Phase 2 Extension Scope, Default-OFF Feature Flags & Base Gate Waiver (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed ตามคำสั่ง `"เอาค่าแนะนำทั้งหมด"`)
- **การตัดสินใจ**:
  - **Selected Packs (12 Packs, 55 Active Batches, `1,449` ไฟล์ใหม่ + `68` scoped base edits)**: รวม `E0`, `E1` (core + MCP + **7 connectors**: `gmail`, `google_calendar`, `google_drive`, `slack`, `github`, `notion`, `line`), `E3`, `E6`, `E2`, `E4`, `E7`, `E5`, `E8-basic` (Orgs/RBAC/Policy/Workspaces/BYOK), `E10` (Notifications/PDPA/Flags/Kill Switch), `E12-web-ui` (`packages/ui` + `apps/web` ext), และ `E16` (**98 eval YAML tasks** `E001`–`E100` ยกเว้น `E089`–`E090`, graders, fake servers, int/sec/chaos/load/e2e, ext docs)
  - **Excluded / Deferred Packs**: ตัด `E9` (Billing/Stripe), `E8-enterprise` (SSO/SCIM/`audit_export`/`data_residency`), `E11` (K8s operator/Firecracker/egress proxy), `E12-admin` (`apps/admin` + `admin_*` routers), `E13` (Expo mobile), `E14` (Python/TS SDK/docs-site), `E15` (Terraform/Helm/ArgoCD), และ 9 connectors ที่ไม่ได้เลือก พร้อมสงวนเลข migration `0014_billing.py` ไว้สำหรับอนาคต (Alembic เชื่อม `0013 -> 0015`)
  - **Default-OFF Feature Flags & Base Gate Waiver**: อนุญาตให้เริ่มเขียนโค้ดส่วนขยายตั้งแต่ `B51` โดยทุก pack ปิดด้วย feature flag (`False` เริ่มต้น) แม้ Base Gate ด้าน live Docker sandbox / live LLM 25-task eval / pilot feedback ของ Phase 1 (`94e4bc4`) ยังอยู่ในสถานะ pending live verification แต่ **ห้ามเปิด flag ใน production** จนกว่าทั้ง Base Live Gates และ Per-Pack Acceptance Gates (`docs/plan/ext/04-ext-acceptance.md`) จะผ่านครบ

### ADR-013: Layer Isolation Extensions — Takeover Gateway Decoupling & ToolContext DI (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**:
  - **`apps/api` ยังคงห้าม import `agent_core` และ `sandbox` ตาม Phase 1**: Router `apps/api/routers/takeover.py` (`B86`) ใช้ `packages/db/repositories/takeover_repo.py`, `packages/contracts/takeover.py`, และ `packages/security/signed_urls.py` ออก signed token / gateway URL ไปยัง sandbox toolserver โดยไม่ import `packages/sandbox/*`
  - **`ToolContext` Dependency Injection**: `packages/tools/*` ห้าม import `connectors`, `memory`, หรือ `scheduler` โดยตรง รับ capability ports ผ่าน `ToolContext` ที่ `agent_core/runtime.py` / `worker/runtime_factory.py` inject ให้ตอนรัน
  - **`agent_core` ↔ `orgs`**: `agent_core/safety/policy_engine.py` เรียกใช้ได้เฉพาะ read-only `PolicyEvaluator` ของ `packages/orgs/policy.py` และ `connectors/mcp/transports/stdio.py` รัน child process ได้เฉพาะใน sandbox container ผ่าน `toolserver`

### ADR-014: Dual Manifest (`manifest.json` + `manifest-ext.json`) & 3-Digit Batch Tracking (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**:
  - คง `docs/plan/manifest.json` (`961` ไฟล์ Phase 1) ไว้ไม่ปะปน และเก็บแผนส่วนขยายทั้งหมด (`1,449` ไฟล์) ใน `docs/plan/manifest-ext.json`
  - ขยาย `scripts/check_manifest.py` ให้โหลดทั้งสองไฟล์รวมเป็นกราฟเดียว ตรวจ duplicate/broken dep/cycles/layer hierarchy (รวมชั้น `ui`, `docgen`, `orgs`, `connectors`, `memory`, `notifications`, `platform`, `scheduler`, `skills` และกฎ `tools` / `ui`) และรองรับ batch IDs 3 หลัก (`B\d{2,3}` สำหรับ `B100`–`B130`) ใน `docs/plan/PROGRESS.md` รวมทั้งหมด `2,410` tracked files

### ADR-015: Confirmed Ext2 Scope (12 Packs), Default-OFF Feature Flags & Live Gate Waiver (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed ทั้ง `(ก)` 30 connectors + `stripe` RO + approval ทุก action เขียน/ส่ง/จ่าย, `(ข)` 4 channels ใช้ `discord` แทน `slack`, `(ค)` `E27` 113 ไฟล์ + เริ่ม `B467`)
- **การตัดสินใจ**:
  - **เป้าหมายผู้ใช้ไทยทั่วไป (ไม่ขายองค์กร)**: เลือก **12 Packs** (`44` active batches: `B466` Stage 1 + `43` implementation/test batches, **`1,816` ไฟล์ใหม่**, `~138,374` est. LOC) ตามลำดับสร้าง Layer A (`E30`, `E37`, `E31`, `E39`) → Layer B (`E32`, `E34`) → Layer C (`E17` 30 ตัว โดย `stripe` เป็น `mode=ro` และทำกลุ่มไม่ได้ใช้ท้ายสุด `B143`, `E28` `groq`/`fireworks`/`freemodel_gateway`/`openrouter`, `E25` `web_widget`/`line_oa`/`telegram`/`discord`, `E38`, `E27` th/en + 36 docs + 40 templates + 12 examples, `E29` QA/evals/tests/CI)
  - **Contract-First Batch Placement**: ย้าย contract หลักของ `E30`/`E37`/`E39`/`E25` (`packages/contracts/{verify,security_ext2,costplan,channels}.py` + unit tests) มาอยู่ batch แรกของแต่ละ pack (`B467`, `B611`, `B673`, `B239`) เพื่อให้ทุก batch build/test ได้ในตัวเอง
  - **Deferred Scope (11 Packs + Scoped Exclusions)**: เลื่อน `E18`, `E19`, `E20`, `E21`, `E22`, `E23`, `E24`, `E26`, `E33`, `E35`, `E36` รวมทั้ง Terraform/Helm และ **6 ไฟล์ `apps/admin/*`** (`E25`/`E30`/`E37`); แยก `E39 costplan` ให้เกาะ Phase 1 `usage_ledger` และ `cost_estimates` โดยไม่พึ่ง `E9` (`credit_ledger`) ที่ยังเลื่อนอยู่
  - **Live Gate Waiver & Default-OFF Flags**: ยอมรับ Waiver สำหรับ live Docker/LLM/pilot gates ที่ค้างจาก Base/Ext1 เพื่อให้สร้าง Ext2 ต่อได้ แต่ **feature flag ใหม่ทุกตัว (`ext2_*`) ต้องเริ่มต้นเป็น `False` เสมอ** จนกว่าจะผ่าน Live Gate และ Per-Pack Acceptance Checklist ครบ

### ADR-016: Nested Manifest Path Normalization & Package Markers (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed ตามคำสั่งผู้ใช้)
- **การตัดสินใจ**:
  - Manifest ต้นฉบับตอนที่ 7–8 (`E37`, `E38`, `E39`) มี path ซ้อนรูป `packages/<mod>/.../(packages|apps)/...` และ `tests/unit/<mod>/.../(packages|apps)/...` จำนวน **42 รายการใน scope ที่เลือก** → ทำการ normalize โดยตัดส่วนหน้าออกให้เริ่มที่ `(packages|apps)/...` ตัวใน (และ `tests/unit/<หลัง packages|apps>`) เพื่อให้สอดคล้องกับโครงสร้าง monorepo จริง
  - เพิ่ม package `__init__.py` markers (`11` ไฟล์ เช่น `packages/billing/__init__.py`, `packages/tools/ext2/__init__.py`, `packages/tools/ext2/thai/__init__.py`, `packages/connectors_ext/__init__.py`, `packages/channels/adapters/__init__.py`, `packages/llm/providers_ext/__init__.py`) เข้า `manifest-ext2.json` เพื่อป้องกัน `EXTRA` files และให้ import/mypy ทำงานได้สะอาด

### ADR-017: Ext2 Layer Isolation & Deferred `.importlinter` Activation (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**:
  - เพิ่มชั้นและกฎห้ามใน `scripts/check_manifest.py`: `thai` (Rank 2, ไลบรารีล้วน ห้าม import `db`, `tools`, `agent_core`, `connectors`, `channels`, `apps`), `billing` (Rank 4), `connectors_ext` และ `channels` (Rank 5; `connectors_ext` พึ่งได้เฉพาะ `connectors/spec_engine` + `security/untrusted_wrapper`; `channels` ห้าม import `agent_core`, `tools`, `llm`, `sandbox`)
  - **ไม่แก้ `.importlinter` ใน Stage 1**: เนื่องจากแพ็กเกจใหม่ (`packages.thai`, `packages.billing`, `packages.connectors_ext`, `packages.channels`) ยังไม่มีบนดิสก์ การเพิ่มลง `.importlinter` ก่อนจะทำให้ `lint-imports` ล้มทันที — จึงกำหนดให้เพิ่ม contract เข้า `.importlinter` พร้อม Batch แรกที่สร้างแพ็กเกจนั้น

### ADR-018: Tri-Manifest Validation & Build-Order Linear Alembic Chain (Confirmed)
- **สถานะ**: ยืนยันแล้ว (Confirmed)
- **การตัดสินใจ**:
  - ใช้ `docs/plan/manifest-ext2.json` คู่กับ `manifest.json` (`961`) และ `manifest-ext.json` (`1,449`) รวมเป็น **4,226 tracked files** โดย `scripts/check_manifest.py` อ่านทั้ง 3 ไฟล์รวมเป็นกราฟเดียว
  - เชื่อม Alembic migrations ของ 4 packs ที่เลือกเป็นเส้นตรงเส้นเดียวตามลำดับสร้าง Layer A → C (`0020_rls_ext` → `0028_verification` → `0032_security_ext2` → `0033_costplan` → `0023_channels`) พร้อมสงวนเลข `0021`–`0022`, `0024`–`0027`, `0029`–`0031` ไว้สำหรับ packs ที่เลื่อน
