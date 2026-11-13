# 01 — Architecture, Data Flow, Sequence Diagrams & Threat Model

> **เอกสารแผน Stage 1 (`01-architecture.md`)** · สอดคล้องกับโครงสร้าง 961 ไฟล์ใน [MANIFEST.md](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/MANIFEST.md)

---

## 1. แผนภาพสถาปัตยกรรมภาพรวม (System Component Architecture)

```mermaid
flowchart TD
    UI["Web UI / Mobile (Next.js 15)"] -->|"HTTPS REST + SSE"| API["API Gateway (FastAPI)"]
    CLI["CLI Client (Phase 1 Dev)"] -->|"Local / In-Process"| CORE["Agent Core (Loop / Planner / Budget)"]

    API -->|"Auth / Quota / Events / Files"| DB["PostgreSQL (SQLAlchemy 2 + Alembic)"]
    API -->|"Signed URLs / Uploads"| S3["Object Storage (S3 / R2 / MinIO)"]
    API -->|"Enqueue Task Envelope"| RQ["Redis Streams (Queue)"]
    API <-->|"Live Event Stream"| RP["Redis Pub/Sub"]

    RQ -->|"Consumer Group + XAUTOCLAIM"| WRK["Agent Worker (asyncio)"]
    WRK -->|"Builds & Runs"| CORE
    WRK -->|"Locks & Idempotency"| RQ
    WRK -->|"Publish Events"| RP

    CORE -->|"Context Management"| CTX["Context Package (Compaction / Notes / Offload)"]
    CORE -->|"Model Routing & Fallback"| LLM["LLM Layer (Anthropic / Gemini / OpenAI-Compat)"]
    CORE -->|"Validates & Dispatches"| TLS["Tools Package (18+ Tools via Protocol Ports)"]
    CORE -->|"Persist State & Checkpoints"| DB

    TLS -->|"HTTP + Bearer Token"| SBX["Sandbox Manager (Docker Hardened / Optional E2B, Fly)"]
    TLS -->|"Admin SEARXNG_URL (JSON) + Fallback"| SRX["Self-hosted SearXNG / Search Fallback"]
    SBX -->|"Isolated Container / MicroVM"| TS["Tool Server Inside Sandbox"]
    TS -->|"Shell / FS / Playwright / Python"| WS["/workspace (Non-root, Read-only RootFS)"]
    SBX -->|"Workspace Snapshots & Artifacts"| S3

    API -->|"Metrics / Traces / Logs"| OBS["Observability (structlog / OTel / Sentry / Grafana)"]
    WRK -->|"Metrics / Traces / Cost"| OBS
```

### กฎการไหลของ Dependency (บังคับด้วย `.importlinter` และ ESLint Boundaries)

```
apps/api, apps/worker, apps/cli
        ↓
   agent_core           (apps/api ห้าม import agent_core — ส่งงานผ่าน Redis Streams เท่านั้น)
        ↓
 tools · llm · context · sandbox
        ↓
 security · db · observability · config
        ↓
     contracts          (ล่างสุด ห้าม import โมดูลอื่นใน repo)
```

---

## 2. การไหลของข้อมูล 1 Task (End-to-End Data Flow)

1. **Creation**: ผู้ใช้แนบไฟล์ผ่าน `POST /v1/uploads` (presigned S3 + scan malware/mime/zip-bomb) แล้วส่ง `POST /v1/tasks` (`prompt`, `attachments[]`, `mode`, `budget`).
2. **Persistence & Enqueue**: `TaskService` ตรวจสิทธิ์ Multi-user + OAuth + โควตา + Cost Guard (`$1.00 / 30 min / 80 steps` default; Phase 1 CLI/local dev ใช้ `DEV_SINGLE_USER_BYPASS=true` ได้) สร้างแถว `tasks` + `messages` ใน PostgreSQL และส่ง `QueueEnvelope` (มี `idempotency_key`, `trace_id`) เข้า Redis Streams.
3. **Consume & Lock**: `apps/worker` ดึงงาน ถือ distributed lock (`task_lock` พร้อม fencing token) และสร้าง `AgentRuntime` ตาม `mode` (`fast`/`deep`) และแผนผู้ใช้.
4. **Lazy Sandbox Acquisition**: เมื่อ tool แรกที่ต้องใช้ sandbox ถูกเรียก `SandboxManager.get_or_create(task_id)` เรียก `SANDBOX_PROVIDER=docker` (hardened container) เป็นค่าเริ่มต้นหลัก — หรือ provider อื่นผ่าน `SandboxProvider` protocol (optional `e2b`/`fly`) — ดึงจาก warm pool หรือสร้างใหม่, คัดลอกไฟล์อัปโหลดเข้า `/workspace/uploads` และรอ `/health` ของ `toolserver`.
5. **Agent Loop**:
   - `ContextBuilder` + `ContextManager` ประกอบ `system` (cacheable prefix) → `tools` → `notes/plan` → `history` (ทำ compaction อัตโนมัติเมื่อ >70% context window).
   - `LLMClient` เลือกโมเดลตาม role (`planner` / `executor` / `summarizer` / `judge`) พร้อม retry/circuit-breaker/fallback.
   - `EventEmitter` เขียน event ลง PostgreSQL (`UNIQUE(task_id, seq)` atomic) แล้ว publish ขึ้น Redis Pub/Sub.
   - `ToolDispatcher` ตรวจ risk/approval, รัน parallel เฉพาะ tool อ่านอย่างเดียว (สำหรับ `web_search` เรียก self-hosted SearXNG JSON API ผ่าน admin-only `SEARXNG_URL` ใน `search_providers/searxng.py` เป็น primary พร้อม fallback chain `brave.py`/`tavily.py`/`serper.py` และ optional DuckDuckGo fallback ใน `web_search/tool.py`), ห่อผลภายนอกด้วย `<tool_result untrusted="true">`, ตัด/offload output >20KB ลง S3/ไฟล์ และบันทึก step + checkpoint.
6. **Delivery**: `finish` + `FinishValidator` ตรวจว่า deliverables มีจริงใน `/workspace`, `FileService` ออก signed URL ดาวน์โหลด และ `SSE` ปิดสตรีมด้วย `task_done`.

---

## 3. Sequence Diagrams (6 เส้นทางหลัก)

### 3.1 สร้าง Task และ Enqueue (Create Task)

```mermaid
sequenceDiagram
    actor User
    participant API as "API Gateway (FastAPI)"
    participant Quota as "QuotaService"
    participant DB as "PostgreSQL"
    participant Redis as "Redis Streams"

    User->>API: "POST /v1/tasks (prompt, attachments, mode, budget)"
    API->>Quota: "check_quota(user_id, budget)"
    alt "Over Quota"
        Quota-->>API: "QuotaExceededError (402/429)"
        API-->>User: "ErrorResponse (QUOTA_*)"
    else "Within Quota"
        API->>DB: "TX: insert task(queued) + message(user)"
        API->>Redis: "XADD task.run (QueueEnvelope + idempotency_key)"
        API-->>User: "201 Created (task_id, status=queued)"
    end
```

### 3.2 Agent Loop 1 รอบ (Single Loop Iteration)

```mermaid
sequenceDiagram
    participant Loop as "AgentLoop"
    participant Ctx as "ContextBuilder"
    participant LLM as "LLMClient"
    participant Emit as "EventEmitter"
    participant Disp as "ToolDispatcher"
    participant Ckpt as "Checkpointer"

    Loop->>Ctx: "build_context(state)"
    opt "Context > 70% window"
        Ctx->>LLM: "summarize old history (small model)"
    end
    Loop->>LLM: "stream(messages, tools)"
    LLM-->>Emit: "thought delta/full -> DB + Redis Pub/Sub"
    Loop->>Disp: "dispatch(tool_calls)"
    Disp-->>Emit: "tool_call -> tool_result"
    Loop->>Ckpt: "save(task_id, step_seq, state)"
```

### 3.3 เรียก Tool ใน Sandbox (Sandbox Tool Execution)

```mermaid
sequenceDiagram
    participant Tool as "Tool (shell_exec / file_* / browser_*)"
    participant Sec as "Security Guards"
    participant Mgr as "SandboxManager"
    participant TS as "Tool Server (/workspace)"
    participant S3 as "Object Storage"

    Tool->>Sec: "validate args (path_guard / command_policy / ssrf_guard)"
    Sec-->>Tool: "OK or PolicyDenied/NeedsApproval"
    Tool->>Mgr: "get_or_create(task_id)"
    Mgr->>TS: "HTTP POST + Bearer Sandbox Token"
    TS-->>Mgr: "ExecResult / FileResult / Screenshot"
    opt "Output > 20KB or Artifact"
        Tool->>S3: "offload full output / store artifact"
    end
    Tool-->>Tool: "wrap external output in untrusted tag + scrub secrets"
```

### 3.4 Human-in-the-loop: AskUser และ Approval

```mermaid
sequenceDiagram
    actor User
    participant Web as "Web UI (SSE)"
    participant API as "API Gateway"
    participant DB as "PostgreSQL"
    participant Worker as "Agent Worker"

    Worker->>DB: "transition running -> waiting_user"
    Worker-->>Web: "SSE: ask_user or approval_requested"
    Worker-->>Worker: "release lock & yield worker slot"
    User->>API: "POST /v1/tasks/{id}/messages (answer or approve/deny)"
    API->>DB: "save message/approval & transition waiting_user -> queued"
    API->>Worker: "enqueue task.resume"
    Worker->>DB: "load latest checkpoint & resume loop"
```

### 3.5 กู้คืนหลัง Worker Crash และ SSE Reconnect

```mermaid
sequenceDiagram
    participant Mon as "Recovery Job / Redis XAUTOCLAIM"
    participant DB as "PostgreSQL"
    participant Worker2 as "Worker #2"
    participant Client as "Web UI (SSE)"

    Note over Worker2: "Worker #1 killed - heartbeat stale"
    Mon->>DB: "find_stale_running(older_than=45s)"
    Mon->>Worker2: "enqueue task.resume"
    Worker2->>DB: "load_latest checkpoint + step_repo idempotency cache"
    Worker2->>Worker2: "skip already completed step_seq; continue next step"
    Client->>API: "GET /v1/tasks/{id}/events (Last-Event-ID: 42)"
    API->>DB: "list_since(task_id, seq=42)"
    API-->>Client: "replay seq 43..N then bridge Redis Pub/Sub seamlessly"
```

### 3.6 ยกเลิกงาน (Task Cancellation)

```mermaid
sequenceDiagram
    actor User
    participant API as "API Gateway"
    participant DB as "PostgreSQL"
    participant Redis as "Redis Pub/Sub"
    participant Worker as "CancelToken / Worker"
    participant SBX as "SandboxManager"

    User->>API: "POST /v1/tasks/{id}/cancel"
    API->>DB: "transition -> cancelled (or cancelling)"
    API->>Redis: "publish cancel signal"
    Redis-->>Worker: "CancelToken.trigger()"
    Worker->>SBX: "kill running processes & stop/delete sandbox"
    Worker->>DB: "emit task_cancelled event"
```

---

## 4. ขอบเขตความปลอดภัย (Trust Boundaries) และ STRIDE Threat Model (ย่อ)

| ขอบเขต (Boundary) | สิ่งที่ข้ามขอบเขต | ภัยคุกคามหลัก (STRIDE) | มาตรการหลักและโมดูลที่รับผิดชอบ |
|---|---|---|---|
| **B1: Client ↔ API Gateway** | HTTP/SSE, JWT, OAuth, Upload files | Spoofing, IDOR, XSS, DoS, Upload Zip-bomb | Multi-user + OAuth + Quota (`DEV_SINGLE_USER_BYPASS=true` เฉพาะ local/Phase 1 CLI), `jwt_tokens`, `api_key_hashing`, `rate_limit`, `upload_scanner`, `rls_policies`, `security_headers` |
| **B2: API / Worker ↔ DB & Queue** | SQL, Redis Streams, Events | Tampering, Repudiation, Event Race, Split-brain | `event_repo` atomic `seq`, `task_lock` fencing token, `audit_log` append-only |
| **B3: Worker ↔ Sandbox Tool Server** | Commands, Files, Proxy tokens | Elevation of Privilege, Secret Disclosure | `sandbox/tokens`, no DB/system/search secrets in sandbox (`SEARXNG_URL` ไม่อยู่ใน sandbox), `toolserver` non-root + seccomp + RO rootfs |
| **B4: Sandbox / Tools ↔ Public Internet & SearXNG** | HTTP fetch, Browser, DNS, Search JSON API | SSRF to `169.254.169.254` / RFC1918, DNS Rebinding, User-injected `SEARXNG_URL` | `egress_policy` (iptables/net rules), `ssrf_guard` (DNS pin + redirect check); `SEARXNG_URL` เป็น admin-only config (`packages/config/settings.py`) ห้าม user/LLM override เด็ดขาด |
| **B5: External Content ↔ LLM Context** | Web HTML, Search Snippets, Uploaded PDFs, Emails | Indirect Prompt Injection, Secret Exfiltration | `untrusted_wrapper`, `injection_detector`, `secret_scrubber`, `approval_policy` (`risk=high`) |

---

## 5. การตัดสินใจเลือกเทคโนโลยีและทางเลือกที่ไม่เลือก

| หัวข้อ | ตัวเลือกที่เลือก | ทางเลือกที่ตัดออก | เหตุผล |
|---|---|---|---|
| **API & Async Runtime** | Python 3.12 + FastAPI + asyncio | Django / Flask | native async SSE streaming, shared Pydantic contracts กับ agent/tools และ typing strict |
| **Queue & Pub/Sub** | Redis Streams + Pub/Sub | Celery / RabbitMQ / Kafka | รองรับ consumer groups (`XAUTOCLAIM`), locking, rate-limit และ real-time pub/sub ใน service เดียว |
| **Database** | PostgreSQL + SQLAlchemy 2 + Alembic | MongoDB / SQLite (prod) | ต้องการ `UNIQUE(task_id, seq)`, atomic state transitions, JSONB และ RLS สำหรับ multi-tenant |
| **Sandbox** | Hardened Docker first (`SANDBOX_PROVIDER=docker`) + pluggable `SandboxProvider` (optional E2B/Fly) | บังคับ remote microVM ตั้งแต่ MVP / รันตรงบน host / เมานต์ `docker.sock` ใน multi-tenant prod | Docker แบบ hardened (non-root, `cap_drop=ALL`, `seccomp.json`, RO rootfs, isolated network) ใช้งานได้ทันทีใน local/dev/MVP ขณะที่ `SandboxProvider` protocol ยังคงสลับเป็น E2B/Fly ใน cloud ได้โดยไม่ผูกมัด |
| **Web Search** | Self-hosted SearXNG (`searxng.py`, `format=json` ผ่าน admin `SEARXNG_URL`) + fallback `search_providers` (`brave.py` / `tavily.py` / `serper.py`) และ optional DuckDuckGo fallback ใน `web_search/tool.py` | พึ่งพา search API เสียเงินเป็นหลัก หรือเปิดให้ผู้ใช้กรอก search endpoint เอง | ได้ `title/url/snippet/date` ครบโดยไม่ต้องพึ่ง scraping เปราะบาง; `SEARXNG_URL` ควบคุมโดย admin เท่านั้นเพื่อกัน SSRF และตรวจ `format=json` พร้อม fallback เมื่อ instance/tunnel ล่ม |
| **Realtime UI** | SSE (`Last-Event-ID`) เป็นหลัก | WebSocket ทุกอย่าง | SSE ผ่าน proxy/CDN ง่าย, auto-reconnect มี sequence built-in ลดช่องโหว่ sync หาย |
| **Frontend** | Next.js 15 App Router + TS + Tailwind + Zustand (`th` default / `en` switch) | SPA (Vite) | SSR/route protection, cookies httpOnly สำหรับ OAuth, `next-intl` รองรับไทยเป็นค่าเริ่มต้นพร้อมสลับอังกฤษ และ `event-reducer` |

---

## 6. รูปแบบการติดตั้ง (Cloud-Agnostic Deployment Topologies)

| Target | Entrypoint / Config | Search & Sandbox Topology | หมายเหตุสำคัญ |
|---|---|---|---|
| **Docker Compose (Local / VPS)** | `infra/docker-compose.yml` | Postgres + Redis + MinIO + API + Worker + Web + optional SearXNG (`infra/searxng/settings.yml`); `SANDBOX_PROVIDER=docker` | ค่าเริ่มต้นสำหรับ local dev และ self-hosted VPS; เปิด `search.formats: [html, json]` และ `limiter: false` ใน SearXNG |
| **Lightning AI Studio** | `infra/lightning/start.sh` | Supervisor รัน API + Worker + Web พร้อมตัวเลือก internal SearXNG ที่ `:8099` (`format=json` เปิดใน Studio เดียวกัน) | **Non-Docker Fallback Note**: Lightning Studio ไม่มี Docker daemon — ใช้ remote `SandboxProvider` (`e2b`/`fly`/remote Docker TLS) สำหรับ multi-tenant หรือ local-subprocess แบบจำกัดสิทธิ์เฉพาะ single-user dev |
| **Render Cloud** | `infra/render/render.yaml` | Managed Postgres + Redis + API web + background worker + Next.js web; external `SEARXNG_URL` (หรือ fallback APIs) | ไม่มี `docker.sock` บน managed containers จึงแนะนำคู่กับ optional remote `SandboxProvider` (`e2b`/`fly`) |
