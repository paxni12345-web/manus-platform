# 06 · Licensing, Fonts & External Provider Terms Policy

> **Stage 1 Planning Deliverable (`B466`)** · รองรับ `scripts/check_licenses_ext2.py` และกฎข้อที่ 24–25 (Guide §5)

## 1. นโยบายไลเซนส์ไลบรารีและฟอนต์สำหรับ 12 Packs ที่เลือก
- **หลักเกณฑ์ทั่วไป**: ใช้เฉพาะไลบรารี Python/TS ที่เป็น MIT / Apache-2.0 / BSD-2/3-Clause / ISC / MPL-2.0 หรือ SIL OFL 1.1 สำหรับฟอนต์เท่านั้น — ห้าม GPLv3 / AGPL-3.0 หรือ non-commercial assets เข้าสู่ runtime หลักโดยไม่แยก sandbox/process และไม่ผ่าน `scripts/check_licenses_ext2.py`
- **Thai NLP & PDF/Docgen (`E38`)**:
  - ไลบรารีตัดคำ/ภาษาไทย (เช่น `pythainlp` ใช้ Apache-2.0 และพจนานุกรมที่เปิดเผยไลเซนส์เข้ากันได้เท่านั้น) ต้องระบุชื่อและ license SPDX ชัดเจนก่อนเพิ่มเข้า `pyproject.toml`
  - ฟอนต์ไทย (`Noto Sans Thai`, `Sarabun`, `TH Sarabun New`) ใช้ SIL Open Font License 1.1 และตรวจไม่ให้มีฟอนต์เชิงพาณิชย์ติดลิขสิทธิ์
- **Playwright / Browser Patterns & Fakesites (`E31`, `E34`)**:
  - เว็บจำลอง 40 แห่งใช้เฉพาะ HTML/CSS/JS สังเคราะห์และรูปภาพ SVG/placeholder ที่สร้างเอง ห้าม copy assets หรือเครื่องหมายการค้าจากเว็บจริง (Rule #19)

## 2. ข้อกำหนดและขอบเขตผู้ให้บริการภายนอก (Rule #25)
| หมวด | รายการที่ใช้งานจริงใน Ext2 | ข้อบังคับก่อนเขียนโค้ด & เปิดใช้งาน |
|---|---|---|
| **LLM Providers (`E28`)** | `groq`, `fireworks`, `freemodel_gateway`, `openrouter` (+ base `anthropic`, `gemini`) | ตรวจเอกสาร API, Rate Limit, Zero-Retention policy, Data Usage ToS และราคาจากแหล่งทางการล่าสุดตอนเขียน `B263`; ห้ามฝัง API key ในโค้ด/เทสต์; รองรับ free-tier circuit breaker |
| **Chat Channels (`E25`)** | `web_widget`, `line_oa`, `telegram`, `discord` (+ `E38 line_ext`) | ตรวจ webhook signature header/algorithm (HMAC/Ed25519), payload size limits, rate limit, LIFF ID token verification และ group policy ตามเอกสารทางการล่าสุดตอนเขียน `B248`/`B649` |
| **Spec Connectors (`E17`)** | 30 connectors (`stripe` read-only `mode=ro`; `shopee`, `lazada`, `flowaccount`, `peak_accounting`, `omise`, `two_c_two_p` ฯลฯ) | ขอ OAuth scopes ระดับ read-only ขั้นต่ำก่อนเสมอ; ทุก tool เขียน/ส่ง/จ่ายเงินต้องผ่าน approval; fixture `recorded.json` ต้อง sanitize 100% ปราศจากข้อมูลลูกค้า/token จริง |

## 3. ข้อห้ามเชิงวิชาชีพและกฎหมาย (Rule #24)
- **Thai Forms (`packages/thai/forms/*`)**: ทุกแม่แบบ 30 แบบและ `thai_form_render` **ต้องแสดงข้อความจำกัดความรับผิด** (`disclaimer.py`: *"เป็นเครื่องมือช่วยเตรียมเอกสาร ไม่ใช่คำปรึกษากฎหมายหรือภาษี"*) เสมอ ห้ามลงนามอิเล็กทรอนิกส์ ยื่นแบบกรมสรรพากร หรือส่งข้อมูลแทนผู้ใช้
- **PromptPay EMVCo QR (`packages/thai/payments/promptpay_qr.py`)**: สร้างเฉพาะ QR payload + CRC16 จากเลขที่ผู้ใช้ระบุ และแสดงยอดเงิน+เลขปลายทางให้ผู้ใช้ตรวจยืนยันเองเท่านั้น ห้ามเชื่อมต่อ API โอนเงิน/ตัดบัญชี

## 4. หมายเหตุส่วนที่เลื่อนไว้ (GUI Apps / Voice / MLOps)
- ข้อกำหนดไลเซนส์เชิงพาณิชย์ของซอฟต์แวร์เดสก์ท็อปในอิมเมจ `E20` (LibreOffice/Android SDK), การโคลนเสียง/TTS (`E26`) และการใช้ข้อมูลเทรน/teacher model (`E22`) ยังไม่อยู่ใน scope รอบนี้ หากเปิดทำภายหลังต้องกำหนดนโยบายเฉพาะ pack ก่อนเริ่ม
