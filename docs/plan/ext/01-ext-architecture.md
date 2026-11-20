# 01 · Extension Architecture, Dependency DAG & Core Flows

> **Stage 1 Planning Deliverable** · ขยายจาก `docs/plan/01-architecture.md` โดยยึดกฎ Strict Acyclic Layer Hierarchy ของ Phase 1 และไม่แก้ `.importlinter`, `packages/*`, หรือ `apps/*` จนกว่าจะเข้าสู่ `B51` (`E0`)

## 1. Extended Dependency Hierarchy (DAG)

```mermaid
flowchart TD
    APPS["apps/api · apps/worker · apps/cli · apps/web"]
    AC["packages/agent_core (planner, orchestration, quality, safety, learning, long_horizon, templates)"]
    MID1["packages/tools · llm · context · sandbox · docgen · connectors · memory · skills"]
    DOM["packages/orgs · notifications · platform · scheduler"]
    FOUND["packages/security · db · observability · config"]
    CON["packages/contracts"]
    UI["packages/ui (@agent/ui — UI primitives only)"]
    TSCON["packages/contracts-ts (@agent/contracts)"]

    APPS --> AC
    APPS --> DOM
    APPS --> MID1
    AC --> MID1
    AC -->|read-only PolicyEvaluator| DOM
    MID1 --> DOM
    MID1 --> FOUND
    DOM --> FOUND
    FOUND --> CON
    apps_web["apps/web"] --> UI
    apps_web --> TSCON
    UI -.->|external react/radix only| CON
```

### กฎเหล็กของ Layer Architecture (Phase 2 Extensions)
1. **`ADR-013` · API Layer Isolation (`apps/api` ↔ `agent_core` / `sandbox`)**:
   - `apps/api` **ห้าม import** `packages/agent_core`, `packages/tools`, `packages/llm`, `packages/context`, หรือ `packages/sandbox` โดยตรง (คงสัญญา Phase 1 `forbidden_modules` ครบถ้วน)
   - สำหรับ Takeover (`apps/api/routers/takeover.py` ใน `B86`): Router คุยผ่าน `packages/db/repositories/takeover_repo.py`, `packages/contracts/takeover.py`, และ `packages/security/signed_urls.py` + abstraction ฝั่ง API เพื่อออก signed token และ proxy/redirect WS URL ของ `toolserver` โดยไม่อิมพอร์ต `packages/sandbox/*` เข้า API
2. **`ToolContext` Dependency Injection (`tools` isolation)**:
   - `packages/tools/*` **ห้าม import** `agent_core`, `api`, `worker`, `cli`, `connectors`, `memory`, หรือ `scheduler` โดยตรง
   - Tools ในกลุ่ม `memory_*`, `knowledge_search`, `schedule_*`, และ `email_send` รับ port interfaces ผ่าน `ToolContext` ที่ `agent_core/runtime.py` หรือ `worker/runtime_factory.py` ฉีดให้ตอนรัน ทำให้ทดสอบแบบ unit ได้ด้วย fake port และไม่เกิด dependency cycle
3. **`agent_core` Read-Only Organization Policy**:
   - `packages/agent_core/safety/policy_engine.py` เรียกใช้ได้เฉพาะ `PolicyEvaluator` (read-only) ของ `packages/orgs/policy.py` ห้ามแก้สถานะ org/member จากใน agent loop และยังคงตัด `integration/billing_flow.py` ออก (deferred to `E9`)
4. **MCP Stdio Strict Sandbox Rule & Untrusted Wrapper**:
   - `packages/connectors/mcp/transports/stdio.py` รัน child process ได้ **เฉพาะใน sandbox ผ่าน `toolserver` API** ห้าม spawn subprocess บน host ของ `apps/worker` หรือ `apps/api` เด็ดขาด
   - ทุกข้อมูลจาก `connectors`, `mcp`, `memory`, `skills`, `triggers` ต้องห่อด้วย `untrusted_wrapper` ก่อนส่งเข้า LLM context
5. **UI Isolation**:
   - `packages/ui` import ได้เฉพาะ React, Radix, Tailwind utilities ห้าม import `apps/*` หรือ Python packages ใดๆ; `apps/web` import ได้เฉพาะ `@agent/contracts` และ `@agent/ui`

## 2. Planned `.importlinter` Blueprint (Apply in `B51`/`E0` Only)
> **หมายเหตุ**: ยังไม่แก้ `.importlinter` ใน Stage 1 นี้ เพื่อรักษา Phase 1 gate (`6 kept, 0 broken`) จนกว่าจะสร้างแพ็กเกจใหม่ใน `B51`–`B53`

- **ขยาย Layer Contract (`contracts` ← ... ← `apps`)**:
  - ชั้นล่างสุด: `packages.contracts`
  - ชั้น Config: `packages.config`
  - ชั้น Infra/Foundations: `packages.security`, `packages.db`, `packages.observability`
  - ชั้น Domain Services: `packages.orgs`, `packages.notifications`, `packages.platform`, `packages.scheduler`
  - ชั้น Capabilities & Runtimes: `packages.docgen`, `packages.connectors`, `packages.memory`, `packages.skills`, `packages.llm`, `packages.sandbox`, `packages.context`, `packages.tools`
  - ชั้น Orchestration: `packages.agent_core`
  - ชั้น Entrypoints: `apps.api`, `apps.worker`, `apps.cli`
- **Forbidden Contracts เพิ่มเติม**:
  1. `tools` must not import `connectors`, `memory`, `scheduler`, `agent_core`, `api`, `worker`, `cli`
  2. `connectors` must not import `agent_core`, `tools`
  3. `api` keeps Phase 1 ban on `agent_core`, `tools`, `llm`, `context`, `sandbox` (enforcing `ADR-013` on `takeover` router)
  4. `connectors.mcp.transports.stdio` must not execute local worker processes (`subprocess` ban enforced via static test / architecture check)

## 3. Sequence Diagrams (8 Core Extension Flows)

### 3.1 Connector OAuth2 PKCE, Vault Encryption & Single-Flight Refresh (`E1`)
```mermaid
sequenceDiagram
    actor User
    participant Web as apps/web
    participant API as apps/api/routers/connectors
    participant Redis
    participant Vault as connectors/vault + DB
    participant Worker as agent_core + tools
    participant Ext as OAuth Provider API

    User->>Web: Click Connect (least-privilege scopes)
    Web->>API: POST /v1/connectors/{id}/connect
    API->>Redis: SET oauth:state:{nonce} (user_id, pkce_verifier, TTL=10m)
    API-->>Web: Authorize URL + PKCE challenge
    User->>Ext: Approve consent -> callback code + state
    Ext-->>API: GET /v1/connectors/oauth/callback
    API->>Redis: GET & DEL state (reject missing/replayed)
    API->>Ext: Exchange code + verifier -> access/refresh tokens
    API->>Vault: Envelope encrypt (DEK + KMS/Fernet) -> connector_tokens
    Vault-->>API: Return token_ref (plaintext discarded)
    API-->>User: Account status = active
    Worker->>Vault: Tool invoke decrypts in-memory only
    alt Token near expiry (10 parallel tool calls)
        Worker->>Redis: Acquire single-flight lock (account_id)
        Worker->>Ext: Refresh token once & rotate Vault
        Ext-->>Worker: 200 new token (or invalid_grant -> mark_expired + ConnectorAuthRequired)
    end
```

### 3.2 MCP Stdio-in-Sandbox Tool Discovery & Rug-Pull Detection (`E1`)
```mermaid
sequenceDiagram
    participant Worker as agent_core
    participant McpMgr as connectors/mcp/manager
    participant Secrets as mcp/secrets
    participant ToolSrv as sandbox/toolserver (Container)
    participant McpProc as MCP Server Process (stdio inside sandbox)
    participant Sec as adapter + health + PolicyEngine

    Worker->>McpMgr: Start task MCP servers (allowlist filter)
    McpMgr->>Secrets: Resolve env_refs server-side
    McpMgr->>ToolSrv: POST /mcp/spawn (command + env -> in sandbox only)
    ToolSrv->>McpProc: Spawn stdio subprocess inside sandbox namespace
    McpProc-->>ToolSrv: JSON-RPC initialize + list_tools
    ToolSrv-->>McpMgr: Raw tool schemas + descriptions
    McpMgr->>Sec: Hash schemas (rug-pull check) & sanitize descriptions
    alt Hash changed vs approved baseline
        Sec-->>Worker: Revoke auto-approval + ask user re-approval
    else Clean & allowlisted
        Sec-->>Worker: Register mcp_{server}_{tool} (output -> untrusted_wrapper)
    end
```

### 3.3 Knowledge Ingestion, Hybrid Retrieval (`pgvector` + Thai BM25) & Citation (`E3`)
```mermaid
sequenceDiagram
    actor User
    participant API as apps/api/routers/knowledge
    participant S3 as Object Storage
    participant Queue as Redis Ingestion Queue
    participant IngW as worker/ingestion_worker
    participant Ret as memory/retrieval/retriever
    participant Agent as agent_core

    User->>API: POST /v1/knowledge/documents (metadata + size/plan check)
    API->>S3: Issue presigned upload URL & insert document (queued)
    User->>S3: Upload PDF/DOCX/MD/CSV/Image
    API->>Queue: Push ingest job
    IngW->>S3: Download & magic-byte scan
    IngW->>IngW: Extract + Thai-aware chunking + SHA256 dedupe
    IngW->>IngW: Batch embed (cache + Gemini/Voyage/OpenAI-compat)
    IngW->>Ret: Upsert memory_chunks (vector(N) HNSW + Thai tsvector GIN, RLS owner_id)
    Agent->>Ret: knowledge_search(query, owner/org scope, k)
    Ret->>Ret: Dense vector search + BM25 -> RRF -> Rerank -> MMR + injection_guard
    Ret-->>Agent: Top chunks wrapped in untrusted_wrapper + Citation(doc, page, span)
```

### 3.4 Leader-Locked Scheduler (`SKIP LOCKED`) & Signed Webhook Trigger (`E6`)
```mermaid
sequenceDiagram
    participant SchedA as worker A (scheduler_loop)
    participant SchedB as worker B (standby)
    participant Redis as Redis Leader Lock
    participant DB as PostgreSQL (schedules, job_runs)
    participant Hook as apps/api/routers/triggers
    participant TaskSvc as api/worker task creator

    loop Leader election every 5s
        SchedA->>Redis: SET lock:scheduler instance_A PX=15000 NX -> OK
        SchedB->>Redis: SET lock:scheduler instance_B PX=15000 NX -> fail (standby)
    end
    SchedA->>DB: SELECT ... FROM schedules WHERE enabled AND next_run_at <= now() FOR UPDATE SKIP LOCKED
    SchedA->>SchedA: Evaluate misfire policy + TZ/DST + OrgPolicy + max_concurrent
    SchedA->>DB: INSERT job_runs (schedule_id, fired_at UNIQUE) idempotent
    SchedA->>TaskSvc: Enqueue scheduled task
    alt Webhook Trigger Inbound
        Hook->>Hook: Verify HMAC-SHA256 + body size + Idempotency-Key + rate_limit
        Hook->>DB: Enqueue trigger_ingest_worker (payload wrapped as untrusted data)
    end
```

### 3.5 Progressive-Disclosure Skill Install (`ed25519` / SHA256) & Sandbox Sync (`E2`)
```mermaid
sequenceDiagram
    actor User
    participant API as apps/api/routers/skills
    participant Val as skills/validator + signing
    participant DB as PostgreSQL (skills + manifest JSONB)
    participant Agent as agent_core/context_builder
    participant SB as Sandbox (/workspace/.skills RO)

    User->>API: POST /v1/skills/install (zip or marketplace ref)
    API->>Val: Verify ed25519 signature, SHA256, path bounds, no net fetch in scripts, permissions <= OrgPolicy
    Val-->>API: Pass (or reject on mismatch/excess perms)
    API->>DB: Save SkillManifest (owner_id, name, version, sha256)
    Agent->>DB: Start task -> load ONLY skill name + <=500c description (minimal tokens)
    Agent->>SB: sandbox_sync copies enabled skills to RO /workspace/.skills
    Agent->>Agent: Model calls read_skill(name) only when relevant -> full SKILL.md loaded
```

### 3.6 Wide Research Map-Reduce with Budget Split & `self_check` (`E7`)
```mermaid
sequenceDiagram
    participant Parent as agent_core (Parent Task)
    participant Strat as orchestration/budget_split + graph
    participant Sub as Subagents (1..K, bounded concurrency)
    participant Qual as quality/self_check + citation_check
    participant Safe as safety/pii_guard + egress_audit

    Parent->>Strat: Decompose N=50 items into DAG + shards + reserve parent synthesis budget
    Strat->>Sub: Dispatch concurrent children <= max_concurrency
    loop Per child shard
        Sub-->>Strat: Structured shard output + source URLs (failed shard isolated & reported)
    end
    Strat->>Parent: Map-Reduce Aggregator (dedupe rows, require citations) + emit WideResearchProgress
    loop Quality Self-Check (<= 2 iterations)
        Parent->>Qual: Check rubric, citations, hallucination_guard, Thai/EN consistency
        alt Gaps or uncited numbers found
            Qual-->>Parent: Revise instructions -> patch output
        else Pass
            Qual-->>Parent: Approved final artifact
        end
    end
    Parent->>Safe: Check PII/secret redaction & record egress_audit before finish
```

### 3.7 Browser CAPTCHA/Login `request_takeover` -> Signed WS Gateway -> Release (`E5`)
```mermaid
sequenceDiagram
    actor User
    participant Det as toolserver/captcha_detector
    participant Agent as agent_core (request_takeover)
    participant DB as takeover_sessions + tasks
    participant API as apps/api/routers/takeover
    participant Proxy as toolserver/novnc_proxy + input_injector

    Det->>Agent: Detect login/2FA/CAPTCHA (strictly NEVER auto-bypass)
    Agent->>DB: Create TakeoverRequest (waiting_user, timeout <= 900s) & emit TakeoverRequested
    Agent-->>User: Task pauses cleanly releasing worker execution slot
    User->>API: POST /v1/tasks/{id}/takeover/activate (owner check enforced)
    API->>DB: Transition requested -> active & mint short-TTL signed WS token
    User->>Proxy: Connect WSS via API gateway -> takeover/ws
    Proxy->>Proxy: Switch x11vnc read-only -> active + rate-limit InputEvent (drop floods)
    User->>Proxy: Solve login/CAPTCHA directly -> POST /release
    API->>DB: Transition active -> released + persist encrypted browser_profile snapshot
    API-->>Agent: Wake task loop from checkpoint to continue workflow
```

### 3.8 PDPA Export / Hard-Delete & Kill Switch Propagation (`E10`)
```mermaid
sequenceDiagram
    actor User
    actor Ops
    participant API as apps/api/routers/privacy
    participant RetW as worker/retention_worker
    participant Stores as Postgres + pgvector + S3 + Memory
    participant KS as platform/kill_switch (Redis pub/sub)
    participant Workers as All API & Worker Instances

    User->>API: POST /v1/privacy/delete (re-auth confirmed)
    API->>Stores: Check legal_hold (block if active) & record retention_job
    RetW->>Stores: Hard-delete rows, cascades, memory_chunks vectors, encrypted browser profiles, S3 objects
    RetW->>Stores: Anonymize financial/audit logs preserving invariant trail
    RetW-->>API: Job completed (audit timestamped)
    alt Emergency Kill Switch triggered by Ops
        Ops->>KS: Activate kill switch (tasks / specific tool / connectors)
        KS->>Workers: Broadcast Redis pub/sub invalidation (<= 5s SLA)
        Workers-->>API: Reject new dispatches immediately with PolicyDenied / 503
    end
```
