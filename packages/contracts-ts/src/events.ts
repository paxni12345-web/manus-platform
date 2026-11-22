/**
 * Event union, SSE event payloads, and type guards for all 19 EventType variants.
 *
 * Purpose: Mirror docs/plan/CONTRACTS.md (§5) and packages/contracts/events/*.
 * Provides discriminated union AnyEvent and runtime type guards for live & replay UI.
 */

import type {
  ApprovalId,
  ErrorDetail,
  EventId,
  FileRef,
  JsonDict,
  MessageId,
  Money,
  Plan,
  StepId,
  TaskId,
  UtcDateTime,
  UserId,
} from "./task.js";
import type { RiskLevel, ToolError } from "./tool.js";

export const EVENT_TYPES = [
  "task_started",
  "task_done",
  "task_failed",
  "task_cancelled",
  "budget_warning",
  "error",
  "thought",
  "plan_updated",
  "subagent_started",
  "subagent_finished",
  "tool_call",
  "tool_result",
  "terminal_output",
  "browser_frame",
  "file_created",
  "ask_user",
  "user_message",
  "approval_requested",
  "approval_resolved",
  "connector_auth_required",
  "skill_loaded",
  "memory_recalled",
  "schedule_fired",
  "takeover_requested",
  "takeover_active",
  "takeover_released",
  "wide_research_progress",
  "policy_denied",
] as const;

export type EventType = (typeof EVENT_TYPES)[number];

export interface BaseEvent<TType extends EventType = EventType, TPayload = unknown> {
  id: EventId;
  task_id: TaskId;
  seq: number;
  type: TType;
  ts: UtcDateTime;
  payload: TPayload;
}

// Lifecycle payloads (6)
export interface TaskStartedPayload {
  mode: string;
  prompt_preview?: string;
}

export interface TaskDonePayload {
  summary: string;
  deliverables: FileRef[];
  assumptions: string[];
}

export interface TaskFailedPayload {
  error: ErrorDetail;
}

export interface TaskCancelledPayload {
  reason: string;
}

export interface BudgetWarningPayload {
  pct: 80 | 95;
  spent_usd: Money;
  limit_usd: Money;
}

export interface ErrorEventPayload {
  error: ErrorDetail;
}

// Agent payloads (4)
export interface ThoughtPayload {
  delta: string | null;
  full: string | null;
}

export interface PlanUpdatedPayload {
  plan: Plan;
}

export interface SubagentStartedPayload {
  subagent_id: string;
  role: string;
  instruction: string;
}

export interface SubagentFinishedPayload {
  subagent_id: string;
  role: string;
  summary: string;
  ok: boolean;
}

// Tools & computer payloads (5)
export interface ToolCallPayload {
  step_id: StepId;
  tool: string;
  args_preview: JsonDict;
}

export interface ToolResultPayload {
  step_id: StepId;
  ok: boolean;
  output_preview: string;
  artifacts: FileRef[];
  error?: ToolError | null;
}

export interface TerminalOutputPayload {
  session_id: string;
  chunk: string;
  stream: "stdout" | "stderr";
}

export interface BrowserFramePayload {
  image_ref: string;
  url: string;
  title: string;
}

export interface FileCreatedPayload {
  file_ref: FileRef;
}

// Interaction payloads (4)
export interface AskUserPayload {
  question: string;
  options: string[];
  allow_free_text: boolean;
}

export interface UserMessagePayload {
  message_id?: MessageId | null;
  content: string;
}

export interface ApprovalRequestedPayload {
  approval_id: ApprovalId;
  action: string;
  risk: RiskLevel;
  expires_at: UtcDateTime;
}

export interface ApprovalResolvedPayload {
  approval_id: ApprovalId;
  approved: boolean;
  resolved_by: UserId;
}

// Typed event variants (19)
export type TaskStartedEvent = BaseEvent<"task_started", TaskStartedPayload>;
export type TaskDoneEvent = BaseEvent<"task_done", TaskDonePayload>;
export type TaskFailedEvent = BaseEvent<"task_failed", TaskFailedPayload>;
export type TaskCancelledEvent = BaseEvent<"task_cancelled", TaskCancelledPayload>;
export type BudgetWarningEvent = BaseEvent<"budget_warning", BudgetWarningPayload>;
export type ErrorEvent = BaseEvent<"error", ErrorEventPayload>;
export type ThoughtEvent = BaseEvent<"thought", ThoughtPayload>;
export type PlanUpdatedEvent = BaseEvent<"plan_updated", PlanUpdatedPayload>;
export type SubagentStartedEvent = BaseEvent<"subagent_started", SubagentStartedPayload>;
export type SubagentFinishedEvent = BaseEvent<"subagent_finished", SubagentFinishedPayload>;
export type ToolCallEvent = BaseEvent<"tool_call", ToolCallPayload>;
export type ToolResultEvent = BaseEvent<"tool_result", ToolResultPayload>;
export type TerminalOutputEvent = BaseEvent<"terminal_output", TerminalOutputPayload>;
export type BrowserFrameEvent = BaseEvent<"browser_frame", BrowserFramePayload>;
export type FileCreatedEvent = BaseEvent<"file_created", FileCreatedPayload>;
export type AskUserEvent = BaseEvent<"ask_user", AskUserPayload>;
export type UserMessageEvent = BaseEvent<"user_message", UserMessagePayload>;
export type ApprovalRequestedEvent = BaseEvent<"approval_requested", ApprovalRequestedPayload>;
export type ApprovalResolvedEvent = BaseEvent<"approval_resolved", ApprovalResolvedPayload>;

export type AnyEvent =
  | TaskStartedEvent
  | TaskDoneEvent
  | TaskFailedEvent
  | TaskCancelledEvent
  | BudgetWarningEvent
  | ErrorEvent
  | ThoughtEvent
  | PlanUpdatedEvent
  | SubagentStartedEvent
  | SubagentFinishedEvent
  | ToolCallEvent
  | ToolResultEvent
  | TerminalOutputEvent
  | BrowserFrameEvent
  | FileCreatedEvent
  | AskUserEvent
  | UserMessageEvent
  | ApprovalRequestedEvent
  | ApprovalResolvedEvent;

export function isEventType<T extends EventType>(
  event: AnyEvent,
  type: T,
): event is Extract<AnyEvent, { type: T }> {
  return event.type === type;
}

export const isTaskStarted = (e: AnyEvent): e is TaskStartedEvent => e.type === "task_started";
export const isTaskDone = (e: AnyEvent): e is TaskDoneEvent => e.type === "task_done";
export const isTaskFailed = (e: AnyEvent): e is TaskFailedEvent => e.type === "task_failed";
export const isTaskCancelled = (e: AnyEvent): e is TaskCancelledEvent => e.type === "task_cancelled";
export const isBudgetWarning = (e: AnyEvent): e is BudgetWarningEvent => e.type === "budget_warning";
export const isErrorEvent = (e: AnyEvent): e is ErrorEvent => e.type === "error";
export const isThought = (e: AnyEvent): e is ThoughtEvent => e.type === "thought";
export const isPlanUpdated = (e: AnyEvent): e is PlanUpdatedEvent => e.type === "plan_updated";
export const isSubagentStarted = (e: AnyEvent): e is SubagentStartedEvent => e.type === "subagent_started";
export const isSubagentFinished = (e: AnyEvent): e is SubagentFinishedEvent => e.type === "subagent_finished";
export const isToolCall = (e: AnyEvent): e is ToolCallEvent => e.type === "tool_call";
export const isToolResult = (e: AnyEvent): e is ToolResultEvent => e.type === "tool_result";
export const isTerminalOutput = (e: AnyEvent): e is TerminalOutputEvent => e.type === "terminal_output";
export const isBrowserFrame = (e: AnyEvent): e is BrowserFrameEvent => e.type === "browser_frame";
export const isFileCreated = (e: AnyEvent): e is FileCreatedEvent => e.type === "file_created";
export const isAskUser = (e: AnyEvent): e is AskUserEvent => e.type === "ask_user";
export const isUserMessage = (e: AnyEvent): e is UserMessageEvent => e.type === "user_message";
export const isApprovalRequested = (e: AnyEvent): e is ApprovalRequestedEvent => e.type === "approval_requested";
export const isApprovalResolved = (e: AnyEvent): e is ApprovalResolvedEvent => e.type === "approval_resolved";
