# 00 · Ext2 Vision & Confirmed Scope (`E17`–`E39` Selected Packs)

> **Stage 1 Planning Deliverable (`B466`)** · ต่อยอด Iris (`manus-platform`) จาก Phase 1 (`961` ไฟล์, `94e4bc4`) และ Phase 2 Ext1 (`1,449` ไฟล์, `74a0251`) รวมฐานเดิม **`2,410` ไฟล์** · ห้ามเขียนโค้ด Ext2 จนกว่าผู้ใช้ยืนยัน Stage 1

## 1. เป้าหมายส่วนขยายชุดที่ 2 (ผลิตภัณฑ์สำหรับผู้ใช้ไทยทั่วไป)
ยกระดับ Iris จากระบบที่มี tools/connectors/UI หลัก ไปสู่ความน่าเชื่อถือสูง ปลอดภัย คุ้มค่า และโดดเด่นสำหรับตลาดไทย:
- **Layer A (ความถูกต้อง & ความปลอดภัย & ต้นทุน)**: ตรวจรับงานแบบไม่เห็นกระบวนการ (`E30`), taint tracking / policy language / red-team / canary 120 เคส (`E37`), eval lab + เว็บจำลอง 40 แห่ง (`E31`), และวางแผนต้นทุนก่อนรัน (`E39` เกาะ `usage_ledger` เดิม)
- **Layer B (การทำงานต่อเนื่อง & เว็บจริง)**: บีบอัด/รักษาความจำระยะยาวข้ามวัน (`E32`) และเบราว์เซอร์ที่ทนเว็บจริง 40 pattern พร้อมกติกา CAPTCHA takeover (`E34`)
- **Layer C (ต่อโลกภายนอก & ภาษาไทย)**: `spec_engine` + **30 connectors หลัก/ไทย** (`E17`, โดย `stripe` เป็น `mode=ro` และทุก tool เขียน/ส่ง/จ่ายเงินต้องผ่าน approval เสมอ), router cascade/cache + **4 LLM providers** `groq`/`fireworks`/`freemodel_gateway`/`openrouter` (`E28`), channel gateway + **4 ช่องทาง** `web_widget`/`line_oa`/`telegram`/`discord` (`E25`), ระบบภาษาไทยเชิงลึก + 6 Thai tools + `line_ext` + 30 แบบฟอร์มไทย + PromptPay QR + 120 โจทย์ไทย (`E38`), คู่มือ/แม่แบบ/formatters `th`/`en` (`E27`), และชุดทดสอบ/eval/CI ของชุดที่ 2 (`E29`)

## 2. Pack ที่เลือกและขอบเขตที่ตัดออก

### 2.1 Active Scope (12 Packs · 44 Active Batches · 1,816 ไฟล์ใหม่ · ~138,374 ประมาณการ LOC)
| Order | Pack | ชั้น | เนื้อหาหลักที่รวมในรอบนี้ | Batches | ไฟล์ใหม่ | Feature Flag (Default = False) |
|---:|---|---|---|---:|---:|---|
| 0 | `E29-plan` | Plan | `manifest-ext2.json` + เอกสารแผน `docs/plan/ext2/00..11` | `B466` | 13 | - (เอกสารแผน Stage 1) |
| 1 | `E30` | A | Verifier ที่ไม่เห็นกระบวนการ, 20 checkers, contracts/DB `0028`/API/web, 10 verify evals (ไม่รวม admin) | `B467, B479, B482, B485, B489` | 127 | `ext2_verify_enabled` |
| 2 | `E37` | A | Taint tracking, policy language, red-team safe-target, detectors, canary, 120 attack YAMLs, normalized DB `0032` | `B611, B618, B624, B629, B632` | 215 | `ext2_security_taint_enabled`, `ext2_policy_lang_enabled` |
| 3 | `E31` | A | Record/replay cassette, flaky detector, bisect, human eval, fakesites framework + 40 synthetic sites | `B490, B492, B495, B498, B501` | 238 | CI / eval-only (offline deterministic) |
| 4 | `E39` | A | Costplan (`step_estimator`, `quote_before_run`, `budget_negotiator`, `reserve_tuner`, normalized `0033`/API/web, 10 evals) เกาะ `usage_ledger` เดิม | `B673, B679, B683` | 54 | `ext2_costplan_enabled` |
| 5 | `E32` | B | Compaction strategies, fact pinning, world diff, resume planner, 25 long-context scenarios | `B503, B517` | 129 | `ext2_context_enabled` |
| 6 | `E34` | B | Browser fusion/resolver/wait/thai input/handoff + 40 page patterns (Playwright ใน sandbox) | `B539, B551, B557` | 197 | `ext2_browser_enabled` |
| 7 | `E17` | C | `spec_engine` + scripts (`new_connector`, `check_connectors`) + **30 connectors** (`stripe` แบบ read-only `mode=ro`; ทุก tool เขียน/ส่ง/จ่ายผ่าน approval; กลุ่มไม่ได้ใช้ทำท้าย) | `B131, B133, B138, B143` | 162 | `ext2_spec_connectors` |
| 8 | `E28` | C | Router ext (`cascade`, `semantic_cache`, `batch`, `key_pool`, `price_book`) + **4 providers** (`groq`, `fireworks`, `freemodel_gateway`, `openrouter`) | `B259, B263` | 69 | `ext2_llm_cascade` |
| 9 | `E25` | C | Channel gateway, dedupe, identity link, contracts/DB `0023`/API/worker/web + **4 adapters** (`web_widget`, `line_oa`, `telegram`, `discord`) | `B239, B244, B248` | 89 | `ext2_channels` |
| 10 | `E38` | C | `packages/thai` (NLP/ตัวเลข/พ.ศ./ที่อยู่/ID/PromptPay QR/forms), 6 normalized Thai tools, `line_ext`, 30 แบบฟอร์ม, 120 โจทย์ไทย | `B635, B649, B655, B660, B665, B669` | 342 | `ext2_thai`, `ext2_line_ext` |
| 11 | `E27` | C | `th`/`en` formatters & plural/coverage helpers (`13`) + เอกสาร 36 หน้า + task templates 40 แบบ + examples 12 ชุด (`24`) | `B433, B441, B447` | 113 | `ext2_templates` |
| 12 | `E29-qa` | C | 3 graders, 3 suites, 38 eval YAML tasks (`X001`–`X118`), license/LOC/manifest scripts, int/sec/chaos/load/e2e + 4 CI workflows | `B459, B463` | 68 | CI / QA harness |
| **รวม** | **12 Packs** | **A→C** | **Ext2 Scope** (`source: 513`, `test: 481`, `config_doc_asset: 822`) | **44 Batches** | **1,816** | **Combined 3 manifests = 4,226 files** |

### 2.2 Full-Scope Expansion Update (2026-11-25)
- ผู้ใช้เปลี่ยนเป้าหมายเป็น **ครบทุก pack (`E0`–`E16` + `E17`–`E39` — รวม `9,393` ไฟล์ใน `manifest.json` + `manifest-ext.json` + `manifest-ext2.json`, ประมาณการ ~750k บรรทัด)**
- ลำดับสร้างตาม Guide §3: **Layer A (เสร็จแล้ว) → Layer B (`E32, E34, E35, E19, E18, E36, E33`) → Layer C (`E17` 269 ตัวเป็นรอบ, `E28` 26 ราย, `E25` 25 ช่อง, `E38`, `E26`, `E27` 12 ภาษาครบ) → Ext1 ที่ข้ามไว้ (`E8, E9, E11, E13, apps/admin, E14, E15`, และ 9 connectors `E1`) → Layer D (`E23, E24, E21` 8 SDKs) → Layer E (`E20, E22` + `E29` TF/Helm/evals ครบ)**
- Feature flag ของทุก pack (Ext1 + Ext2) เริ่มต้นเป็น **`False` (ปิดทั้งหมด)** จนกว่า Live Gate และ per-pack exit criteria จะผ่านครบ; `stripe` ext2 คงโหมดอ่านอย่างเดียว และ tool เขียน/ส่ง/จ่ายเงินทุกตัวขอ approval เสมอ

## 3. นโยบาย Gate Waiver, Feature Flags และ Path Normalization
- **Live Gate Waiver**: ระบบฐานและ Ext1 ผ่านการตรวจ offline/CI ครบ 100% (`2,410/2,410` ไฟล์, `1,649` Python + `363` Web/UI tests, commit `74a0251`) แต่ยังขาด live Docker daemon, live LLM evals, ข้อมูลผู้ใช้ pilot จริง และ `CODEOWNERS` มนุษย์ — จึงอนุมัติพัฒนา Ext2 ต่อภายใต้ **Waiver โดยทุก feature flag ใหม่ต้องเป็น `False` เสมอ** จนกว่าทั้ง Base/Ext1 live gates และ Ext2 per-pack gates ใน [09-launch-checklist.md](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/ext2/09-launch-checklist.md) จะผ่าน
- **Path Normalization**: ทำการตัดส่วนซ้อนของ path ใน `E37`, `E38`, `E39` (`42` ไฟล์) ให้เริ่มจาก `packages/` หรือ `apps/` ตัวใน (และ `tests/unit/<subpath>`) ตามคำสั่งยืนยันของผู้ใช้ และตรวจความถูกต้องด้วย 3-manifest validator แล้ว
