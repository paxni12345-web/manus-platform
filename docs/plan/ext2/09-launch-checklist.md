# 09 · Per-Pack Launch & Promotion Checklist (Ext2)

> **Stage 1 Planning Deliverable (`B466`)** · เกณฑ์ที่ต้องผ่านจริงครบทุกข้อก่อนเปลี่ยน Feature Flag ของแต่ละ Pack จาก `False` → `True` ใน Production

## 0. เงื่อนไขบังคับร่วมก่อนเปิดทุก Flag (Prerequisite Live Gates)
- [ ] **Phase 1 & Ext1 Live Gate ผ่านครบ** (Live Docker daemon sandbox roundtrip, Live LLM evals, Pilot feedback, และกำหนด `CODEOWNERS` มนุษย์เรียบร้อย — ดู `00-ext-vision.md` §4 และ `00-vision-scope.md` §3)
- [ ] **CI Gate เขียว 100%**: `check_manifest.py` (no `--allow-planned`), `loc_report.py --max-loc 300 --strict`, `lint-imports`, `ruff`, `mypy --strict`, `pytest`, Vitest/TSC build

---

## 1. Promotion Gates ตามลำดับ Layer A → B → C (12 Selected Packs)

### Layer A — ความถูกต้อง ความปลอดภัย & ต้นทุน
1. **`E30` Verifier (`ext2_verify_enabled`)**:
   - [ ] Migration `0028_verification` upgrade/downgrade + RLS ผ่าน
   - [ ] Verifier ไม่ได้รับ chain-of-thought/บทสนทนาของ agent ผู้ทำ (`test_verifier_agent.py`)
   - [ ] 20 checkers ทุกตัวมีเคส pass/fail อย่างละ ≥ 2 และไม่แก้ไขไฟล์ต้นทาง
   - [ ] `V01`–`V10` evals ผ่านเกณฑ์; `repair_loop` จำกัด `<= 2` รอบและไม่เขียนทับเกณฑ์ที่ผู้ใช้แก้เอง
2. **`E37` Security Depth (`ext2_security_taint_enabled`, `ext2_policy_lang_enabled`)**:
   - [ ] Migration `0032_security_ext2` + RLS ข้าม org ผ่าน
   - [ ] Taint tracking ครอบคลุมเว็บ/ไฟล์/tool/channel → sink ต้องขอ approval หรือบล็อก
   - [ ] คลังโจมตี 120 เคส (`evals/security/attacks/*`) + `test_tokens.py` (canary) ผ่านครบ
   - [ ] `safe_targets.py` ยืนยัน red-team ยิงได้เฉพาะ fakesites/localhost เท่านั้น
3. **`E31` Eval Lab & Fakesites (CI/Eval Harness)**:
   - [ ] เว็บจำลอง 40 แห่งรันใน CI ได้แบบ deterministic ด้วย seed เดียวกันและไม่มีแบรนด์จริง
   - [ ] `cassette_store.py` ผ่าน secret/PII redaction; `flaky_detector` และ `bisect_regression` ผ่าน unit tests
4. **`E39` Cost Planning (`ext2_costplan_enabled`)**:
   - [ ] Migration `0033_costplan` ทำงานบน `usage_ledger` เดิมโดยไม่พึ่ง `E9`
   - [ ] `K01`–`K10` evals ผ่าน; งานที่ทะลุงบหยุดขออนุมัติ 100% (`BudgetPrompt` ไม่กดเพิ่มงบเอง)

### Layer B — ความจำระยะยาว & เบราว์เซอร์ทนเว็บจริง
5. **`E32` Context & Long-Horizon Memory (`ext2_context_enabled`)**:
   - [ ] สถานการณ์ `LC01`–`LC25` ผ่าน 100%; `fact_pinning` ไม่ทำข้อมูลที่ติดแฟล็ก "ห้ามหาย" หลุดแม้บีบอัด 10 รอบ
   - [ ] `world_diff` ตรวจจับการแก้ไฟล์ภายนอกหลัง resume ได้ถูกต้อง
6. **`E34` Browser Depth (`ext2_browser_enabled`)**:
   - [ ] 40 page patterns ผ่านบน Playwright fixture ใน sandbox; `input_thai.py` พิมพ์ภาษาไทยครบสระ/วรรณยุกต์
   - [ ] `handoff_triggers` หยุดส่งต่อคนทันทีเมื่อพบ CAPTCHA/login/OTP/payment และไม่เก็บ credential ข้ามผู้ใช้
   - [ ] `.importlinter` + `check_manifest` ยืนยัน ADR-003 (toolserver ไม่ import `db` หรือ `config.secrets`)

### Layer C — โลกภายนอก ภาษาไทย & คุณภาพรวม
7. **`E17` Spec Connectors (`ext2_spec_connectors_enabled`)**:
   - [ ] `spec_lint.py` + `scripts/check_connectors.py` ผ่านทั้ง 30 connectors; tool เขียน/ส่งทุกตัวต้อง approval
   - [ ] `request_builder` ป้องกัน path/URL injection; `sql_guard` (`postgres`/`bigquery`) บล็อก DDL/DML/`;`-chain; fixture ไร้ secret จริง
   - [ ] สุ่มทดสอบ auth → call → 401 refresh → 429 backoff ผ่าน mock/fake server ครบวงจร
8. **`E28` LLM Providers & Cascade (`ext2_llm_cascade_enabled`)**:
   - [ ] `groq`, `fireworks`, `freemodel_gateway`, `openrouter` ผ่าน contract tests + ตรวจสอบเอกสาร API/ราคาล่าสุดแล้ว
   - [ ] Circuit breaker ของ free gateway ทำงานเมื่อ provider ล่ม; `key_pool` ไม่รั่ว key ลง log; `semantic_cache` ไม่รั่วข้ามผู้ใช้
9. **`E25` Chat Channels (`ext2_channels_enabled`)**:
   - [ ] Migration `0023_channels` ผ่าน + PDPA delete/export ลบข้อมูลช่องทางครบ
   - [ ] Webhook signature matrix (`web_widget`, `line_oa`, `telegram`, `discord`) ปฏิเสธลายเซ็นผิดด้วย 401 ก่อนอ่าน body ใหญ่ + กัน replay ซ้ำ 3 ครั้งได้งานเดียว + group policy ไม่ตอบเมื่อไม่ถูกเรียก
10. **`E38` Thai-First (`ext2_thai_enabled`, `ext2_line_ext_enabled`)**:
    - [ ] โจทย์ภาษาไทย 120 งาน (`evals/thai`) ผ่านเกณฑ์; แม่แบบ 30 แบบฟอนต์ไทยไม่เพี้ยนและมี `disclaimer.py` เสมอ
    - [ ] PromptPay QR (`promptpay_qr.py`) คำนวณ EMVCo CRC16 ตรงสเปกอ้างอิงและแสดงยืนยันยอดก่อนเสมอ; ตรวจบัตร 13 หลักไม่บันทึกค่าจริง
    - [ ] `line_ext` Flex/Quick Reply/LIFF ID token verification ผ่าน unit & security tests
11. **`E27` Scoped `th`/`en` & Templates (`ext2_templates_enabled`)**:
    - [ ] `scripts/i18n_coverage.py` key parity 100% ระหว่าง `th`/`en` และ formatters พ.ศ./บาทถูกต้อง; ลิงก์ docs 36 หน้าไม่เสีย; templates 40 แบบผ่าน renderer guard
12. **`E29` Scoped QA/Tests/CI**:
    - [ ] All scoped evals (`X001`–`X118`), 5 integration, 6 security, 1 chaos, 1 Playwright E2E, `check_licenses_ext2.py` และ 4 CI workflows เขียวครบ
