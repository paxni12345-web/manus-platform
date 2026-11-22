/**
 * Tool, web search, LLM, and sandbox execution contracts.
 *
 * Purpose: Mirror docs/plan/CONTRACTS.md (§§6-7) for frontend and TypeScript consumers.
 * Security invariant: WebSearchArgs intentionally omits searxng_url (admin-only config).
 */

import type {
  ApprovalId,
  ErrorCode,
  FileRef,
  JsonDict,
  Role,
  SandboxId,
  TaskId,
  UtcDateTime,
} from "./task.js";

export type RiskLevel = "low" | "medium" | "high";

export interface ToolSpec {
  name: string;
  description: string;
  json_schema: JsonDict;
  risk: RiskLevel;
  timeout_s: number;
  read_only?: boolean;
  connector_id?: string | null;
  required_scopes?: string[];
}

export interface ToolError {
  code: ErrorCode;
  message: string;
  hint: string | null;
  retryable: boolean;
}

export interface PauseSignal {
  reason: "ask_user" | "approval_required" | "takeover_required" | "connector_auth";
  question?: string | null;
  options?: string[];
  allow_free_text?: boolean;
  approval_id?: ApprovalId | null;
  action?: string | null;
  risk?: RiskLevel | null;
  expires_at?: UtcDateTime | null;
}

export interface ToolResult {
  ok: boolean;
  output: string | JsonDict;
  error: ToolError | null;
  artifacts: FileRef[];
  pause_signal?: PauseSignal | null;
}

export interface SearchResult {
  title: string;
  url: string;
  snippet: string;
  date?: string | null;
  engine?: string | null;
}

/**
 * Arguments accepted by web_search.
 * Note: SEARXNG_URL is admin-only server configuration and must NEVER appear here.
 */
export interface WebSearchArgs {
  query: string;
  num_results?: number;
  recency?: string | null;
  domains?: string[] | null;
}

export interface TextContentBlock {
  type: "text";
  text: string;
}

export interface ToolUseContentBlock {
  type: "tool_use";
  id: string;
  name: string;
  input: JsonDict;
}

export interface ToolResultContentBlock {
  type: "tool_result";
  tool_use_id: string;
  content: string | JsonDict[];
  is_error?: boolean;
}

export interface ImageContentBlock {
  type: "image";
  media_type: string;
  data_or_ref: string;
}

export type ContentBlock =
  | TextContentBlock
  | ToolUseContentBlock
  | ToolResultContentBlock
  | ImageContentBlock;

export interface LLMMessage {
  role: Role;
  content: ContentBlock[];
}

export interface LLMRequest {
  model: string;
  system: string;
  messages: LLMMessage[];
  tools: ToolSpec[];
  max_tokens: number;
  temperature: number;
  cache_breakpoints: number[];
}

export type StopReason =
  | "end_turn"
  | "tool_use"
  | "max_tokens"
  | "stop_sequence"
  | "error";

export interface Usage {
  tokens_in: number;
  tokens_out: number;
  cache_read_tokens: number;
  cache_write_tokens: number;
}

export interface LLMResponse {
  content: ContentBlock[];
  stop_reason: StopReason;
  usage: Usage;
  model?: string;
}

export type SandboxStatus =
  | "creating"
  | "ready"
  | "busy"
  | "idle"
  | "stopped"
  | "deleted";

export interface ResourceLimits {
  cpu_cores: number;
  memory_mb: number;
  disk_mb: number;
  pids_limit: number;
  cmd_timeout_s: number;
}

export interface NetworkPolicy {
  mode: "restricted_public" | "none";
  allow_domains: string[];
  deny_cidrs: string[];
}

export interface SandboxSpec {
  image: string;
  limits: ResourceLimits;
  network: NetworkPolicy;
  env?: Record<string, string>;
}

export interface SandboxInfo {
  id: SandboxId;
  task_id: TaskId;
  provider: string;
  external_id?: string;
  status: SandboxStatus;
  endpoint?: string | null;
  created_at: UtcDateTime;
  expires_at?: UtcDateTime | null;
}

export interface ExecRequest {
  command: string;
  cwd?: string;
  timeout_s?: number;
  env?: Record<string, string>;
  background?: boolean;
  session_id?: string | null;
}

export interface ExecResult {
  exit_code: number;
  stdout: string;
  stderr: string;
  duration_ms: number;
  timed_out?: boolean;
  session_id?: string | null;
}
