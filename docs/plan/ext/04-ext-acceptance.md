# 04 · Extension Acceptance & Feature-Flag Promotion Checklist

> **Stage 1 Planning Deliverable** · แยกเกณฑ์ **Offline/CI Gate** ออกจาก **Live/Staging Gate** ชัดเจน เพื่อความซื่อสัตย์ก่อนเปิด feature flag ของแต่ละ pack (`false -> true`)

## 1. Prerequisites ก่อนเปิด Flag ใดๆ ใน Production (Base Gate Completion)
แม้การเขียนโค้ด Phase 2 (`B51+`) จะเริ่มได้ภายใต้ flag `False` ตาม Base Gate Waiver ใน [00-ext-vision.md](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/ext/00-ext-vision.md) **ห้ามเปิด flag ของส่วนขยายใน production** จนกว่าฐาน Phase 1 (`961` ไฟล์) จะผ่านเกณฑ์ที่ยังค้างอยู่ครบ:
- [ ] Live Docker Sandbox Roundtrip + Security Escape Suite ผ่านบน Docker daemon จริง (`SANDBOX_PROVIDER=docker`)
- [ ] Agent-Eval Base 25 งาน (`T01`–`T25`) ผ่านเกณฑ์คะแนนและต้นทุนบน live LLM provider
- [ ] ซ้อม worker/sandbox crash recovery + deploy smoke test บน target runtime + pilot user feedback รวบรวมแล้ว

## 2. Per-Pack Promotion Checklists (12 Selected Packs)

### `E0` · Core Contracts, DB Schema & Tooling (`B51`–`B53`) — *No user-facing flag (Foundation)*
- **Offline/CI Gate**: `pytest tests/unit/contracts` ผ่าน 100%; `check_manifest.py --allow-planned` (`dups=0, broken=0, cycles=0, layer_err=0`); `lint-imports` (`0 broken`).
- **Live/Staging Gate**: `alembic upgrade` (`0009`→`0013`→`0015`→`0020`) และ `downgrade` ผ่านทั้งบน DB ว่างและ DB ที่มีข้อมูลฐาน; `test_0020_rls_ext.py` พิสูจน์ cross-org isolation บน PostgreSQL + `pgvector` จริง; `templates_seed.py` & `flags_seed.py` idempotent 100%.

### `E1` · Connectors Core, MCP & 7 Connectors (`B54`–`B55`, `B58`–`B59`, `B85`) — Flag: `ext_connectors`, `ext_mcp`
- **Offline/CI Gate**: Unit tests ด้วย `respx` + `fake_oauth_provider` + `fake_mcp_server`; `test_connector_token_vault.py` พิสูจน์ไม่มี plaintext token ใน log/event/repr; `test_mcp_malicious_server.py` จับ poisoned description & rug-pull ได้; evals `E011`–`E024` (mock/fake).
- **Live/Staging Gate**: `test_connector_oauth_flow.py` (connect → refresh under 10 concurrent calls → expire → revoke); `test_mcp_in_sandbox.py` พิสูจน์ `stdio` MCP spawn เฉพาะใน Docker sandbox และปิดสะอาดเมื่อ task จบ; write/send tools ทุกตัว (`gmail_send`, `slack_post_message`, `gh_create_pr`, `line_push_message`, `gdrive_share`, `gcal_delete_event`) ต้องติด approval เสมอ.

### `E3` · Memory & Knowledge Base (`B61`–`B64`, `B85`) — Flag: `ext_memory`, `ext_knowledge`
- **Offline/CI Gate**: Fake VectorStore + mocked embeddings unit tests ผ่าน; `user_memory/policy.py` บล็อกเลขบัตร/รหัสผ่าน/AI inference (`E027`–`E028`); Thai word chunking ไม่ตัดกลางคำ; `test_memory_prompt_injection.py` ผ่าน.
- **Live/Staging Gate**: Real `pgvector` HNSW + Thai BM25 hybrid retrieval (`test_memory_ingest_retrieve.py`); ingest เอกสารไทย `handbook_th.pdf` ค้นเจอพร้อม citation ตรงหน้า (`E032`); `test_memory_isolation.py` ข้ามผู้ใช้/org มองไม่เห็น; `forget` ลบ embeddings เกลี้ยง (`E029`); `test_pgvector_down.py` fallback ไม่ล้ม core loop.

### `E6` · Scheduler & Triggers (`B65`–`B67`, `B86`) — Flag: `ext_scheduler`, `ext_triggers`
- **Offline/CI Gate**: Cron DST/timezone tests (`Asia/Bangkok`, `America/New_York`), misfire/failure disable policies (`E034`–`E036`), DSL `event_matching.py` ปลอดภัยไม่ `eval()`, `test_webhook_signature.py` (`401` on invalid HMAC, dedupe on replay, untrusted payload wrapping `E037`–`E038`).
- **Live/Staging Gate**: Multi-worker `test_scheduler_fire_once.py` + `test_scheduler_double_fire.py` (2 scheduler instances แย่ง leader lock + `SKIP LOCKED` ยิง 1 ครั้ง/รอบ); scheduled `E1` triggers ทดสอบเฉพาะเมื่อ `ext_connectors=true`.

### `E2` · Skills / Plugins (`B68`–`B70`, `B85`) — Flag: `ext_skills`
- **Offline/CI Gate**: `manifest.py`, `signing.py` (`ed25519`), `validator.py` (ปฏิเสธ path traversal / network script / excessive perms `evil_skill`); progressive disclosure token count verification (`loader.py`).
- **Live/Staging Gate**: `test_skills_install_and_use.py` mount RO `/workspace/.skills` ใน sandbox + restore หลัง snapshot; builtin scripts (`inspect_docx`, `render_preview`, `scan_formulas`, `check_thai_glyphs`, `profile_csv`) รันจริงกับ fixture สำเร็จ.

### `E4` · Docgen & Media Tools (`B71`–`B76`) — Flag: `ext_docgen`, `ext_media`
- **Offline/CI Gate**: Builders/validators unit tests + `respx` mocks สำหรับ `image_generate`/`audio_transcribe`/`tts_speak` + `sql_query` DuckDB read-only guard (`E049`–`E050`) + prompt moderation (`E046`).
- **Live/Staging Gate**: เปิด `.docx`/`.pptx`/`.xlsx`/`.pdf` ด้วย LibreOffice/Poppler ใน sandbox จริง; Thai glyphs ใน PDF และกราฟไม่เป็นสี่เหลี่ยม (`E001`, `E005`, `E043`); `.xlsx` คำนวณใหม่ไม่มี `#REF!`/`#DIV/0!` (`E006`, `E041`); contrast AA บน `.pptx` (`E040`); `ffmpeg` (`E048`).

### `E7` · Agent Core Extensions (`B77`–`B81`, `B86`) — Flag: `ext_wide_research`, `ext_templates`
- **Offline/CI Gate**: DAG cycle rejection, `N=50` mock map-reduce concurrency/budget bounds (`test_wide_research_bounded.py`, `E081`–`E082`), `self_check` loop cap (`<= 2`), `policy_engine.py` enforce `PolicyDenied` (`E078`), `test_template_injection.py` (`E092`), `regression_guard.py`.
- **Live/Staging Gate**: `test_long_horizon_sleep_wake.py` (task หลับคืน sandbox/worker แล้วตื่นทำงานต่อตรง checkpoint `E083`–`E084`); live `E086_deep_report_subagents` & `E087_self_check_fix` & `E100_thai_long_agent` ผ่าน rubric.

### `E5` · Browser Extensions & Takeover (`B82`–`B84`, `B86`) — Flag: `ext_takeover`
- **Offline/CI Gate**: Takeover state machine (`requested -> active -> released/expired`), input rate-limit, HAR secret redaction, CAPTCHA detector (`E065`–`E066`), `test_takeover_hijack.py` (user อื่น connect `401/403`).
- **Live/Staging Gate**: Real Xvfb + x11vnc + websockify + headed Chromium ใน sandbox (`test_takeover_flow.py`): live WS frame + mouse/key takeover ปล่อยแล้ว agent ทำงานต่อด้วย encrypted `browser_profile` + MP4 screen recording (`E061`–`E068`).

### `E10` · Notifications, PDPA, Flags & Kill Switch (`B87`–`B91`) — Flag: `ext_notifications`, `ext_pdpa`
- **Offline/CI Gate**: Channel preferences/dedupe, Sandboxed Jinja th/en escaping, HMAC outbound webhooks + SSRF guard, CSRF double-submit cookies, device flow auth, anonymizer & legal hold (`test_kill_switch.py`).
- **Live/Staging Gate**: `test_notifications_dedupe.py` (SMTP mailhog + webpush), `test_pdpa_delete_export.py` (zip export ครบ + delete เกลี้ยง DB/pgvector/S3/profiles ยกเว้น anonymized audit), kill switch broadcast มีผลทุก API/worker ภายใน `<= 5s`.

### `E8-basic` · Organizations, RBAC, Policy & BYOK (`B92`–`B93`) — Flag: `ext_orgs`
- **Offline/CI Gate**: Exhaustive `role x Permission` matrix (`owner`/`admin`/`member`/`viewer`), `PolicyEvaluator` (deny-overrides-allow), invitation single-use/expiry, `byok.py` secret non-leakage, optimistic policy version `409` conflict.
- **Live/Staging Gate**: `test_org_rbac_matrix.py`, `test_policy_enforcement.py` (policy edit มีผลกับทุก worker ภายใน `<= 5s`), `test_cross_org_idor.py` ข้ามทุก `/v1/orgs`, `/v1/workspaces`, `/v1/connectors`, `/v1/memory`, `/v1/schedules`, `/v1/knowledge`.

### `E12-web-ui` · Design System `@agent/ui` & Web Extensions (`B98`–`B102`, `B104`–`B108`) — Flag: per-surface UI flags
- **Offline/CI Gate**: Vitest unit tests + **zero axe-core a11y violations** สำหรับ components ทั้ง 41 ตัว; Storybook build (`th/en`, `light/dark`); `i18n/check-keys.test.ts` key parity 100% ทุก locale (`ext/th`, `ext/en`, `ja`, `zh-CN`, `id`, `vi`, `ms`); TypeScript strict compile (`tsc --noEmit`).
- **Live/Staging Gate**: Playwright E2E (`connectors.spec.ts`, `memory.spec.ts`, `schedules.spec.ts`, `org-invite.spec.ts`, `takeover.spec.ts`, `privacy.spec.ts`, `a11y.spec.ts`, `visual.spec.ts`) ผ่านทั้ง desktop Chromium และ mobile viewport โดยไม่มี horizontal overflow.

### `E16` · Eval Suites & Verification Harness (`B126`–`B130`)
- **Offline/CI Gate**: 10 grader unit tests + 4 harness tool tests ผ่าน; `smoke.yaml` (12 tasks) & `security.yaml` (`E069`–`E080`) ผ่านบน every PR; 14 extension guides/runbooks/security docs ครบใน `docs/`.
- **Live/Staging Gate**: Nightly run ของ **98 eval tasks** (`E001`–`E100` excl `E089`–`E090`) ผ่านเกณฑ์ไม่ flaky และ `regression_guard.py` + Locust ext load profile (`locustfile_ext.py`) ผ่านตาม threshold.
