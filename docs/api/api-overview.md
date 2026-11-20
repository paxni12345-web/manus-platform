# API Overview (REST & SSE)

**Contract Version**: `1.0.0` (`packages/contracts/version.py`, `@agent/contracts`)
**Schema Source of Truth**: `packages/contracts/api.py`, `packages/contracts/errors.py`, `packages/contracts/events/*.py`

---

## 1. Conventions & Defaults

- **Base URL**: `API_BASE_URL` (local dev: `http://localhost:8000`, versioned routes under `/v1`).
- **Identifiers**: 26-character lexicographically sortable ULIDs (`TaskId`, `UserId`, `FileId`, `ApprovalId`, `ApiKeyId`, etc.).
- **Timestamps**: UTC ISO-8601 (`UtcDateTime`).
- **Monetary Values (`Money`)**: String-encoded `Decimal` USD (`max_digits=12, decimal_places=6`, e.g., `"1.00"`). Float numbers are rejected by contracts.
- **Locale**: Default UI and user profile locale is **`th`** (`DEFAULT_LOCALE=th`), switchable to **`en`** via `PATCH /v1/me`.
- **Cost Guard Default**: Every task defaults to **`$1.00 USD` / `80 steps` / `1800s (30 min)`** (`TaskBudget`), emitting `budget_warning` at `80%` and `95%` and halting cleanly at `100%`.

---

## 2. Authentication & Authorization

Multi-user authentication and tenant quotas are enforced from the start (ADR-008):

1. **OAuth 2.0 PKCE (Web UI)**:
   - Supported providers: `google`, `github`.
   - `POST /v1/auth/oauth/{provider}/callback` exchanges `{ code, state, code_verifier }` for a short-lived Bearer JWT (`access_token`, TTL `900s`) plus an `httpOnly` refresh cookie (TTL `2592000s`).
   - Rotate via `POST /v1/auth/refresh` (with refresh-reuse detection) and revoke via `POST /v1/auth/logout`.
2. **Programmatic API Keys**:
   - Mint via `POST /v1/api-keys` (plaintext `secret` is returned **once**; only prefix + hash are stored).
   - Authenticate requests with `Authorization: Bearer <api_key>` (default scopes: `["tasks:read", "tasks:write"]`).
3. **Dev Bypass (`DEV_SINGLE_USER_BYPASS=true`)**:
   - Permitted **only** for Phase 1 CLI (`apps/cli`) and local development (`APP_ENV=development|test`).
   - Startup validation (`packages/config/settings.py`) raises an error and refuses to boot if `DEV_SINGLE_USER_BYPASS=true` when `APP_ENV` is `staging` or `production`.

---

## 3. Endpoint Reference

| Method & Path | Auth | Request / Purpose | Response DTO |
|---|---|---|---|
| `GET /healthz` | Public | Liveness check | `HealthResponse` (`status`, `version`) |
| `GET /readyz` | Public | Dependency checks (`db`, `redis`, `s3`) + public search mode status (never exposes `SEARXNG_URL`) | `ReadinessResponse` |
| `POST /v1/auth/oauth/{provider}/callback` | Public | OAuth PKCE exchange (`google` \| `github`) | `AuthTokenResponse` + httpOnly cookie |
| `POST /v1/auth/refresh` | Cookie | Refresh access token | `AuthTokenResponse` |
| `POST /v1/auth/logout` | User | Revoke refresh session | `OkResponse` |
| `GET /v1/me` | User | Current profile, plan, locale (`th` \| `en`) | `UserProfileResponse` |
| `PATCH /v1/me` | User | Update `name` or `locale` (`th` \| `en`) | `UserProfileResponse` |
| `POST /v1/tasks` | User | Create & enqueue task (`prompt`, `attachments`, `mode=fast\|deep`, optional `budget`) | `201 TaskResponse` |
| `GET /v1/tasks` | User | Cursor-paginated task list (`cursor`, `limit=1..100`) | `Page[TaskSummary]` |
| `GET /v1/tasks/{id}` | User | Task metadata, messages, and deliverables | `TaskDetailResponse` |
| `POST /v1/tasks/{id}/messages` | User | Inject follow-up message, answer `ask_user`, or resolve `approval_id` | `OkResponse` |
| `POST /v1/tasks/{id}/cancel` | User | Cooperatively cancel task & clean up sandbox | `CancelTaskResponse` |
| `GET /v1/tasks/{id}/events` | User | Real-time SSE stream (`Last-Event-ID` backfill + live Pub/Sub) | `text/event-stream` |
| `GET /v1/tasks/{id}/replay` | User | Full timeline events + file index | `ReplayResponse` |
| `GET /v1/tasks/{id}/files` | User | List workspace & deliverable files | `TaskFilesResponse` |
| `GET /v1/files/{file_id}` | User | Get time-limited signed download URL | `SignedUrl` |
| `POST /v1/tasks/{id}/files/zip` | User | Bundle deliverables and return signed URL | `SignedUrl` |
| `POST /v1/uploads` | User | Request presigned object-storage upload URL | `PresignedUploadResponse` |
| `POST /v1/uploads/{id}/complete` | User | Verify SHA-256 & run malware/mime/zip-bomb scan (`upload_scanner`) | `FileRef` |
| `GET /v1/usage` | User | Monthly quota status & per-model/per-tool USD breakdown | `UsageResponse` |
| `POST /v1/api-keys` | User | Create scoped API key (`secret` shown once) | `CreateApiKeyResponse` |
| `GET /v1/api-keys` | User | List user's API key metadata | `list[ApiKeySummary]` |
| `DELETE /v1/api-keys/{id}` | User | Revoke API key | `OkResponse` |
| `POST /v1/tasks/{id}/share` | User | Mint read-only public replay link | `ShareTaskResponse` |
| `GET /v1/share/{token}` | Public token | Read-only task replay & deliverables | `PublicShareReplayResponse` |
| `GET /v1/admin/tasks` | Admin | Inspect cluster tasks | `Page[TaskSummary]` |
| `GET /v1/admin/sandboxes` | Admin | Inspect active/idle/orphan sandboxes | `list[SandboxInfo]` |
| `POST /v1/admin/tasks/{id}/kill` | Admin | Force-kill task & destroy sandbox | `AdminKillResponse` |
| `POST /v1/webhooks/billing` | Signed HMAC | Idempotent subscription plan update (`BillingWebhookEvent`) | `OkResponse` |

> [!IMPORTANT]
> **Search Security Boundary**: `POST /v1/tasks` accepts no `searxng_url` or search endpoint configuration. `SEARXNG_URL` is strictly server-side admin configuration; `GET /readyz` exposes only `{ primary, mode, fallback_available }`.

---

## 4. Error Envelope & Taxonomy

All `4xx`/`5xx` errors return `ErrorResponse` (`packages/contracts/api.py`, `errors.py`) without leaking stack traces or secrets:

```json
{
  "code": "RATE_LIMITED",
  "message": "Rate limit exceeded for user",
  "retryable": true,
  "hint": "Retry after the interval specified in Retry-After.",
  "request_id": "req_01J...",
  "details": {}
}
```

| `ErrorCode` | HTTP | Retryable | Trigger |
|---|---:|:---:|---|
| `AUTH_UNAUTHORIZED`, `AUTH_TOKEN_EXPIRED` | 401 | No | Missing/invalid/expired JWT or API key |
| `AUTH_FORBIDDEN` | 403 | No | Non-admin calling `/v1/admin/*` or insufficient scope |
| `QUOTA_EXCEEDED` | 402 | No | Monthly USD plan quota exhausted |
| `QUOTA_CONCURRENT_LIMIT`, `RATE_LIMITED` | 429 | Yes | Active task concurrency or sliding-window limit hit (`Retry-After`) |
| `VALIDATION_ERROR`, `PATH_TRAVERSAL` | 422 | No | Invalid schema or path outside `/workspace` |
| `INVALID_TRANSITION` | 409 | No | Illegal `TaskStatus` state change |
| `NOT_FOUND_TASK`, `NOT_FOUND_FILE` | 404 | No | Missing resource or cross-tenant access (anti-IDOR) |
| `SANDBOX_UNAVAILABLE` / `SANDBOX_TIMEOUT` | 503 / 504 | Yes | Sandbox provisioning failed or command timed out |
| `LLM_RATE_LIMITED` / `LLM_OVERLOADED` | 429 / 503 | Yes | Upstream LLM throttled or unavailable |
| `LLM_CONTEXT_TOO_LONG` | 422 | No | Prompt exceeded model context window |
| `TOOL_POLICY_DENIED` | 403 | No | SSRF, blocked shell command, or security guard denial |
| `TOOL_NEEDS_APPROVAL` | 409 | No | High-risk action paused pending approval |
| `TOOL_TIMEOUT` | 504 | Yes | Tool execution exceeded timeout |
| `INTERNAL_ERROR` | 500 | No | Unhandled server error |

---

## 5. `curl` Examples

### 1. Health & Readiness

```bash
curl -fsS http://localhost:8000/healthz
curl -fsS http://localhost:8000/readyz
```

### 2. Upload an Attachment (Presigned Flow)

```bash
# Step 1: Request presigned upload URL
UPLOAD_JSON=$(curl -fsS -X POST http://localhost:8000/v1/uploads \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"filename":"sales.csv","mime":"text/csv","size":1024}')
FILE_ID=$(echo "$UPLOAD_JSON" | jq -r .file_id)
UPLOAD_URL=$(echo "$UPLOAD_JSON" | jq -r .upload_url)

# Step 2: PUT raw bytes to S3/MinIO presigned URL
curl -fsS -X PUT "$UPLOAD_URL" -H "Content-Type: text/csv" --data-binary @sales.csv

# Step 3: Complete & scan upload
curl -fsS -X POST "http://localhost:8000/v1/uploads/${FILE_ID}/complete" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}'
```

### 3. Create a Task & Stream SSE Events

```bash
TASK_JSON=$(curl -fsS -X POST http://localhost:8000/v1/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "สรุปยอดขายจากไฟล์แนบเป็นกราฟและรายงาน PDF",
    "attachments": ["'"$FILE_ID"'"],
    "mode": "fast",
    "budget": {"max_usd": "1.00", "max_steps": 80, "max_seconds": 1800}
  }')
TASK_ID=$(echo "$TASK_JSON" | jq -r .id)

# Stream live SSE events (reconnect safely using Last-Event-ID)
curl -N "http://localhost:8000/v1/tasks/${TASK_ID}/events" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Accept: text/event-stream" \
  -H "Last-Event-ID: 1"
```

### 4. Answer `ask_user` or Resolve an `approval_requested` Gate

```bash
# Send follow-up text or answer ask_user
curl -fsS -X POST "http://localhost:8000/v1/tasks/${TASK_ID}/messages" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content": "เน้นตลาดกลุ่ม B2B ในประเทศไทย"}'

# Approve a high-risk action (e.g., deploy_site)
curl -fsS -X POST "http://localhost:8000/v1/tasks/${TASK_ID}/messages" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"approval_id": "01J...", "approved": true}'
```

### 5. Download Deliverables, Check Usage & Cancel

```bash
curl -fsS "http://localhost:8000/v1/tasks/${TASK_ID}/files" -H "Authorization: Bearer $TOKEN"
curl -fsS "http://localhost:8000/v1/usage" -H "Authorization: Bearer $TOKEN"
curl -fsS -X POST "http://localhost:8000/v1/tasks/${TASK_ID}/cancel" -H "Authorization: Bearer $TOKEN"
```

---

## 6. SSE Wire Format & All 19 `EventType` Schemas

### Wire Protocol

`GET /v1/tasks/{id}/events` backfills persisted events from PostgreSQL (`seq > Last-Event-ID`) and seamlessly bridges live events from Redis Pub/Sub without gaps or duplicates. Keepalive comment frames (`: heartbeat\n\n`) are emitted every `15s`.

```text
id: 14
event: tool_call
data: {"id":"01J...","task_id":"01J...","seq":14,"type":"tool_call","ts":"2026-11-13T16:00:00Z","payload":{"step_id":"01J...","tool":"web_search","args_preview":{"query":"AI news"}}}

```

### Canonical Event Catalog (19 Types)

| Category | `EventType` | Key `payload` Fields (`packages/contracts/events/*.py`) |
|---|---|---|
| **Lifecycle (6)** | `task_started` | `mode`, `prompt_preview` |
| | `task_done` | `summary`, `deliverables: FileRef[]`, `assumptions: string[]` |
| | `task_failed` | `error: ErrorDetail` |
| | `task_cancelled` | `reason` |
| | `budget_warning` | `pct` (`80 \| 95`), `spent_usd`, `limit_usd` |
| | `error` | `error: ErrorDetail` (non-fatal notice) |
| **Agent (4)** | `thought` | `delta \| null`, `full \| null` |
| | `plan_updated` | `plan: { items: [{ id, text, status }] }` (`<= 1` `in_progress`) |
| | `subagent_started` | `subagent_id`, `role`, `instruction` |
| | `subagent_finished` | `subagent_id`, `role`, `summary`, `ok` |
| **Tools & Computer (5)** | `tool_call` | `step_id`, `tool`, `args_preview` |
| | `tool_result` | `step_id`, `ok`, `output_preview` (`<= 4096` chars), `artifacts: FileRef[]`, `error \| null` |
| | `terminal_output` | `session_id`, `chunk`, `stream` (`stdout \| stderr`) |
| | `browser_frame` | `image_ref`, `url`, `title` |
| | `file_created` | `file_ref: FileRef` |
| **Interaction (4)** | `ask_user` | `question`, `options: string[]`, `allow_free_text` |
| | `user_message` | `message_id \| null`, `content` |
| | `approval_requested` | `approval_id`, `action`, `risk` (`low \| medium \| high`), `expires_at` |
| | `approval_resolved` | `approval_id`, `approved`, `resolved_by` |
