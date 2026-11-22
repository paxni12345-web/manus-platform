# 08 · Support, Operations & Human Responsibility Matrix

> **Stage 1 Planning Deliverable (`B466`)** · อ้างอิง Guide §2, §7–§8 และกฎ CODEOWNERS ก่อนเปิด Feature Flags

## 1. หน้าที่ที่ต้องมีมนุษย์รับผิดชอบ (Human Ownership Mandatory)
เนื่องจาก `CODEOWNERS` และทีมผู้ดูแลระบบยังเป็นเงื่อนไขที่อยู่ใน **Live Gate Waiver** ของ Stage 1 ก่อนจะเปลี่ยน feature flag ตัวใดจาก `False` เป็น `True` ใน production จะต้องกำหนดผู้รับผิดชอบที่เป็นมนุษย์ในส่วนต่อไปนี้:
1. **Security & Taint Policy (`E37`, `E17/sql_guard`)**: รีวิวทุกการเปลี่ยนแปลงใน `packages/security/ext2/*`, `packages/connectors/spec_engine/sql_guard.py`, `request_builder.py`, `risk_policy.py` และผลการรัน `evals/security/attacks/*`
2. **Cost Planning & Quotas (`E39`, `E28`)**: ตรวจทาน `packages/config/model_catalog.yaml`, `packages/llm/cost/price_book.py`, `packages/billing/costplan/*` และเกณฑ์หยุดเมื่อเกินงบ
3. **Public Webhooks & LINE/Channels (`E25`, `E38/line_ext`)**: ตรวจการยืนยันลายเซ็น webhook (`signature.py`), IDOR isolation (`identity_linking.py`), และ Broadcast quota/approval
4. **Thai Forms & PromptPay (`E38`)**: ตรวจความสอดคล้องของแม่แบบเอกสาร 30 แบบและข้อความจำกัดความรับผิดก่อนแนะนำใช้งานจริง

## 2. แนวทางปฏิบัติการและ Runbooks (`E27` Scoped Runbooks + Ext1 Runbooks)
คู่มือแก้ปัญหาเฉพาะหน้าที่รวมอยู่ในแผนรอบนี้ (`docs-site/docs/ext2/`):
- **Webhook ล้มเหลว / replay / overload (`runbooks/channel-webhook-failures.md`)**: วิธีตรวจ `channel_message_log`, ตรวจลายเซ็น HMAC, เปิด/ปิด flag รายช่องทาง (`ext2_channels_enabled`) และ clear dead-letter queue ใน `channel_worker`
- **LLM Provider ล่ม (`runbooks/llm-provider-outage.md`)**: วิธีตรวจสอบ circuit breaker ของ `groq` / `fireworks` / `freemodel_gateway`, สลับ traffic ไป `openrouter` หรือ base Anthropic/Gemini และปิด semantic cache ชั่วคราวถ้าพบความผิดปกติ
- **Connector API เปลี่ยนแปลง (`runbooks/connector-api-change.md`)**: วิธีทำเครื่องหมาย `deprecation.py` ป้องกัน UI แนะนำ connector ที่มีปัญหา, รัน `fixture_runner.py` และอัปเดต `spec.yaml` จากเอกสาร API ล่าสุด

## 3. การถอยฉุกเฉิน (Zero-Downtime Kill Switch & Rollback)
- **Feature Flags Per-Pack**: ปิด `ext2_*_enabled` ใน runtime settings / DB flags ได้ทันทีโดยไม่ต้อง redeploy API/Worker/Web
- **Alembic Downgrade**: ทุก migration (`0028`, `0032`, `0033`, `0023`) มีฟังก์ชัน `downgrade()` ที่ทดสอบบนข้อมูลจำลองแล้ว เพื่อถอย schema กลับถึง `0020` ได้อย่างปลอดภัย
- **Artifact / Cache Retention Cleanup**: ใช้ worker/CLI ล้าง `profile_cache` และ `semantic_cache` แยก namespace หากพบข้อมูลผิดพลาด
