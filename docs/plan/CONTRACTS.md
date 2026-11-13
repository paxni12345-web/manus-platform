# CONTRACTS — ข้อมูลกลาง, Schemas, Events, API & Queue Versioning

> **เอกสารแผน Stage 1 (`CONTRACTS.md`)** · สอดคล้องกับ `packages/contracts/*` (Python) และ `packages/contracts-ts/*` (`@agent/contracts`)
> กฎ: ทุกโมดูลต้องใช้ types จาก `packages/contracts` เท่านั้น · ฝั่ง TypeScript สร้างอัตโนมัติด้วย `scripts/gen_ts_types.py` (ห้ามแก้มือ)

---

## 1. Contract Versioning (`packages/contracts/version.py`)

- `CONTRACT_VERSION = "1.0.0"` (SemVer `MAJOR.MINOR.PATCH`)
- `is_compatible(client_version: str) -> bool`:
  - **Major mismatch** (`client_major != server_major`) → `False`
  - **Additive-only in Minor** (`1.1.0` เพิ่ม optional field หรือ enum member ใหม่โดย client อ่านแบบ forward-tolerant) → `True`
  - **ห้าม** ลบ/เปลี่ยนชื่อ field หรือเปลี่ยนความหมายเดิมโดยไม่ bump `MAJOR`

---

## 2. Common Types (`packages/contracts/common.py`)

- **ID NewTypes (ULID 26 chars, lexicographically sortable)**:
  `UserId`, `TaskId`, `MessageId`, `StepId`, `EventId`, `FileId`, `SandboxId`, `ApprovalId`, `ApiKeyId`
- **`UtcDateTime`**: `AwareDatetime` บังคับ timezone UTC (ISO-8601)
- **`Money`**: `Decimal` (`max_digits=12, decimal_places=6`, non-negative USD) — **ปฏิเสธ `float`** เพื่อป้องกัน rounding error
- **`PageParams`**: `cursor: str | None = None`, `limit: int = Field(default=20, ge=1, le=100)`
- **`Page[T]`**: `items: list[T]`, `next_cursor: str | None`, `has_more: bool`
- **`JsonDict`**: `dict[str, Any]`

---

## 3. Task & State Transitions (`packages/contracts/task.py`)

- **`TaskMode`**: `fast | deep`
- **`TaskStatus`**: `queued | running | waiting_user | done | failed | cancelled`
- **Allowed Transitions (`ALLOWED_TASK_TRANSITIONS`)**:
  - `queued` → `{running, cancelled, failed}`
  - `running` → `{waiting_user, done, failed, cancelled}`
  - `waiting_user` → `{queued, running, cancelled, failed}`
  - `done | failed | cancelled` → `set()` (terminal states)
- **`TaskBudget`**: `max_usd: Money = Decimal("1.00")`, `max_steps: int = 80`, `max_seconds: int = 1800` (30 นาที) — ค่าเริ่มต้น Cost Guard (`$1.00 / 30 min / 80 steps`; เตือนที่ `80%` / `95%` และหยุดเมื่อครบ `100%`; ทุกค่า > 0)
- **`CreateTaskRequest`**: `prompt: str (1..50_000 chars)`, `attachments: list[FileId] = []`, `mode: TaskMode = TaskMode.fast`, `budget: TaskBudget | None = None`
- **`Task`**: `id: TaskId`, `user_id: UserId`, `title: str`, `prompt: str`, `mode: TaskMode`, `status: TaskStatus`, `budget: TaskBudget`, `spent_usd: Money`, `sandbox_id: SandboxId | None`, `created_at: UtcDateTime`, `finished_at: UtcDateTime | None`

---

## 4. Messages, Steps & Plan (`message.py`, `step.py`, `plan.py`)

- **`Role`**: `user | assistant | system | tool`
- **`AttachmentRef`**: `file_id: FileId`, `name: str`, `mime: str`, `size: int`
- **`Message`**: `id: MessageId`, `task_id: TaskId`, `role: Role`, `content: str`, `attachments: list[AttachmentRef]`, `created_at: UtcDateTime`
- **`StepStatus`**: `pending | running | completed | failed | skipped`
- **`Step`**: `id: StepId`, `task_id: TaskId`, `parent_step_id: StepId | None`, `seq: int (>=1)`, `tool: str`, `args: JsonDict`, `status: StepStatus`, `result_ref: str | None`, `duration_ms: int | None`, `tokens_in: int = 0`, `tokens_out: int = 0`, `cost_usd: Money = Decimal("0")`
- **`TodoStatus`**: `pending | in_progress | done | blocked`
- **`TodoItem`**: `id: str`, `text: str`, `status: TodoStatus`
- **`Plan`**: `items: list[TodoItem]` — **Validator**: จำนวน item ที่ `status == "in_progress"` ต้อง `<= 1` เสมอ

---

## 5. Event Union & SSE Schema (`packages/contracts/events/*`)

- **`EventType` enum (ครบทุกชนิด)**:
  - Lifecycle: `task_started`, `task_done`, `task_failed`, `task_cancelled`, `budget_warning`, `error`
  - Agent: `thought`, `plan_updated`, `subagent_started`, `subagent_finished`
  - Tools & Computer: `tool_call`, `tool_result`, `terminal_output`, `browser_frame`, `file_created`
  - Interaction: `ask_user`, `user_message`, `approval_requested`, `approval_resolved`
- **`BaseEvent`**: `id: EventId`, `task_id: TaskId`, `seq: int (>=1)`, `type: EventType`, `ts: UtcDateTime`, `payload: BaseModel`
- **Payloads สำคัญ**:
  - `TaskDone`: `summary: str`, `deliverables: list[FileRef]`, `assumptions: list[str]`
  - `BudgetWarning`: `pct: int (80|95)`, `spent_usd: Money`, `limit_usd: Money`
  - `Thought`: `delta: str | None`, `full: str | None`
  - `PlanUpdated`: `plan: Plan`
  - `ToolCall`: `step_id: StepId`, `tool: str`, `args_preview: JsonDict`
  - `ToolResult`: `step_id: StepId`, `ok: bool`, `output_preview: str (<= 4096 chars)`, `artifacts: list[FileRef]`
  - `TerminalOutput`: `session_id: str`, `chunk: str`, `stream: Literal["stdout", "stderr"]`
  - `BrowserFrame`: `image_ref: str`, `url: str`, `title: str`
  - `AskUser`: `question: str`, `options: list[str]`, `allow_free_text: bool`
  - `ApprovalRequested`: `approval_id: ApprovalId`, `action: str`, `risk: RiskLevel`, `expires_at: UtcDateTime`
  - `ApprovalResolved`: `approval_id: ApprovalId`, `approved: bool`, `resolved_by: UserId`
- **`parse_event(data: dict) -> AnyEvent`**: discriminator ด้วย `type`; ไม่รู้จัก → `UnknownEventError`
- **SSE Wire Frame**:
  ```
  id: <seq>
  event: <type>
  data: <json serialized BaseEvent>
  ```

---

## 6. Tools, Protocol Ports & LLM (`tool.py`, `llm.py`)

- **`RiskLevel`**: `low | medium | high`
- **`ToolSpec`**: `name: str`, `description: str`, `json_schema: JsonDict`, `risk: RiskLevel`, `timeout_s: int`, `read_only: bool = False`
- **`ToolError`**: `code: ErrorCode`, `message: str`, `hint: str | None`, `retryable: bool`
- **`ToolResult`**: `ok: bool`, `output: str | JsonDict = ""`, `error: ToolError | None = None`, `artifacts: list[FileRef] = []`, `pause_signal: PauseSignal | None = None` — **Validator**: `ok == False` ต้องมี `error`
- **Dependency-Inversion Protocol Ports** (อยู่ใน `contracts/tool.py` เพื่อให้ `tools` ไม่ import `agent_core` และ `security`/`llm` ไม่ import `db`):
  - `EventEmitterPort`: `async def emit(task_id: TaskId, event_type: EventType, payload: JsonDict) -> None`
  - `PlanPort`: `async def update_plan(task_id: TaskId, items: list[TodoItem]) -> Plan`
  - `SubagentPort`: `async def spawn(role: str, instruction: str, tools: list[str] | None, max_steps: int | None) -> SubagentOutcome`
  - `FinishPort`: `async def validate_and_finalize(task_id: TaskId, summary: str, deliverables: list[DeliverableSpec], assumptions: list[str]) -> FinishValidation`
  - `AuditSink`: `async def record(actor: str, action: str, target: str, meta: JsonDict, ip: str | None) -> None`
  - `UsageSink`: `async def record_usage(record: UsageRecord) -> None`
- **LLM Contracts (`llm.py`)**:
  - `ContentBlock`: discriminated union (`text`, `tool_use(id, name, input)`, `tool_result(tool_use_id, content, is_error)`, `image(media_type, data_or_ref)`)
  - `LLMMessage`: `role`, `content: list[ContentBlock]` (invariant: ทุก `tool_result` ต้องจับคู่ `tool_use.id`)
  - `LLMRequest`: `model: str`, `system: str`, `messages: list[LLMMessage]`, `tools: list[ToolSpec]`, `max_tokens: int`, `temperature: float`, `cache_breakpoints: list[int]`
  - `Usage`: `tokens_in: int`, `tokens_out: int`, `cache_read_tokens: int`, `cache_write_tokens: int`
  - `StopReason`: `end_turn | tool_use | max_tokens | stop_sequence | error`
- **Web Search Contracts (`packages/tools/web/search_providers/base.py`, `packages/tools/web_search/schema.py`, `packages/config/settings.py`)**:
  - **`SearchResult`**: `title: str`, `url: str`, `snippet: str`, `date: str | None = None`, `engine: str | None = None` (ผลลัพธ์ต้องถูกห่อด้วย `<tool_result untrusted="true">` ก่อนเข้า LLM)
  - **`SearchProvider` Protocol**: `async def search(query: str, *, num_results: int = 10, lang: str | None = None, categories: str | None = None, recency: str | None = None, domains: list[str] | None = None) -> list[SearchResult]`
  - **`WebSearchArgs`**: `query: str`, `num_results: int = 5 (1..10)`, `recency: str | None = None`, `domains: list[str] | None = None` (`ToolSpec risk=low`, `read_only=True`)
  - **Security & Priority Invariant**:
    - Primary provider: `SearxngSearchProvider` (`packages/tools/web/search_providers/searxng.py`) เรียก `{SEARXNG_URL}/search?format=json` (ตั้งค่า `SEARXNG_LANG`, `SEARXNG_CATEGORIES` จาก config)
    - **`SEARXNG_URL` เป็น admin-only config เท่านั้น** — ห้ามมี field `searxng_url` หรือ endpoint override ใน `WebSearchArgs`, API request, หรือ sandbox env/secrets เด็ดขาด
    - Fallback & Orchestration (`packages/tools/web_search/tool.py`): ไล่ `SearchProvider` chain `searxng` (`searxng.py`) → `brave` (`brave.py`) → `tavily` (`tavily.py`) → `serper` (`serper.py`) และมี optional DuckDuckGo (`ddg`) fallback ใน `web_search/tool.py` เมื่อ SearXNG ไม่ได้ตั้งค่า/ล่มและไม่มี paid API key; หาก `format=json` ถูกปิดบน SearXNG ต้องคืน error ชัดเจน (ไม่ล้มเหลวเงียบ)

---

## 7. Sandbox, Files, Checkpoint, Usage & Queue (`sandbox.py`, `files.py`, `checkpoint.py`, `usage.py`, `queue.py`)

- **`ResourceLimits`**: `cpu_cores: float (>0)`, `memory_mb: int (>0)`, `disk_mb: int (>0)`, `pids_limit: int (>0)`, `cmd_timeout_s: int (>0)`
- **`NetworkPolicy`**: `mode: Literal["restricted_public", "none"]`, `allow_domains: list[str]`, `deny_cidrs: list[str]` (default รวม RFC1918 + `169.254.0.0/16` + loopback + IPv6 ULA)
- **`SandboxSpec` / `SandboxInfo` / `SandboxStatus`**: `creating | ready | busy | idle | stopped | deleted`
- **`SandboxProvider` Protocol & Default (`packages/sandbox/providers/base.py`, `packages/config/settings.py`)**:
  - Interface: `create / start / stop / delete / exec_raw / get_endpoint / list`
  - Default: `SANDBOX_PROVIDER="docker"` (`DockerProvider` แบบ hardened: non-root, `cap_drop=ALL`, `seccomp.json`, read-only rootfs, `NetworkPolicy` แยก) สำหรับ local/dev/MVP; remote providers (`e2b`, `fly`) คงเป็น optional plugins ภายหลัง (ไม่บังคับใน MVP) และมี non-Docker fallback note สำหรับ Lightning AI Studio
- **`FileRef`**: `id: FileId`, `task_id: TaskId`, `path: str` (relative under `/workspace`, reject `..`/leading `/`), `mime: str`, `size: int`, `storage_key: str`, `is_deliverable: bool`
- **`Checkpoint`**: `task_id: TaskId`, `step_seq: int`, `state_version: int = 1`, `state: AgentStateSnapshot` + migration chain `migrate_checkpoint(raw)`
- **`UsageRecord` / `QuotaState` / `CostBreakdown`**: per-model & per-tool USD summation
- **`QueueEnvelope`**: `message_type: Literal["task.run", "task.cancel", "task.resume"]`, `task_id: TaskId`, `idempotency_key: str` (required non-empty), `attempt: int (>=1)`, `trace_id: str`, `payload: JsonDict`

---

## 8. Error Taxonomy (`packages/contracts/errors.py`)

| Prefix / ErrorCode | HTTP Status | Retryable | ตัวอย่างการใช้งาน |
|---|---:|:---:|---|
| `AUTH_UNAUTHORIZED`, `AUTH_TOKEN_EXPIRED`, `AUTH_FORBIDDEN` | 401 / 403 | No | JWT/API key ไม่ถูกต้อง, หมดอายุ, สิทธิ์ admin ไม่พอ |
| `QUOTA_EXCEEDED`, `QUOTA_CONCURRENT_LIMIT`, `RATE_LIMITED` | 402 / 429 | Conditional | เกินงบรายเดือน, task พร้อมกันเต็ม, rate limit |
| `VALIDATION_ERROR`, `INVALID_TRANSITION`, `PATH_TRAVERSAL` | 422 / 409 | No | Schema ผิด, transition ผิดกฎ, path นอก `/workspace` |
| `NOT_FOUND_TASK`, `NOT_FOUND_FILE` | 404 | No | ไม่พบงานหรือข้าม tenant (IDOR ซ่อนเป็น 404) |
| `SANDBOX_UNAVAILABLE`, `SANDBOX_TIMEOUT` | 503 / 504 | Yes | Sandbox ไม่ ready หรือ exec เกิน timeout |
| `LLM_RATE_LIMITED`, `LLM_OVERLOADED`, `LLM_CONTEXT_TOO_LONG` | 429 / 503 / 422 | Yes (ยกเว้น context) | Fallback ไปโมเดลสำรอง หรือ trigger compaction |
| `TOOL_POLICY_DENIED`, `TOOL_NEEDS_APPROVAL`, `TOOL_TIMEOUT` | 403 / 409 / 504 | TOOL_TIMEOUT=Yes | SSRF/command blocked, รอ approval, timeout |
| `INTERNAL_ERROR` | 500 | No | Unhandled error (ไม่เปิดเผย stack trace) |

---

## 9. REST & SSE Endpoints Summary (`packages/contracts/api.py`)

> **Auth & Locale Policy**: Multi-user + OAuth (Google/GitHub PKCE) + Quota บังคับใช้ตั้งแต่เริ่มต้น โดย `DEV_SINGLE_USER_BYPASS=true` อนุญาตเฉพาะ Phase 1 CLI (`apps/cli`) และ local dev เท่านั้น · UI & User locale ค่าเริ่มต้นคือ `th` (สลับ `en` ได้)

| Method & Path | Auth | Request / Response หลัก |
|---|---|---|
| `GET /healthz`, `GET /readyz` | Public | Liveness / Readiness (`db, redis, s3` + search provider mode status) |
| `POST /v1/auth/oauth/{provider}/callback`, `POST /v1/auth/refresh`, `POST /v1/auth/logout` | Public / Cookie | Google/GitHub PKCE → httpOnly cookies + access token (multi-user enforced in prod) |
| `GET /v1/me`, `PATCH /v1/me` | User | โปรไฟล์ + locale (ค่าเริ่มต้น `th`, สลับ `en` ได้) + preferences |
| `POST /v1/tasks` | User | `CreateTaskRequest` → `201 TaskResponse` |
| `GET /v1/tasks` | User | Keyset pagination `Page[TaskSummary]` |
| `GET /v1/tasks/{id}` | User | `TaskDetailResponse` + deliverables |
| `POST /v1/tasks/{id}/messages` | User | แทรกข้อความ / ตอบ `ask_user` / แก้ `approval` |
| `POST /v1/tasks/{id}/cancel` | User | ยกเลิกงาน |
| `GET /v1/tasks/{id}/events` | User | `text/event-stream` (`Last-Event-ID`, heartbeat 15s) |
| `GET /v1/tasks/{id}/files`, `GET /v1/files/{file_id}`, `POST /v1/tasks/{id}/files/zip` | User | รายการไฟล์ + signed download URL |
| `POST /v1/uploads`, `POST /v1/uploads/{id}/complete` | User | Presigned upload URL + security scan |
| `GET /v1/tasks/{id}/replay` | User | Timeline events + frames index |
| `GET /v1/usage` | User | QuotaState + CostBreakdown |
| `POST /v1/api-keys`, `GET /v1/api-keys`, `DELETE /v1/api-keys/{id}` | User | จัดการ API keys (แสดง secret ครั้งเดียว) |
| `POST /v1/tasks/{id}/share`, `GET /v1/share/{token}` | User / Public token | Replay แบบอ่านอย่างเดียว |
| `GET /v1/admin/tasks`, `GET /v1/admin/sandboxes`, `POST /v1/admin/tasks/{id}/kill` | Admin | Operational kill switch & inspection |
| `POST /v1/webhooks/billing` | Signed Webhook | Billing plan update (idempotent) |
