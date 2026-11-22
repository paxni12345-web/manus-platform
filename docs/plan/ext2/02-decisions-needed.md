# 02 · Stage 1 Decisions Record & Open Confirmation Items

> **Stage 1 Planning Deliverable (`B466`)** · บันทึกคำตอบทั้ง 6 ข้อตาม Guide §9 และรายการเฉพาะที่ต้องให้ผู้ใช้ยืนยันขั้นสุดท้ายก่อนเริ่มเขียนโค้ด `B467` (`E30`)

## 1. สรุปการตัดสินใจจากคำถาม Stage 1 (6 ข้อ)
| # | หัวข้อ (Guide §9) | คำตอบที่ผู้ใช้ยืนยัน | ผลต่อแผนและการตัดขอบเขต |
|---:|---|---|---|
| 1 | เป้าหมายผลิตภัณฑ์ & ชุด Pack | **ผู้ใช้ไทยทั่วไป (ไม่ขายองค์กร)** — ทำ `E30, E37, E29(tests), E31, E39, E32, E34, E38, E28, E25(4 ช่อง), E17(<=30), E27(th/en)` | ตัด `E23` Enterprise, `E24` Marketplace/Partners/E9 billing และ `apps/admin/*`; `E39` เกาะ `usage_ledger` เดิม |
| 2 | ช่องทางแชต (`E25`) | **4 ช่อง (`web_widget`, `line_oa`, `telegram`, `discord` แทน `slack`)** คู่กับ `E38 line_ext` (Confirmed) | ใส่ gateway + 4 adapters (`web_widget`, `line_oa`, `telegram`, `discord`) ใน `B248` และคง `E38 line_ext` |
| 3 | Spec Connectors (`E17`) | **ยืนยัน 30 ตัวตามที่เสนอ** โดยให้ **`stripe` เป็น read-only (`mode=ro`)** และทุก tool เขียน/ส่ง/จ่ายเงินต้องผ่าน approval เสมอ; ตัวที่ไม่ได้ใช้ทำลำดับท้าย (Confirmed) | `B133` (ไทย/บัญชี/จ่าย) → `B138` (Productivity) → `B143` (Global/CRM/DB/Dev ลำดับท้าย; `stripe` read-only) |
| 4 | LLM Providers (`E28`) | **`groq`, `fireworks`, `freemodel_gateway`** เป็นหลัก + **`openrouter`** สำรอง (คง Anthropic/Gemini เดิม) | ใส่ router ext (`cascade`, `cache`, `key_pool`, `price_book`) + **4 providers** เท่านั้น (`B259`, `B263`) |
| 5 | `E20` (GUI) & `E22` (MLOps) | **เลื่อนทั้งคู่** | ลดความเสี่ยงด้าน OS sandbox takeover / RL data consent และลดไฟล์ลง ~587 ไฟล์ |
| 6 | `E21` (SDK) & `E27` (i18n/Docs) | ข้าม `E21` (8 SDK); ยืนยัน `E27` **`113` ไฟล์ (`th`/`en` + 36 docs + 40 templates + 12 examples)** (Confirmed) | คง `th`/`en` (`13` helper/doc files) + docs 36 หน้า + task templates 40 แบบ + examples 12 ชุด (`113` ไฟล์) |

## 2. ข้อตัดสินใจเชิงเทคนิคเพิ่มเติม (ยืนยันแล้ว)
- **Nested Path Normalization**: ตัด prefix `packages/<mod>/.../` หน้า `(packages|apps)/...` ออกให้เริ่มที่ราก และแมป unit test ที่ซ้อนไปที่ `tests/unit/<หลัง packages|apps>` (`42` ไฟล์ใน `E37`, `E38`, `E39`) → บันทึกเป็น `ADR-016`
- **Live Gate Waiver + Default-OFF Flags**: อนุมัติเริ่มสร้าง Stage 2 หลังยืนยัน โดย feature flag ใหม่ทุกตัวเริ่มต้น `False` เสมอ → บันทึกเป็น `ADR-015`

---

## 3. รายชื่อ Connectors ทั้ง 30 ตัวที่เสนอให้ยืนยัน (`E17` · 120 ไฟล์)

| กลุ่ม | IDs (รหัสตาม MANIFEST ตอน 1/8) | Auth / Mode | เหตุผลสำหรับผู้ใช้ไทยทั่วไป |
|---|---|---|---|
| **Thai Commerce, Pay & Public Data (10)** · `B133` | `shopee`, `lazada`, `flowaccount`, `peak_accounting`, `omise`, `two_c_two_p`, `thaibulksms`, `data_go_th`, `bot_thailand`, `tmd_thailand` | oauth2 / api_key (`ro`/`rw`/`send`) | ร้านค้า Shopee/Lazada, บัญชีไทย PEAK/FlowAccount, รับจ่าย Omise/2C2P, SMS ไทย, ข้อมูลรัฐ/ธปท./กรมอุตุฯ |
| **Productivity, Design & Content (10)** · `B138` | `google_forms`, `google_tasks`, `trello`, `asana`, `clickup`, `zoom`, `canva`, `figma`, `wordpress`, `wikipedia` | oauth2 / none (`ro`/`rw`) | งานทั่วไป, จัดการงาน, ประชุม Zoom, ออกแบบ Canva/Figma, บทความ WordPress, ค้นข้อมูล Wikipedia |
| **Global Commerce, Analytics, CRM, DB & Dev (10 · ทำลำดับท้าย)** · `B143` | `shopify`, `stripe` (`mode=ro`), `facebook_pages`, `youtube`, `google_analytics`, `hubspot`, `salesforce`, `postgres`, `bigquery`, `gitlab` | oauth2 / api_key (`ro`/`rw`/`db`; `stripe` read-only, tool เขียนผ่าน approval) | เว็บร้านค้า, โซเชียลไทยหลัก (FB/YT), วิเคราะห์ GA4, CRM ยอดนิยม, DB read-only (`sql_guard`), repo GitLab |

---

## 4. สถานะการยืนยันขั้นสุดท้าย (Confirmed — เริ่ม `B467` `E30` แล้ว)
- **(ก) 30 Connectors (`E17`)**: ยืนยันชุด 30 ตัว (โดย `stripe` เป็น `mode=ro` read-only และทุก tool เขียน/ส่ง/จ่ายเงินต้องผ่าน approval เสมอ; กลุ่มไม่ได้ใช้ทำลำดับท้าย `B143`)
- **(ข) ช่องทางแชต (`E25`)**: ยืนยัน **4 ช่อง** (`web_widget`, `line_oa`, `telegram`, `discord` แทน `slack`) คู่กับ `E38 line_ext`
- **(ค) `E27` & เริ่มพัฒนา**: ยืนยันขอบเขต `E27` (`113` ไฟล์) และเริ่มเขียนโค้ด `B467` (`E30`) โดย feature flags ทุกตัวเริ่มต้นเป็น `False`
