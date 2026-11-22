/**
 * Core domain, versioning, task, message, step, plan, file, and error contracts.
 *
 * Purpose: Provide TypeScript types matching docs/plan/CONTRACTS.md (§§1-4, 7-8).
 * Target for scripts/gen_ts_types.py parity checks with Python packages/contracts.
 */

export const CONTRACT_VERSION = "1.0.0" as const;

const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/;

/** Check SemVer major compatibility against CONTRACT_VERSION. */
export function isCompatible(
  clientVersion: string,
  serverVersion: string = CONTRACT_VERSION,
): boolean {
  const clientMatch = SEMVER_RE.exec(clientVersion.trim());
  const serverMatch = SEMVER_RE.exec(serverVersion.trim());
  if (!clientMatch || !serverMatch) {
    return false;
  }
  return clientMatch[1] === serverMatch[1];
}

// ULID (26 chars, lexicographically sortable) identifier aliases
export type UserId = string;
export type TaskId = string;
export type MessageId = string;
export type StepId = string;
export type EventId = string;
export type FileId = string;
export type SandboxId = string;
export type ApprovalId = string;
export type ApiKeyId = string;

/** ISO-8601 UTC datetime string. */
export type UtcDateTime = string;

/** Non-negative USD decimal string (serialized from Python Decimal). */
export type Money = string;

export type JsonDict = Record<string, unknown>;

export interface PageParams {
  cursor?: string | null;
  limit?: number;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
}

export type ErrorCode =
  | "AUTH_UNAUTHORIZED"
  | "AUTH_TOKEN_EXPIRED"
  | "AUTH_FORBIDDEN"
  | "QUOTA_EXCEEDED"
  | "QUOTA_CONCURRENT_LIMIT"
  | "RATE_LIMITED"
  | "VALIDATION_ERROR"
  | "INVALID_TRANSITION"
  | "PATH_TRAVERSAL"
  | "NOT_FOUND_TASK"
  | "NOT_FOUND_FILE"
  | "SANDBOX_UNAVAILABLE"
  | "SANDBOX_TIMEOUT"
  | "LLM_RATE_LIMITED"
  | "LLM_OVERLOADED"
  | "LLM_CONTEXT_TOO_LONG"
  | "TOOL_POLICY_DENIED"
  | "TOOL_NEEDS_APPROVAL"
  | "TOOL_TIMEOUT"
  | "CONNECTOR_AUTH_REQUIRED"
  | "CONNECTOR_TOKEN_EXPIRED"
  | "CONNECTOR_SCOPE_INSUFFICIENT"
  | "CONNECTOR_RATE_LIMITED"
  | "CONNECTOR_PROVIDER_DOWN"
  | "MCP_INVALID_CONFIG"
  | "MCP_SERVER_UNREACHABLE"
  | "MCP_TOOL_RUG_PULL"
  | "SKILL_INVALID_MANIFEST"
  | "SKILL_SIGNATURE_INVALID"
  | "SKILL_POLICY_REJECTED"
  | "MEMORY_POLICY_FORBIDDEN"
  | "MEMORY_NOT_FOUND"
  | "MEMORY_LIMIT_EXCEEDED"
  | "SCHEDULE_INVALID_EXPR"
  | "SCHEDULE_QUOTA_EXCEEDED"
  | "TRIGGER_SIGNATURE_INVALID"
  | "ORG_PERMISSION_DENIED"
  | "ORG_POLICY_CONFLICT"
  | "ORG_INVITATION_INVALID"
  | "TAKEOVER_CONFLICT"
  | "TAKEOVER_EXPIRED"
  | "TAKEOVER_RATE_LIMITED"
  | "INTERNAL_ERROR";

export const ERROR_HTTP_STATUS: Readonly<Record<ErrorCode, number>> = {
  AUTH_UNAUTHORIZED: 401,
  AUTH_TOKEN_EXPIRED: 401,
  AUTH_FORBIDDEN: 403,
  QUOTA_EXCEEDED: 402,
  QUOTA_CONCURRENT_LIMIT: 429,
  RATE_LIMITED: 429,
  VALIDATION_ERROR: 422,
  INVALID_TRANSITION: 409,
  PATH_TRAVERSAL: 422,
  NOT_FOUND_TASK: 404,
  NOT_FOUND_FILE: 404,
  SANDBOX_UNAVAILABLE: 503,
  SANDBOX_TIMEOUT: 504,
  LLM_RATE_LIMITED: 429,
  LLM_OVERLOADED: 503,
  LLM_CONTEXT_TOO_LONG: 422,
  TOOL_POLICY_DENIED: 403,
  TOOL_NEEDS_APPROVAL: 409,
  TOOL_TIMEOUT: 504,
  CONNECTOR_AUTH_REQUIRED: 401,
  CONNECTOR_TOKEN_EXPIRED: 401,
  CONNECTOR_SCOPE_INSUFFICIENT: 403,
  CONNECTOR_RATE_LIMITED: 429,
  CONNECTOR_PROVIDER_DOWN: 503,
  MCP_INVALID_CONFIG: 400,
  MCP_SERVER_UNREACHABLE: 502,
  MCP_TOOL_RUG_PULL: 409,
  SKILL_INVALID_MANIFEST: 400,
  SKILL_SIGNATURE_INVALID: 403,
  SKILL_POLICY_REJECTED: 403,
  MEMORY_POLICY_FORBIDDEN: 400,
  MEMORY_NOT_FOUND: 404,
  MEMORY_LIMIT_EXCEEDED: 413,
  SCHEDULE_INVALID_EXPR: 400,
  SCHEDULE_QUOTA_EXCEEDED: 429,
  TRIGGER_SIGNATURE_INVALID: 401,
  ORG_PERMISSION_DENIED: 403,
  ORG_POLICY_CONFLICT: 409,
  ORG_INVITATION_INVALID: 400,
  TAKEOVER_CONFLICT: 409,
  TAKEOVER_EXPIRED: 410,
  TAKEOVER_RATE_LIMITED: 429,
  INTERNAL_ERROR: 500,
};

export interface ErrorDetail {
  code: ErrorCode;
  message: string;
  retryable: boolean;
  hint?: string | null;
  details?: JsonDict | null;
}

export type TaskMode = "fast" | "deep";

export type TaskStatus =
  | "queued"
  | "running"
  | "waiting_user"
  | "done"
  | "failed"
  | "cancelled";

export const ALLOWED_TASK_TRANSITIONS: Readonly<Record<TaskStatus, readonly TaskStatus[]>> = {
  queued: ["running", "cancelled", "failed"],
  running: ["waiting_user", "done", "failed", "cancelled"],
  waiting_user: ["queued", "running", "cancelled", "failed"],
  done: [],
  failed: [],
  cancelled: [],
};

export const TERMINAL_TASK_STATUSES: readonly TaskStatus[] = [
  "done",
  "failed",
  "cancelled",
] as const;

export function isAllowedTaskTransition(from: TaskStatus, to: TaskStatus): boolean {
  return ALLOWED_TASK_TRANSITIONS[from].includes(to);
}

export interface TaskBudget {
  max_usd: Money;
  max_steps: number;
  max_seconds: number;
}

/** Default Cost Guard: $1.00 USD / 80 steps / 1800s (30 minutes). */
export const DEFAULT_TASK_BUDGET: Readonly<TaskBudget> = {
  max_usd: "1.00",
  max_steps: 80,
  max_seconds: 1800,
};

export interface CreateTaskRequest {
  prompt: string;
  attachments?: FileId[];
  mode?: TaskMode;
  budget?: TaskBudget | null;
  org_id?: string | null;
  template_id?: string | null;
}

export interface Task {
  id: TaskId;
  user_id: UserId;
  title: string;
  prompt: string;
  mode: TaskMode;
  status: TaskStatus;
  budget: TaskBudget;
  spent_usd: Money;
  sandbox_id: SandboxId | null;
  org_id?: string | null;
  template_id?: string | null;
  schedule_id?: string | null;
  trigger_id?: string | null;
  parent_task_id?: TaskId | null;
  created_at: UtcDateTime;
  finished_at: UtcDateTime | null;
}

export interface TaskSummary {
  id: TaskId;
  title: string;
  mode: TaskMode;
  status: TaskStatus;
  spent_usd: Money;
  org_id?: string | null;
  created_at: UtcDateTime;
  finished_at: UtcDateTime | null;
}

export interface FileRef {
  id: FileId;
  task_id: TaskId;
  /** Relative path under /workspace (must not start with '/' or contain '..'). */
  path: string;
  mime: string;
  size: number;
  storage_key: string;
  is_deliverable: boolean;
  sha256?: string | null;
  created_at?: UtcDateTime | null;
}

export type Role = "user" | "assistant" | "system" | "tool";

export interface AttachmentRef {
  file_id: FileId;
  name: string;
  mime: string;
  size: number;
}

export interface Message {
  id: MessageId;
  task_id: TaskId;
  role: Role;
  content: string;
  attachments: AttachmentRef[];
  created_at: UtcDateTime;
}

export type StepStatus = "pending" | "running" | "completed" | "failed" | "skipped";

export interface Step {
  id: StepId;
  task_id: TaskId;
  parent_step_id: StepId | null;
  seq: number;
  tool: string;
  args: JsonDict;
  status: StepStatus;
  result_ref: string | null;
  duration_ms: number | null;
  tokens_in: number;
  tokens_out: number;
  cost_usd: Money;
}

export type TodoStatus = "pending" | "in_progress" | "done" | "blocked";

export interface TodoItem {
  id: string;
  text: string;
  status: TodoStatus;
}

/** Task execution plan; backend enforces at most one item with status "in_progress". */
export interface Plan {
  items: TodoItem[];
}
