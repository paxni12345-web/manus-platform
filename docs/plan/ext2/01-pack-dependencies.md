# 01 · Pack Dependencies, Layer Hierarchy & Scoped Existing Edits

> **Stage 1 Planning Deliverable (`B466`)** · อ้างอิง Guide §3–§4, §7 และกฎสถาปัตยกรรม `scripts/check_manifest.py`

## 1. แผนผังการพึ่งพาระหว่าง Pack (Layer A → B → C)

```mermaid
flowchart TD
    Base["Base + Ext1 (74a0251 · 2,410 files)"]
    A1["E30: Blind Verifier & 20 Checkers"]
    A2["E37: Taint Tracking & Policy Lang & 120 Attacks"]
    A3["E31: Eval Lab & 40 Fakesites"]
    A4["E39: Costplan (Decoupled on usage_ledger)"]
    B1["E32: Context & Long-Horizon Memory"]
    B2["E34: Browser Ext2 & 40 Patterns"]
    C1["E17: Spec Engine & 30 Connectors"]
    C2["E28: Router Ext & 4 LLM Providers"]
    C3["E25: Channel Gateway & 4 Channels"]
    C4["E38: Thai-first, Forms & LINE Ext"]
    C5["E27: th/en Helpers, Docs & Templates"]
    QA["E29: Scoped Graders, Suites, Int/Sec/CI"]

    Base --> A1
    Base --> A2
    A1 --> A3
    Base --> A4
    C2 --> A4
    Base --> B1
    Base --> B2
    A3 --> B2
    Base --> C1
    A2 --> C1
    Base --> C2
    Base --> C3
    A2 --> C3
    Base --> C4
    C3 --> C4
    Base --> C5
    A1 --> QA
    A2 --> QA
    C1 --> QA
    C2 --> QA
    C3 --> QA
```

## 2. Layer Hierarchy และกฎห้ามการ Import (`.importlinter` Scope)

| Layer Rank | Modules / Packages | กฎสำคัญเพิ่มเติมใน Ext2 |
|---:|---|---|
| 0 | `contracts`, `docs`, `root`, `ui` | ห้าม import package ภายในใด ๆ (`packages/contracts/{verify,security_ext2,costplan,channels}.py`) |
| 1 | `config`, `contracts-ts` | เพิ่ม feature flags/limits เฉพาะใน `packages/config/*` (ค่าเริ่มต้นปิดทุกตัว) |
| 2 | `security`, `db`, `observability`, `infra`, **`thai`** | `thai` เป็นไลบรารีล้วน (ห้าม import `db`, `tools`, `agent_core`, `connectors`, `channels`, `apps`); `security` ห้าม import `db` หรือ `agent_core` |
| 3 | `sandbox`, `llm`, `docgen` | `sandbox/toolserver/browser_ext2` ห้าม import `db` หรือ `config.secrets` (ADR-003); `llm` ห้าม import `db` |
| 4 | `orgs`, `connectors`, `memory`, **`billing`** | `billing/costplan` ใช้ `contracts/costplan`, `llm/cost`, `db` โดยไม่พึ่ง `E9` (`credit_ledger`/Stripe) |
| 5 | `notifications`, `platform`, `scheduler`, `tools`, **`connectors_ext`**, **`channels`** | `connectors_ext` พึ่งเฉพาะ `connectors/spec_engine` + `security/untrusted_wrapper` (ห้าม `tools`/`db`/`agent_core`); `channels` ห้าม import `agent_core`/`tools`/`llm`/`sandbox` |
| 6 | `skills`, `context`, `scripts` | `scripts/*` ห้าม import `web` (`apps/web`) หรือ `evals` (rank 7–8) |
| 7 | `agent_core`, `web` | `agent_core/verify` และ `agent_core/templates` เชื่อมต่อกับ `llm`/`security`/`tools` ได้ |
| 8 | `api`, `worker`, `cli`, `evals`, `web-e2e` | `apps/api` ห้าม import `agent_core`/`sandbox`/`tools`/`llm`/`context` (dispatch ผ่าน repo + queue/gateway เท่านั้น) |
| 9 | `eval-tasks`, `tests` | Test และ YAML evals เท่านั้น |

> **หมายเหตุ `.importlinter`**: ไฟล์ [.importlinter](file:///root/.gemini/antigravity-cli/scratch/manus-platform/.importlinter) จะยังไม่ถูกแก้ไขใน Stage 1 เนื่องจากแพ็กเกจใหม่ (`packages.thai`, `packages.billing`, `packages.connectors_ext`, `packages.channels`) ยังไม่มีบนดิสก์ มิฉะนั้น `lint-imports` จะฟ้อง missing package โดยจะเพิ่ม contract ใหม่เข้า `.importlinter` ทันทีใน Batch แรกของแต่ละแพ็กเกจ (`B467`–`B673`)

## 3. การปรับปรุงไฟล์เดิมที่มีอยู่ (Scoped Base/Ext1 Edits จาก Guide §7)
จาก 63 ไฟล์ใน Guide §7 รอบนี้แตะเฉพาะไฟล์ที่เกี่ยวข้องกับ **12 packs ที่เลือก** (~28 ไฟล์ — ไม่เพิ่ม imports/config สำหรับ `gui_agent`, `voice`, `mlops`, `marketplace`, `partners`, `enterprise` ที่เลื่อนไว้):
- **Contracts & Config**: `packages/contracts/{errors,events/ext,events/union}.py`, `packages/config/{settings,feature_flags,limits,model_catalog.yaml}`
- **DB `__init__`**: `packages/db/models/__init__.py` (เพิ่ม `verification_run`, `policy_doc`, `cost_estimate`, `channel_config`, `external_identity`, `channel_message_log`)
- **Connectors/LLM/Agent/Security**: `packages/connectors/{registry,permissions,tool_factory,service}.py`, `packages/llm/{router,registry,usage_recorder,cost_calculator,proxy_auth}.py`, `packages/agent_core/{runtime,tool_dispatcher}.py`, `packages/security/{risk_classifier,untrusted_wrapper}.py`, `packages/platform/retention/pdpa.py`
- **Apps & Tooling**: `apps/api/app_factory.py`, `apps/worker/{main,runtime_factory}.py`, `apps/web/src/components/layout/Sidebar.tsx`, `apps/web/src/lib/event-reducer.ts`, `apps/web/src/i18n/config.ts`, `apps/web/src/i18n/check-keys.ts`, `.importlinter`, `pyproject.toml`, `.github/workflows/ci.yml`, `Makefile`, `evals/{runner.py,config.yaml}`, `docs/plan/{BATCHES.md,PROGRESS.md}`
