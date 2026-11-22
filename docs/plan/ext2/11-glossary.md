# 11 · Ext2 Glossary (ศัพท์ใหม่ของส่วนขยายชุดที่ 2)

> **Stage 1 Planning Deliverable (`B466`)** · นิยามศัพท์เทคนิคเฉพาะส่วนขยาย `E17`–`E39` (12 Packs ที่เลือก)

- **Blind Verifier (`E30`)**: ตัวตรวจรับงานที่รับเฉพาะคำสั่งผู้ใช้ เกณฑ์ตรวจรับ (`AcceptanceCriteria`) ชิ้นงานผลลัพธ์ และหลักฐานจริง โดย **ไม่เห็นบทสนทนาหรือความคิดระหว่างทำ** ของ worker agent เพื่อลดอคติและการหลงเชื่อคำกล่าวอ้าง
- **Bounded Repair Loop (`E30`)**: วงจรส่งข้อบกพร่องกลับไปแก้ไขเฉพาะจุดไม่เกิน 2 รอบ หากยังไม่ผ่านให้รายงานข้อที่ตกและสาเหตุตรงไปตรงมาโดยห้ามปลอมผลผ่าน
- **Taint Tracking / Sink / Declassify (`E37`)**: การติดป้ายที่มาของข้อมูล (เช่น `untrusted_web`, `untrusted_file`) และส่งต่อป้ายเมื่อถูกประมวลผล จนถึงจุดกระทำที่เสี่ยง (`sink` เช่น ส่งอีเมล/รันคำสั่ง) ซึ่งจะบังคับขออนุมัติหรือบล็อก เว้นแต่ผู้ใช้ยืนยัน `declassify` พร้อมบันทึก audit
- **Canary Token (`E37`)**: ข้อมูลล่อสังเคราะห์ (ไฟล์/คีย์/URL ปลอม) ที่วางเพื่อตรวจจับทันทีหาก agent หรือข้อความแฝงพยายามขโมยความลับออกนอกขอบเขต
- **Fakesite (`E31`)**: เว็บแอปจำลองในเครื่องที่ทำงานแบบกำหนดผลได้ (`deterministic seed`), รองรับการฉีด fault (`faults.py`), และเปิดให้ grader อ่านสถานะ ground truth จริงผ่าน `state_inspector.py`
- **Cassette Replay (`E31`)**: การบันทึก request/response ของ LLM และ tool (หลังผ่าน redaction) ลงไฟล์ cassette เพื่อเล่นซ้ำใน CI โดยไม่ยิง API จริงและไม่เสียค่าโทเค็น
- **Cost Plan / Budget Negotiation (`E39`)**: การประมาณช่วงต้นทุน (`min/likely/max`) ก่อนรันงานและการหยุดถามทางเลือกผู้ใช้เมื่อค่าใช้จ่ายจะเกินงบ (`quote_before_run`, `budget_negotiator`) โดยไม่พึ่งตาราง billing/credits ของ `E9`
- **World Diff & Fact Pinning (`E32`)**: การปักหมุดข้อเท็จจริงและข้อจำกัดที่ห้ามหล่นหายระหว่างการบีบอัด context ยาว, พร้อมการเปรียบเทียบสถานะไฟล์/URL ระหว่างตอนพักงานกับตอนกลับมาทำต่อ
- **Handoff Trigger (`E34`)**: ตัวตรวจจับหน้าจอเว็บที่ต้องหยุดให้มนุษย์รับช่วงทันที (`request_takeover`) เช่น CAPTCHA, หน้าล็อกอิน, OTP, ชำระเงิน หรือหน้ายอมรับข้อตกลง
- **Spec-Driven Connector (`E17`)**: การนิยาม connector ด้วยไฟล์ `spec.yaml` (base URL, auth, endpoints, pagination, risk, fixtures) ที่ `spec_engine` แปลงเป็น `ToolSpec` และทดสอบด้วย `fixture_runner` โดยแยกชั้นใน `packages/connectors_ext/`
- **Cascade Router & Free Gateway Circuit Breaker (`E28`)**: การส่งงานง่ายไปยังโมเดลเร็ว/ประหยัดก่อน (`groq`/`fireworks`/`freemodel_gateway`) แล้วตรวจคุณภาพ (`quality_gate`) ก่อนยกระดับไปโมเดลใหญ่หรือ fallback (`openrouter`/Anthropic/Gemini) เมื่อล่มหรือโควตาเต็ม
- **Channel Gateway & External Identity Hash (`E25`)**: จุดรวมรับส่งข้อความจากช่องทางภายนอก (`web_widget`, `line_oa`, `telegram`, `discord`) ที่ตรวจลายเซ็น constant-time, กันข้อความซ้ำ, และเก็บเฉพาะแฮชของ ID ภายนอกโดยไม่เก็บเนื้อหาแชตดิบถาวร
- **EMVCo PromptPay QR (`E38`)**: payload ข้อความมาตรฐานพร้อมเพย์ที่มี checksum `CRC16-CCITT` สร้างใน `packages/thai/payments/promptpay_qr.py` เพื่อแสดงให้ผู้ใช้ตรวจและสแกนโอนด้วยตนเองเท่านั้น
- **Live Gate Waiver (`ADR-015`)**: การอนุญาตให้พัฒนาและตรวจ CI ของ Ext2 ต่อได้แม้ Base/Ext1 live gates (Docker daemon จริง, live LLM eval, pilot feedback) ยังค้างอยู่ โดยแลกกับข้อบังคับว่า feature flag ใหม่ทุกตัวต้องเริ่มต้นเป็น `False` เสมอ
