# GLOSSARY — คำศัพท์และมาตรฐานการตั้งชื่อ (Naming Conventions)

> **เอกสารแผน Stage 1 (`GLOSSARY.md`)** · อ้างอิงร่วมกันทั้ง repo เพื่อให้โค้ด 961 ไฟล์สื่อสารความหมายเดียวกัน

---

## 1. คำศัพท์เฉพาะระบบ (Domain Glossary)

| คำศัพท์ | ความหมายมาตรฐานในโปรเจกต์ |
|---|---|
| **Task** | หน่วยการทำงานหลักที่ผู้ใช้สั่ง 1 ครั้ง มีสถานะ `queued → running ↔ waiting_user → done/failed/cancelled` |
| **Step** | การดำเนินการ 1 รอบหรือ 1 การเรียก tool ภายใน task มี `seq`, `idempotency_key`, `tokens`, `cost_usd` และรองรับ `parent_step_id` สำหรับ subagent |
| **Event** | บันทึก append-only ของเหตุการณ์ใน task (`events` table) มี `seq` เพิ่มทีละ 1 แบบ atomic ใช้ทั้ง SSE สดและ Replay |
| **Plan / TodoItem** | รายการแผนงานย่อยใน `/workspace/todo.md` และ DB โดยบังคับ invariant `in_progress <= 1` |
| **Sandbox** | สภาพแวดล้อม Linux แยกขาดต่อ session ที่รัน `toolserver` — ใช้ hardened Docker (`SANDBOX_PROVIDER=docker`) เป็นค่าเริ่มต้นสำหรับ local/dev/MVP และ Docker Compose; คง `SandboxProvider` protocol แบบ pluggable ให้ `e2b`/`fly` เป็น optional remote providers ในภายหลัง (และมี non-Docker fallback note สำหรับ Lightning AI Studio) |
| **Tool Server** | HTTP service ขนาดเล็กภายใน sandbox (`/shell`, `/files`, `/browser`, `/python`, `/ports`, `/health`) ไม่มีสิทธิ์เข้าถึง DB, LLM keys, หรือ system/search secrets (เช่น `SEARXNG_URL`) |
| **SearchProvider / SearXNG** | ตัวให้บริการค้นเว็บใน `packages/tools/web/search_providers/*` (`searxng.py` primary, `brave.py`, `tavily.py`, `serper.py`) โดย `web_search/tool.py` เรียก self-hosted SearXNG JSON API ผ่าน admin-only `SEARXNG_URL` ก่อน แล้ว fallback ไป `brave`/`tavily`/`serper` และ optional DuckDuckGo (`ddg`) fallback ใน `web_search/tool.py` |
| **Cost Guard** | กลไกควบคุมงบประมาณและเวลาต่อ task (ค่าเริ่มต้น `$1.00 USD / 30 นาที (1800s) / 80 steps`, เตือนที่ `80%`/`95%` และหยุดเมื่อครบ `100%`) |
| **Auth Mode (Multi-user / Bypass)** | รองรับ Multi-user + OAuth (Google/GitHub PKCE) + Quota ตั้งแต่ต้น โดยมี `DEV_SINGLE_USER_BYPASS=true` เฉพาะสำหรับ Phase 1 CLI/local dev เท่านั้น |
| **Deployment Targets** | สถาปัตยกรรมแบบ cloud-agnostic รองรับ Docker Compose (`infra/docker-compose.yml`), Lightning AI Studio (`infra/lightning/start.sh` พร้อม optional internal SearXNG `:8099` และ non-Docker fallback) และ Render (`infra/render/render.yaml`) |
| **ToolContext** | บริบทที่ส่งให้ `Tool.run()` ประกอบด้วย `task_id`, `step_id`, `sandbox` binding และ Protocol ports (`event_emitter`, `plan_port`, `subagent_port`, `finish_port`) |
| **Artifact** | ไฟล์หรือผลลัพธ์ระหว่างทางที่ tool สร้างขึ้น (เช่น screenshot, stdout offload file, chart) |
| **Deliverable** | ไฟล์ส่งมอบสุดท้ายที่ระบุใน `finish` (`is_deliverable = True`) และแสดงให้ผู้ใช้ดาวน์โหลด |
| **Offload** | การย้าย output ขนาดใหญ่ (>20KB) ลงไฟล์/Object Storage แล้วส่งเฉพาะ head+tail และ path กลับเข้า LLM context |
| **Compaction** | การย่อประวัติเก่าด้วยโมเดล `summarizer` เมื่อ context เกิน ~70% ของ window โดยคงเป้าหมาย แผน ไฟล์ error และคู่ `tool_use`/`tool_result` |
| **Checkpoint** | Snapshot ของ `AgentState` (`state_version` + `step_seq`) บันทึกหลังจบทุก step เพื่อใช้ resume เมื่อ worker ล่ม |
| **Snapshot (Workspace)** | Archive (`tar+zstd`) ของ `/workspace` บน Object Storage เพื่อหยุด sandbox เมื่อ idle และกู้คืนเมื่อ resume |
| **Warm Pool** | Sandbox ที่สร้างเตรียมไว้ล่วงหน้า (2–5 ตัว) เพื่อลดเวลาเริ่มงานเหลือ < 3 วินาที |
| **Fencing Token** | Token รุ่นที่เพิ่มขึ้นพร้อม distributed lock ของ worker เพื่อกัน split-brain เมื่อ worker เก่าค้างแล้วตื่นกลับมาเขียนทับ |
| **Untrusted Wrapper** | แท็ก `<tool_result untrusted="true">` ที่ห่อเนื้อหาภายนอกและ escape แท็กปิดปลอมเพื่อกัน indirect prompt injection |
| **Cassette** | ไฟล์ YAML บันทึก request/response จริงจาก LLM (scrub secret แล้ว) สำหรับ `ReplayProvider` ในเทสต์ |

---

## 2. มาตรฐานการตั้งชื่อ (Naming Conventions)

### Python (`packages/*`, `apps/api`, `apps/worker`, `apps/cli`, `evals`, `scripts`)
- **ไฟล์และโมดูล**: `snake_case.py` (เช่น `path_guard.py`, `task_repo.py`)
- **Unit tests**: จับคู่แบบ `packages/<pkg>/<subpath>.py` → `tests/unit/<pkg>/test_<name>.py` และ `apps/<app>/<subpath>.py` → `tests/unit/<app>/<subpath_dir>/test_<name>.py`
- **ชื่อฟังก์ชัน test**: `test_<behavior>_when_<condition>`
- **Classes / Protocols / Pydantic Models**: `PascalCase` (เช่น `LLMProvider`, `ToolResult`, `SandboxManager`)
- **ID Types**: ULID NewType/Annotated strings (`UserId`, `TaskId`, `MessageId`, `StepId`, `EventId`, `FileId`, `SandboxId`, `ApprovalId`, `ApiKeyId`)
- **Constants / Env Vars**: `SCREAMING_SNAKE_CASE` (เช่น `CONTRACT_VERSION`, `MAX_TOOL_OUTPUT_BYTES`)
- **Money**: ใช้ `Decimal` (หน่วย USD) เสมอ ห้ามใช้ `float`

### TypeScript / Next.js (`apps/web`, `packages/contracts-ts`)
- **React Components**: `PascalCase.tsx` คู่กับ `PascalCase.test.tsx` (เช่น `ComputerPanel.tsx`, `ComputerPanel.test.tsx`)
- **Hooks / Stores / Lib**: `kebab-case.ts` คู่กับ `.test.ts` (เช่น `use-task-stream.ts`, `event-reducer.ts`, `task-store.ts`)
- **Types / Interfaces**: `PascalCase` สร้างอัตโนมัติใน `@agent/contracts` (`packages/contracts-ts`) ห้ามแก้ไขด้วยมือ
- **i18n Keys**: `namespace.section.key` ตรงกันทั้ง `th.json` (ภาษาเริ่มต้น `th`) และ `en.json` (สลับ `en` ได้)
