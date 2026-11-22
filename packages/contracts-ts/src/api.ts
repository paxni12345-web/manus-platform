/**
 * REST, SSE, queue, usage, auth, and error response DTOs.
 *
 * Purpose: Mirror docs/plan/CONTRACTS.md (§§7-9) and packages/contracts/api.py.
 * Enforces UI default locale ("th" | "en") and admin-only search configuration boundaries.
 */

import type { AnyEvent, EventType } from "./events.js";
import type {
  ApiKeyId,
  ApprovalId,
  ErrorCode,
  FileId,
  FileRef,
  JsonDict,
  Message,
  Money,
  Plan,
  Step,
  Task,
  TaskId,
  TaskStatus,
  TaskSummary,
  UserId,
  UtcDateTime,
} from "./task.js";

export type Locale = "th" | "en";
export type OAuthProvider = "google" | "github";

export interface OkResponse {
  ok: boolean;
}

export interface ErrorResponse {
  code: ErrorCode;
  message: string;
  retryable: boolean;
  hint?: string | null;
  request_id?: string | null;
  details?: JsonDict;
}

export interface HealthResponse {
  status: "ok";
  version: string;
}

export interface SearchProviderStatus {
  primary: string;
  mode: string;
  fallback_available: boolean;
}

export interface ReadinessResponse {
  status: "ready" | "degraded" | "unavailable";
  checks: Record<string, boolean>;
  search?: SearchProviderStatus | null;
}

export interface OAuthCallbackRequest {
  code: string;
  state: string;
  code_verifier: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
}

export interface UserProfileResponse {
  id: UserId;
  email: string;
  name: string;
  locale: Locale;
  plan: string;
  default_org_id?: string | null;
  created_at: UtcDateTime;
}

export interface UpdateMeRequest {
  name?: string | null;
  locale?: Locale | null;
  default_org_id?: string | null;
}

export type TaskResponse = Task;

export interface TaskDetailResponse extends Task {
  messages: Message[];
  deliverables: FileRef[];
  plan?: Plan | null;
  steps?: Step[];
}

export interface PostTaskMessageRequest {
  content?: string | null;
  attachments?: FileId[];
  approval_id?: ApprovalId | null;
  approved?: boolean | null;
}

export interface CancelTaskResponse {
  task_id: TaskId;
  status: TaskStatus;
}

export interface ReplayResponse {
  task: TaskSummary;
  events: AnyEvent[];
  files: FileRef[];
}

export interface SseEventFrame {
  id: string;
  event: EventType;
  data: AnyEvent;
}

export interface TaskFilesResponse {
  items: FileRef[];
}

export interface UploadRequest {
  filename: string;
  mime: string;
  size: number;
  sha256?: string | null;
}

export interface PresignedUploadResponse {
  file_id: FileId;
  upload_url: string;
  storage_key: string;
  expires_at: UtcDateTime;
}

export interface UploadCompleteRequest {
  sha256?: string | null;
}

export interface SignedUrl {
  url: string;
  expires_at: UtcDateTime;
}

export type UsageKind = "llm" | "tool" | "sandbox";

export interface UsageRecord {
  id?: string | null;
  user_id: UserId;
  task_id: TaskId;
  kind?: UsageKind;
  model: string | null;
  tool: string | null;
  tokens_in: number;
  tokens_out: number;
  cache_read_tokens?: number;
  cache_write_tokens?: number;
  cost_usd: Money;
  created_at?: UtcDateTime | null;
}

export interface QuotaState {
  user_id?: UserId;
  plan_name: string;
  monthly_limit_usd: Money;
  monthly_used_usd: Money;
  max_concurrent_tasks: number;
  active_tasks: number;
}

export interface CostBreakdown {
  total_usd: Money;
  per_model: Record<string, Money>;
  per_tool: Record<string, Money>;
  total_tokens_in?: number;
  total_tokens_out?: number;
}

export interface UsageResponse {
  quota: QuotaState;
  breakdown: CostBreakdown;
}

export interface CreateApiKeyRequest {
  name: string;
  scopes?: string[];
}

export interface ApiKeySummary {
  id: ApiKeyId;
  name: string;
  prefix: string;
  scopes: string[];
  created_at: UtcDateTime;
  last_used_at: UtcDateTime | null;
  revoked_at: UtcDateTime | null;
}

export interface CreateApiKeyResponse {
  api_key: ApiKeySummary;
  secret: string;
}

export interface ShareTaskRequest {
  expires_in_seconds?: number | null;
}

export interface ShareTaskResponse {
  token: string;
  share_url: string;
  expires_at: UtcDateTime | null;
}

export interface PublicShareReplayResponse {
  task: TaskSummary;
  events: AnyEvent[];
  deliverables: FileRef[];
}

export interface AdminKillResponse {
  task_id: TaskId;
  status: TaskStatus;
  killed: boolean;
}

export interface BillingWebhookEvent {
  event_id: string;
  user_id: UserId;
  plan_id: string;
  status: "active" | "past_due" | "cancelled";
}

export type QueueMessageType = "task.run" | "task.cancel" | "task.resume";

export interface QueueEnvelope {
  message_type: QueueMessageType;
  task_id: TaskId;
  idempotency_key: string;
  attempt: number;
  trace_id: string;
  payload: JsonDict;
  enqueued_at?: UtcDateTime | null;
}
