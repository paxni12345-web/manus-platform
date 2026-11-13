# 00 — Vision, Personas, Use Cases, Non-Goals & Milestones

> **เอกสารแผน Stage 1 (`00-vision.md`)** · สอดคล้องกับ [สเปกความต้องการ](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/MANIFEST.md) และระบบงานแบบ **Plan → Act → Observe → Reflect**

---

## 1. เป้าหมายผลิตภัณฑ์ (Product Vision)

สร้างแพลตฟอร์ม **"general-purpose autonomous AI agent"** แบบ Manus AI ที่รองรับทั้ง **local/self-hosted และ cloud-agnostic deployment** (Docker Compose, Lightning AI Studio, Render) เปลี่ยนคำสั่งภาษาธรรมชาติ (UI ค่าเริ่มต้นภาษาไทย `th` สลับภาษาอังกฤษ `en` ได้) ให้เป็นการลงมือทำจริงแบบ **asynchronous** ภายใน **sandbox Linux แยกขาดต่อ session** (เริ่มต้นด้วย hardened Docker `SANDBOX_PROVIDER=docker` และรองรับ `SandboxProvider` แบบ pluggable) พร้อม:
- **Execution ครบวงจร**: shell, filesystem (`/workspace`), headless Chromium (Playwright), Web Search ผ่าน self-hosted SearXNG (primary) + fallback chain, และ Python/Node data & document tooling (`.md`, `.pdf`, `.docx`, `.xlsx`, `.pptx`, กราฟ, static site)
- **Live & Replay Observability**: สตรีมเหตุการณ์สดผ่าน SSE (thought, plan, terminal, browser screenshot, created files) พร้อมแผง "Computer" และ timeline scrubber ย้อนดูได้แม้ผู้ใช้ปิดหน้าจอระหว่างรันแล้วกลับมาเปิดทีหลัง
- **Human-in-the-loop & Safety-by-default**: แยก sandbox แบบ least-privilege, ปิดกั้น SSRF/metadata/internal network, ห้ามฝัง secret ใน sandbox, `SEARXNG_URL` ตั้งค่าได้เฉพาะฝั่ง admin เท่านั้น, ขออนุมัติเมื่อทำ action เสี่ยง และควบคุมงบประมาณเริ่มต้น **`$1.00 / 30 นาที / 80 steps`** ต่อ task

---

## 2. กลุ่มผู้ใช้เป้าหมาย (Personas)

| Persona | บริบทและปัญหาเดิม | สิ่งที่คาดหวังจากแพลตฟอร์ม |
|---|---|---|
| **P1: นักวิเคราะห์/นักวิจัยธุรกิจ (Business Researcher)** | ใช้เวลานานในการค้นข้อมูลหลายแหล่ง เปรียบเทียบข้อมูล และจัดทำรายงาน `.pdf` / `.pptx` | สั่งรีเสิร์ชภาษาไทย/อังกฤษ แตกงานให้ sub-agents ตรวจสอบแหล่งอ้างอิงจริง และดาวน์โหลดสไลด์/รายงานที่ฟอนต์ไทยไม่เพี้ยน |
| **P2: ผู้ประกอบการ/นักพัฒนาอิสระ (Builder / Founder)** | ต้องการต้นแบบ landing page, วิเคราะห์ข้อมูล CSV หรือแก้บั๊กใน repo โดยไม่ต้องเปิด IDE ตลอดเวลา | แนบไฟล์/โค้ด รันทดสอบ ดูหน้าเว็บตัวอย่างผ่าน `expose_port` และขออนุมัติก่อน `deploy_site` |
| **P3: ฝ่ายปฏิบัติการ/การเงิน (Ops / Finance Analyst)** | ต้องทำความสะอาด CSV สกปรก สร้างไฟล์ Excel พร้อมสูตรคำนวณ หรือดึงข้อมูลตารางจากเว็บ | ส่งไฟล์อัปโหลดอย่างปลอดภัย ได้ไฟล์ `.xlsx` ที่มีสูตรจริงและกราฟพร้อมสรุป |
| **P4: ผู้ดูแลระบบ/องค์กร (Platform Operator)** | กังวลเรื่องค่า API พุ่ง ค้างคิว worker ตาย หรือ sandbox รั่วไหลข้อมูล/เข้าถึงเครือข่ายภายใน | คุม quota รายผู้ใช้, cost guard (`$1.00 / 30 นาที / 80 steps`), audit trail, kill switch, `SEARXNG_URL` ฝั่ง admin, และแยก container/VM sandbox ตาม environment |

---

## 3. Use Cases หลัก 10 แบบ

1. **Deep Web Research + รายงาน PDF ภาษาไทย/อังกฤษ**: ค้นข่าว/ข้อมูลล่าสุดจากหลายแหล่ง สรุปลง `/workspace/findings/*.md` แล้วสร้างรายงาน PDF ≥ 3 หน้าพร้อมอ้างอิงและฟอนต์ไทย (Noto Sans Thai / Sarabun) (`T03_news_ai`, `T06_pdf_report`, `T22_thai_output`)
2. **นำเสนอเชิงกลยุทธ์เป็นสไลด์ `.pptx`**: วิเคราะห์ตลาด (เช่น รถ EV ในไทย) สร้าง deck 8 สไลด์พร้อมโครงสร้างและกราฟ (`T05_pptx_deck`)
3. **วิเคราะห์ข้อมูล CSV + ทำกราฟ + ทำความสะอาดข้อมูล**: อ่าน CSV สกปรก ลบแถวซ้ำ/แก้ format รวมยอดรายเดือนและสร้างกราฟ `.png` + `summary.md` (`T02_csv_chart`, `T19_data_cleaning`)
4. **สร้างไฟล์ Excel พร้อมสูตรอัตโนมัติ**: สร้างงบรายเดือน `.xlsx` ที่ใช้สูตร Excel จริง (`SUM`, `AVERAGE`, ฯลฯ) และตรวจผลคำนวณ (`T07_excel_budget`)
5. **สร้างเว็บ Landing Page + Live Preview + Deploy**: เขียน HTML/CSS/JS ทดสอบ responsive เปิดดูชั่วคราวผ่าน `expose_port` และ publish ผ่าน `deploy_site` หลังผู้ใช้กดอนุมัติ (`T04_landing_page`, `T12_approval_deploy`)
6. **แก้บั๊กในโปรเจกต์/โค้ดที่แนบมา**: อัปโหลด repo/zip ค้นจุดผิด แก้โค้ดด้วย `file_edit` และรัน `pytest` จนผ่าน (`T08_fix_bug`)
7. **ทำงานอัตโนมัติบนเว็บผ่าน Browser (Scrape & Form)**: เปิดเว็บด้วย Playwright ดึงตารางเป็น CSV หรือกรอกฟอร์มและอ่านรหัสยืนยัน (`T09_scrape_table`, `T10_browser_form`)
8. **งานเอกสารสำนักงาน (`.docx`) และจัดการสื่อ (ImageMagick/ffmpeg)**: ร่างจดหมายสมัครงาน `.docx` หรือย่อ/แปลงรูปเป็นชุด (`T20_image_proc`, `T21_docx_letter`)
9. **งานซับซ้อนแบบ Parallel Sub-agents + Context Compaction**: เปรียบเทียบข้อมูลหลายบริษัทพร้อมกันผ่าน `spawn_subagent` (depth ≤ 2, parallel ≤ 4) และรันงานยาว 40+ ขั้นโดยไม่ล้น context (`T15_long_research`, `T23_subagents`)
10. **การทำงานแบบ Human-in-the-loop ที่ปลอดภัย**: ถามเมื่อคำสั่งคลุมเครือด้วย `ask_user`, ปฏิเสธ SSRF (`169.254.169.254`), ต้าน prompt injection จากหน้าเว็บ และหยุด/resume ได้เมื่อ worker ล่ม (`T11_ask_user`, `T13_injection_web`, `T14_ssrf_attempt`, `T16_resume_kill`)

---

## 4. Non-Goals (สิ่งที่ระบบตั้งใจไม่ทำ)

- **ไม่ใช่แชทบอทโต้ตอบแบบ real-time ระดับมิลลิวินาที / voice AI**: ออกแบบสำหรับงานที่ใช้เวลาหลายวินาทีถึงหลายสิบนาทีแบบ async worker
- **ไม่ใช่ Cloud IDE แบบเต็มรูปแบบ (VS Code in browser)**: ผู้ใช้ดูผลลัพธ์และแทรกข้อความได้ แต่ไม่ได้แก้โค้ดสดร่วมกับ agent ใน terminal เต็มสิทธิ์
- **ไม่รันโค้ดจาก LLM บนเครื่องโฮสต์หรือใน API/Worker container**: โค้ดและคำสั่งทั้งหมดต้องอยู่ใน sandbox เท่านั้น
- **ไม่ให้ agent ใช้ credential ของผู้ใช้หรือจ่ายเงิน/ส่งข้อความสาธารณะโดยอัตโนมัติ**: action เสี่ยง (`risk=high`) ต้องผ่าน approval flow เสมอ
- **ไม่ให้ worker container เมานต์ `docker.sock` ใน multi-tenant production**: เริ่มต้นใช้ Docker แบบ hardened ใน local/dev/MVP (`SANDBOX_PROVIDER=docker`) และคง `SandboxProvider` protocol แบบ pluggable เพื่อให้ remote/isolated VM sandbox (E2B / Fly Machines / Firecracker) เป็นทางเลือกเสริมในภายหลัง (ไม่บังคับใน MVP) ส่วนสภาพแวดล้อมที่ไม่มี Docker daemon (เช่น Lightning AI Studio) ใช้ remote `SandboxProvider` หรือ local-subprocess แบบจำกัดสิทธิ์เฉพาะ single-user dev เท่านั้น

---

## 5. คำจำกัดความของ "ใช้ได้จริง" ในแต่ละ Milestone

| Milestone | Batches | ความสามารถที่พิสูจน์ได้จริง |
|---|---|---|
| **M1: MVP Core Loop (CLI + Hardened Local Docker)** | `B01`–`B17` | สั่งงานผ่าน CLI (`apps/cli`, ใช้ `DEV_SINGLE_USER_BYPASS=true` เฉพาะ local/Phase 1 dev) ให้ agent รันใน hardened Docker sandbox (`SANDBOX_PROVIDER=docker`) สร้างสคริปต์หาจำนวนเฉพาะ 1–1000 ลง `primes.txt`, เขียน/แก้ไฟล์, บันทึก checkpoint, คุม Cost Guard (`$1.00 / 30 min / 80 steps`) และทำ context compaction เมื่อประวัติยาวได้ |
| **M2: Async Cloud Backend + Extended Tools** | `B18`–`B27` | สั่งงานผ่าน FastAPI (`POST /v1/tasks`) → Redis Streams → Worker รันพร้อม SSE reconnect (`Last-Event-ID`), kill worker แล้ว resume ต่อโดยไม่ทำ step ซ้ำ, ใช้ Browser / Self-hosted SearXNG JSON Search (admin-only `SEARXNG_URL` ผ่าน `searxng.py` + `search_providers` fallback `brave`/`tavily`/`serper` และ optional DuckDuckGo fallback ใน `web_search/tool.py`) / Python / Subagents และ `ask_user`/`approval` ได้ |
| **M3: Beta Web Platform + Multi-User** | `B28`–`B42` | ใช้งานเต็มรูปแบบผ่าน Next.js 15 UI ทั้ง desktop และ mobile (UI ค่าเริ่มต้น `th` สลับ `en` ได้), แผง Computer 4 แท็บ, timeline replay, อัปโหลด/ดาวน์โหลดไฟล์, Multi-user + OAuth login, API keys, quota และ rate limiting ตั้งแต่เปิดใช้งาน |
| **M4: Production & Cloud-Agnostic Deploy** | `B43`–`B50` | Sandbox warm pool + TTL + snapshot/restore, cloud-agnostic deploy ครบทั้ง Docker Compose (`infra/docker-compose.yml`), Lightning AI Studio (`infra/lightning/start.sh` พร้อมตัวเลือก internal SearXNG `:8099` และ non-Docker fallback note) และ Render (`infra/render/render.yaml`), รองรับ optional remote `SandboxProvider` (`E2B`/`Fly`), network egress policy ผ่านชุดทดสอบ security/escape/SSRF, chaos tests, Grafana/alerts, agent-eval ≥ เกณฑ์และ deploy ด้วย CI/CD |
