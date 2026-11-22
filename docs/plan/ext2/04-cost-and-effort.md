# 04 · Estimated Cost, Effort & Generation Strategy

> **Stage 1 Planning Deliverable (`B466`)** · ใช้ตารางน้ำหนักเฉลี่ยจาก Guide §12 คำนวณบน **`1,816` ไฟล์** จริงใน [manifest-ext2.json](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/manifest-ext2.json)

## 1. ประมาณการจำนวนไฟล์และบรรทัดต่อ Pack (`1,816` ไฟล์ / `~138,374` LOC)

| Layer | Pack | ไฟล์ทั้งหมด | `source` | `test` | `config_doc_asset` | Est. LOC (±30%) | รูปแบบการสร้างที่แนะนำ |
|---|---|---:|---:|---:|---:|---:|---|
| Plan | `E29` (`B466`) | 13 | 0 | 0 | 13 | 1,090 | เขียนตรงใน Stage 1 |
| A | `E30` Verify | 127 | 49 | 48 | 30 | 11,454 | Core เขียนตรง + 20 checkers จากต้นแบบเดียวกัน |
| A | `E37` Security Ext2 | 215 | 51 | 44 | 120 | 15,318 | Engines เขียนตรง + 120 attack YAMLs จาก schema กลาง |
| A | `E31` Eval Lab & Fakesites | 238 | 60 | 58 | 120 | 18,456 | Lab/Framework เขียนตรง + 40 fakesites จาก base app |
| A | `E39` Costplan | 54 | 25 | 19 | 10 | 4,584 | เขียนตรงทุกไฟล์ |
| B | `E32` Context Ext2 | 129 | 31 | 48 | 50 | 10,164 | Strategies เขียนตรง + 25 scenarios ด้วย synthetic builder |
| B | `E34` Browser Ext2 | 197 | 60 | 57 | 80 | 15,794 | Browser core เขียนตรง + 40 HTML/handler/scenarios คู่กัน |
| C | `E17` Connectors (30) | 162 | 71 | 51 | 40 | 15,546 | `spec_engine` เขียนตรง + **30 specs/fixtures/tests ผ่าน template generator** |
| C | `E28` LLM Providers (4) | 69 | 36 | 25 | 8 | 7,172 | Router cascade/cache เขียนตรง + 4 providers จาก profile template |
| C | `E25` Channels (4) | 89 | 41 | 44 | 4 | 8,926 | Gateway เขียนตรง + 4 channel adapters จาก base contract |
| C | `E38` Thai-First | 342 | 116 | 76 | 150 | 25,112 | `packages/thai` + 6 tools + `line_ext` เขียนตรง + 30 แบบฟอร์ม & 120 โจทย์ |
| C | `E27` th/en Docs & Templates | 113 | 7 | 6 | 100 | 6,750 | Helpers เขียนตรง + 36 docs/40 templates/12 examples |
| C | `E29` QA/Tests/CI (excl. B466) | 68 | 6 | 15 | 47 | 4,008 | Graders/suites/int/sec/CI ของ 12 packs ที่เลือก |
| **รวม** | **12 Packs** | **1,816** | **513** | **481** | **822** | **~138,374** | **รวม Base (`961`) + Ext1 (`1,449`) + Ext2 (`1,816`) = `4,226` ไฟล์** |

*(หมายเหตุ honest-scale: ตารางบนคำนวณจากค่าเฉลี่ยใน Guide §12 เท่านั้น เช่น Python source=120, Python test=90, YAML/JSON/HTML=45; ยอด LOC จริงวัดด้วย `scripts/loc_report.py` และ `scripts/loc_report_ext2.py` หลังเขียนโค้ด)*

## 2. ประมาณการรอบการทำงาน, การประหยัดโทเค็น และแรงตรวจของมนุษย์
- **ลำดับการรัน Swarm แบบประหยัด (ไม่สแปม agent เกินความจำเป็น)**:
  - ยึดกติกา: 1 coordinator + สูงสุด **2–3 workers ขนานตาม layer** ต่อคลื่น + 1 verifier ก่อน merge แต่ละ Layer
  - **Generator-first สำหรับกลุ่มซ้ำ (~55% ของไฟล์ Ext2)**: สร้าง helper/scaffolder ใน scratch หรือ `scripts/new_connector.py` สำหรับ `20` checkers, `40` fakesites, `40` browser patterns, `30` connectors, `30` แบบฟอร์มไทย, `120` attacks และ `120` Thai eval YAMLs เพื่อลดรอบ token และรับประกันความสม่ำเสมอของ schema แล้วให้ test harness จริงตรวจ 100%
- **จุดที่ต้องใช้มนุษย์รีวิว (Human-in-the-Loop Mandatory)**:
  1. SQL Guard & Connector Auth/Path Safety (`B131`)
  2. Taint Tracking, Sinks, Exfil Detectors & Safe Targets (`B611`, `B618`, `B624`)
  3. Channel Webhook Signatures, IDOR & Approval UI (`B239`, `B244`, `B248`)
  4. PromptPay EMVCo QR Spec & Thai Form Legal/Tax Disclaimers (`B635`, `B655`–`B660`)
  5. Cost Negotiation Stop-on-Over-Budget (`B673`, `B679`)
