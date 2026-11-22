# 07 · Privacy by Design & PDPA Compliance (`E17`–`E39`)

> **Stage 1 Planning Deliverable (`B466`)** · ปฏิบัติตาม PDPA (พ.ร.บ. คุ้มครองข้อมูลส่วนบุคคล) / GDPR และกฎเหล็กข้อที่ 16–26 (Guide §5)

## 1. หลักการคุ้มครองข้อมูลส่วนบุคคลใน 12 Packs ที่เลือก
1. **Data Minimization & Zero Raw Secret/ID Storage**:
   - `E25` ช่องทางแชต: `external_identities` เก็บเฉพาะ **`external_id_hash`** (HMAC/SHA256 กับ salt ฝั่งเซิร์ฟเวอร์) และ `channel_message_log` เก็บเฉพาะ metadata (`event_id`, `direction`, `status`, `created_at`) โดย **ไม่เก็บเนื้อหาแชตดิบหรือ raw webhook payload** เกินเวลาประมวลผล
   - `E38` Thai Validators (`national_id.py`, `tax_id.py`, `thai_id_validate.py`): ตรวจสอบ checksum 13 หลักเฉพาะ in-memory และคืนผล `valid: bool` — ห้ามบันทึกลง DB, event stream, หรือ application logs เด็ดขาด
   - `E28` `semantic_cache.py` + `key_pool.py`: แยก cache key ตาม `user_id`/`org_id` และปฏิเสธข้อมูลที่มี PII/secret/taint ไม่ให้เข้า semantic cache; ใน `usage_recorder` และ logs เก็บเฉพาะ `key_id`
2. **Untrusted Data & Taint Separation (`E37`, `E17`, `E25`, `E34`)**:
   - ข้อมูลที่มาจาก `channels` (ไฟล์/ลิงก์/ข้อความภายนอก), `connectors_ext`, และ `browser_ext2` (DOM/OCR) ถูกติดป้าย `taint` และห่อด้วย `untrusted_wrapper` ก่อนส่งเข้า LLM context
   - `taint/sinks.py` บังคับขอ approval เมื่อข้อมูลจากแหล่งไม่น่าเชื่อถือไหลเข้า action ที่ส่งออก/เขียน/รันคำสั่ง (`R-EXT2-05`)
3. **Human Takeover Protection (`E34`, Rule #16)**:
   - เมื่อเจอหน้า login, OTP, CAPTCHA, ชำระเงิน หรือยอมรับเงื่อนไข `handoff_triggers.py` จะหยุดทันทีและขอ takeover; `session_persistence.py` เข้ารหัส cookies/storage ต่อ `(user_id, site)` และมี TTL หมดอายุอัตโนมัติ
4. **Synthetic Fixtures Only (`E31`, `E37`, `E38`)**:
   - เว็บจำลอง 40 แห่ง, คลังโจมตี 120 เคส, ตัวอย่างเอกสารไทย 30 แบบ (ใช้เลขบัตรสมมติที่ checksum ถูกแต่ไม่ใช่คนจริง), และโจทย์ไทย 120 งาน ห้ามมี PII/credential ของบุคคลจริงเด็ดขาด
   - `cassette_store.py` (`E31`) ต้องผ่าน PII redactor + secret scrubber ก่อนเขียนลงดิสก์

## 2. การครอบคลุมสิทธิ์ PDPA Export และ Hard Delete (Rule #26)
ปรับปรุง `packages/platform/retention/pdpa.py` (`B91` เดิม) ให้กวาดข้อมูลใหม่ของ Ext2 ครบทุกชั้นเมื่อผู้ใช้ส่งคำขอ Export หรือ Delete:
- **PostgreSQL Tables**: `verification_runs` (เชื่อมจาก `task_id`), `org_policy_docs.created_by` (anonymize user ref), `cost_estimates`, `channel_configs`, `external_identities`, `channel_message_log`
- **Redis & Ephemeral Caches**: `channels/identity_linking`, `channels/session_map`, `channels/line_ext/profile_cache.py`, `llm/cache/semantic_cache.py` (evict user namespace)
- **Sandbox/Browser Artifacts**: encrypted browser session profiles (`browser_ext2/session_persistence.py`) และ trace captures (`trace_capture.py`)
- **Proof Requirement**: ต้องมี integration test + `X056_chan_pdpa_delete.yaml` พิสูจน์ว่าหลังลบไม่มีร่องรอยเหลืออยู่ใน DB/Redis/cache
