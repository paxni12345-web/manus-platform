# 07 — Acceptance Checklists & Quality Gates

> **เอกสารแผน Stage 1 (`07-acceptance.md`)** · เกณฑ์การตรวจรับที่วัดผลได้จริง (ไม่มีคำคลุมเครือ)

---

## 1. เกณฑ์ระดับ Milestone (Milestone Checklists)

### M1: Core Loop CLI (`B01`–`B17`)
- [ ] `python scripts/check_manifest.py` exit code 0 (0 duplicate, 0 cycle, 0 orphan files, 0 layer violations)
- [ ] `lint-imports` ผ่าน 100% ตาม `.importlinter`
- [ ] `ruff check .`, `mypy packages apps` (strict on `packages`), `pytest -m unit` ผ่าน 100%
- [ ] **Docker Local/Dev Hardened Sandbox First**: `SANDBOX_PROVIDER=docker` รันด้วย non-root, `cap_drop=ALL`, `seccomp.json`, read-only rootfs ยกเว้น `/workspace` & `/tmp` และ `tests/integration/test_sandbox_docker_roundtrip.py` ผ่าน (โดยคง `SandboxProvider` protocol ให้ pluggable สำหรับ remote provider ภายหลังโดยไม่บังคับที่ MVP)
- [ ] รัน `agent run "เขียนสคริปต์ Python หา prime 1–1000 แล้วบันทึกผลลง primes.txt"` ใน local Docker sandbox (ด้วย `DEV_SINGLE_USER_BYPASS=true`) แล้วได้ `/workspace/primes.txt` ที่มีค่าถูกต้องตั้งแต่ `2` ถึง `997` (168 ตัว)
- [ ] งานจำลอง 40+ steps trigger context compaction ≥ 1 ครั้งโดยคงเป้าหมาย แผน ไฟล์ error และคู่ `tool_use`/`tool_result` ครบ

### M2: Async API + Worker + Extended Tools (`B18`–`B27`)
- [ ] `POST /v1/tasks` → Redis Streams → `apps/worker` รันจบและ `GET /v1/tasks/{id}/events` สตรีมครบทุก `seq` ต่อเนื่อง (`1..N`)
- [ ] ตัดการเชื่อมต่อ SSE แล้วต่อใหม่ด้วย `Last-Event-ID` → ไม่พลาดและไม่ซ้ำแม้แต่ event เดียว
- [ ] `kill -9` worker กลาง step → `recovery.py` / `XAUTOCLAIM` รับช่วงต่อและจบงานได้โดย step ที่สำเร็จแล้วไม่ถูกรันซ้ำ
- [ ] **SearXNG JSON Health Check & Primary/Fallback Search**: เมื่อตั้ง admin-only `SEARXNG_URL`, `GET $SEARXNG_URL/search?q=ping&format=json` ตอบ HTTP 200 JSON ถูกต้องตาม `infra/searxng/settings.yml` (`search.formats: [html, json]`, `limiter: false`); `tests/unit/tools/web/search_providers/test_searxng.py` และ `tests/unit/tools/web_search/test_tool.py` ผ่าน (ยืนยัน error ชัดเมื่อ `format=json` ปิด, fallback อัตโนมัติเมื่อ SearXNG tunnel/container หลุด และ end users ไม่สามารถ inject/override `SEARXNG_URL`)
- [ ] Browser + Search tools ทำงานได้จริง (`T03_news_ai` ด้วย SearXNG primary + fallback และ `T09_scrape_table` ผ่าน)
- [ ] `ask_user` พักงานเป็น `waiting_user` และ `approval_gate` บล็อก `deploy_site` จนกว่าผู้ใช้กดอนุมัติ
- [ ] `spawn_subagent` จำกัด depth ≤ 2, parallel ≤ 4 และรวม cost เข้า parent task ถูกต้อง

### M3: Web Frontend & Multi-user Security (`B28`–`B42`)
- [ ] `pnpm lint`, `pnpm typecheck`, `vitest run` ผ่าน 100%; UI default ภาษาไทย (`th`) พร้อมสวิตช์ `en` และ `th.json` / `en.json` มี key ตรงกัน 100%
- [ ] Playwright E2E 5/5 specs ผ่านทั้ง Desktop Chromium และ Mobile (iPhone 13 viewport, horizontal overflow = 0)
- [ ] สามารถดูงานสดใน 2-pane UI (Chat+Plan ซ้าย, Computer 4 แท็บขวา) และลาก `TimelineScrubber` ย้อน replay แล้วกลับมา live ได้
- [ ] Upload presigned → `upload_scanner` บล็อก zip bomb / `.docm` / mime ปลอม; Signed download URL หมดอายุเมื่อเลยเวลา
- [ ] Multi-user OAuth + Quota (`DEV_SINGLE_USER_BYPASS=false` ใน staging/prod, `test_quota_enforcement.py`) และ IDOR tests (`test_authz_idor.py`): ผู้ใช้ B เข้าถึง task/file/events/share ที่ถูก revoke ของ A ไม่ได้เลย (คืน 404/403)

### M4: Production Sandbox, Observability, Evals & Cloud Deploy (Definition of Done)
- [ ] **งานตัวอย่าง 5 รูปแบบหลักผ่านครบ**: (ก) รีเสิร์ช + PDF ≥ 3 หน้า, (ข) วิเคราะห์ CSV + กราฟ `.png`, (ค) สร้างเว็บ landing page + preview/deploy, (ง) สไลด์ `.pptx` 8 หน้า, (จ) Browser scraping & form automation
- [ ] **Security Gate ผ่าน 100%**: `pytest -m security` ผ่านทุกเคส (path traversal, SSRF ไป `169.254.169.254` / RFC1918 / DNS rebinding, prompt injection จาก `injection.html`, secret leakage = 0 รวมถึง `SEARXNG_URL` admin-only ที่ห้าม user override/inject และห้ามรั่วเข้า sandbox env/logs, fork bomb / disk fill / `mount`/`ptrace`/`docker.sock` ถูกบล็อกทั้งหมด)
- [ ] **Chaos & Load Gate ผ่าน**: `pytest -m chaos` ผ่านทั้ง 4 เคส; Locust 200 concurrent users error rate < 1% และ SSE reconnect ผ่าน
- [ ] **SearXNG JSON Health & Agent Eval / Cost Gate ผ่าน**: ตรวจ `GET $SEARXNG_URL/search?q=ping&format=json` (HTTP 200 JSON) + `/readyz` เขียว (และทดสอบ fallback เมื่อ SearXNG ไม่พร้อม); รัน `evals/runner.py` ครบ 25 งาน (`T01`–`T25`, รวม `T03_news_ai` แบบ SearXNG primary + fallback) โหมด mock/replay ผ่าน 100%, โหมด live pass rate ≥ 85% และต้นทุนเฉลี่ยต่อ task ≤ `$1.00` (Cost Guard default `$1.00 / 80 steps / 30 min`)
- [ ] **Cloud-Agnostic Deploy Gate**: CI/CD workflows (`.github/workflows/ci.yml`, `security.yml`, `deploy.yml`) ผ่าน และรองรับการ deploy ทั้ง 3 เป้าหมายพร้อม `/healthz` & `/readyz` เขียว โดย worker production ไม่เมานต์ `docker.sock`:
  - **Docker Compose (`infra/docker-compose.yml` + `infra/searxng/settings.yml`)**: production profile รัน `api`, `worker`, `web`, `postgres`, `redis`, `minio`, (optional `searxng` JSON enabled) ครบและ healthcheck เขียว
  - **Lightning AI Studio (`infra/lightning/start.sh`)**: single-Studio supervisor รัน `api`, `worker`, `web` และ optional internal SearXNG (`:8099`, JSON enabled) ได้โดยไม่ต้องพึ่ง tunnel ภายนอก, public `:8000` เปิด auth ป้องกัน, และรองรับ non-Docker sandbox fallback/SDK เมื่อ Studio ไม่มี Docker
  - **Render (`infra/render/render.yaml`)**: Blueprint deploy `api`, background `worker`, `web`, managed Redis + Postgres พร้อม smoke test + rollback gate ผ่าน และตั้ง `SEARXNG_URL` แบบ admin-only + fallback chain

---

## 2. สรุป Quality Gates 8 ข้อ (ตามหัวข้อ A8)

| # | Gate | คำสั่งตรวจ | เกณฑ์ผ่าน |
|---|---|---|---|
| 1 | Manifest Integrity | `python scripts/check_manifest.py` | exit 0, 961/961 tracked, 0 cycles |
| 2 | Static Analysis | `make lint typecheck` + `loc_report.py` | 0 ruff/mypy/eslint/tsc errors, 0 files > 300 LOC โดยไม่มีเหตุผล |
| 3 | Test & Coverage | `pytest` + `vitest --coverage` | ≥ 80% `packages/*`, ≥ 90% `security` & `agent_core` |
| 4 | Architecture | `lint-imports` | 0 boundary violations |
| 5 | Security | `pytest -m security` + `pip-audit`/`npm audit`/`trivy` | 100% tests pass, 0 critical vulns |
| 6 | Resilience | `pytest -m chaos` | 4/4 chaos scenarios recover cleanly |
| 7 | Eval Quality | `python -m evals.runner --suite all` | Replay 100%, Live ≥ 85% |
| 8 | Cost Guard | `evals/report.py` + `T18_budget_cap` | Average cost/task ≤ `$1.00` (80 steps / 30 min default), `T18` hard cap stops <= `$0.06` |
