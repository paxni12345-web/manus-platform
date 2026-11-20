/**
 * Pure deterministic event reducer transforming SSE/replay BaseEvents into UI task state.
 *
 * Purpose: Drive both live SSE updates and timeline scrubbing replay identically without side effects.
 * Invariant: Duplicate event seq values are idempotent; out-of-order seq insertion stays deterministic.
 */

import type {
  AnyEvent, ApprovalRequestedPayload, ApprovalResolvedPayload, AskUserPayload,
  BudgetWarningPayload, ErrorDetail, FileRef, JsonDict, Plan, StepId, TaskId,
  TaskStatus, ThoughtEvent, ToolError, ToolResultEvent, UtcDateTime,
} from "@agent/contracts";

export interface TimelineMessage {
  readonly id: string;
  readonly role: "user" | "assistant" | "system";
  readonly content: string;
  readonly ts: UtcDateTime;
  readonly seq: number;
  readonly streaming?: boolean;
}

export interface ToolCallEntry {
  readonly stepId: StepId;
  readonly tool: string;
  readonly argsPreview: JsonDict;
  readonly status: "running" | "ok" | "error";
  readonly outputPreview: string;
  readonly artifacts: readonly FileRef[];
  readonly error: ToolError | null;
  readonly startedAt: UtcDateTime;
  readonly finishedAt: UtcDateTime | null;
}

export interface TerminalLine {
  readonly sessionId: string;
  readonly stream: "stdout" | "stderr";
  readonly chunk: string;
  readonly seq: number;
  readonly ts: UtcDateTime;
}

export interface BrowserFrameEntry {
  readonly imageRef: string;
  readonly url: string;
  readonly title: string;
  readonly seq: number;
  readonly ts: UtcDateTime;
}

export interface SubagentEntry {
  readonly subagentId: string;
  readonly role: string;
  readonly instruction: string;
  readonly status: "running" | "done" | "failed";
  readonly summary: string | null;
  readonly startedAt: UtcDateTime;
  readonly finishedAt: UtcDateTime | null;
}

export interface TaskCompletionInfo {
  readonly summary: string;
  readonly deliverables: readonly FileRef[];
  readonly assumptions: readonly string[];
}

export interface TaskExecutionState {
  readonly taskId: TaskId | null;
  readonly status: TaskStatus;
  readonly mode: string | null;
  readonly lastSeq: number;
  readonly seenSeqs: Readonly<Record<number, true>>;
  readonly events: readonly AnyEvent[];
  readonly messages: readonly TimelineMessage[];
  readonly streamingThought: string;
  readonly plan: Plan;
  readonly toolCalls: readonly ToolCallEntry[];
  readonly terminalLines: readonly TerminalLine[];
  readonly browserFrames: readonly BrowserFrameEntry[];
  readonly latestBrowserFrame: BrowserFrameEntry | null;
  readonly files: readonly FileRef[];
  readonly deliverables: readonly FileRef[];
  readonly subagents: readonly SubagentEntry[];
  readonly pendingAskUser: AskUserPayload | null;
  readonly pendingApproval: ApprovalRequestedPayload | null;
  readonly resolvedApprovals: readonly ApprovalResolvedPayload[];
  readonly budgetWarning: BudgetWarningPayload | null;
  readonly errors: readonly ErrorDetail[];
  readonly completion: TaskCompletionInfo | null;
  readonly cancellationReason: string | null;
}

export function createInitialTaskExecutionState(
  taskId: TaskId | null = null,
  status: TaskStatus = "queued",
): TaskExecutionState {
  return {
    taskId, status, mode: null, lastSeq: 0, seenSeqs: {}, events: [], messages: [],
    streamingThought: "", plan: { items: [] }, toolCalls: [], terminalLines: [],
    browserFrames: [], latestBrowserFrame: null, files: [], deliverables: [],
    subagents: [], pendingAskUser: null, pendingApproval: null, resolvedApprovals: [],
    budgetWarning: null, errors: [], completion: null, cancellationReason: null,
  };
}

function mergeFileRefs(existing: readonly FileRef[], incoming: readonly FileRef[]): readonly FileRef[] {
  if (incoming.length === 0) return existing;
  const next = [...existing];
  for (const file of incoming) {
    const idx = next.findIndex((item) => item.id === file.id || item.path === file.path);
    if (idx >= 0) next[idx] = file;
    else next.push(file);
  }
  return next;
}

function appendMessage(
  messages: readonly TimelineMessage[], event: AnyEvent, role: "user" | "assistant" | "system", content: string, id = event.id,
): readonly TimelineMessage[] {
  return [...messages, { id, role, content, ts: event.ts, seq: event.seq }];
}

function upsertStreamingThought(
  messages: readonly TimelineMessage[], event: AnyEvent, content: string, streaming: boolean,
): readonly TimelineMessage[] {
  const last = messages[messages.length - 1];
  if (last && last.role === "assistant" && last.streaming) {
    return [...messages.slice(0, -1), { ...last, content, ts: event.ts, seq: event.seq, streaming }];
  }
  return [...messages, { id: event.id, role: "assistant", content, ts: event.ts, seq: event.seq, streaming }];
}

function resumeIfWaiting(status: TaskStatus): TaskStatus {
  return status === "waiting_user" ? "running" : status;
}

function finalizeTerminal(base: TaskExecutionState, status: "done" | "failed" | "cancelled"): TaskExecutionState {
  return { ...base, status, streamingThought: "", pendingAskUser: null, pendingApproval: null };
}

function applyThoughtEvent(base: TaskExecutionState, event: ThoughtEvent): TaskExecutionState {
  if (event.payload.full !== null) {
    return { ...base, streamingThought: "", messages: upsertStreamingThought(base.messages, event, event.payload.full, false) };
  }
  const nextText = `${base.streamingThought}${event.payload.delta ?? ""}`;
  return { ...base, streamingThought: nextText, messages: nextText ? upsertStreamingThought(base.messages, event, nextText, true) : base.messages };
}

function applyToolResultEvent(base: TaskExecutionState, event: ToolResultEvent): TaskExecutionState {
  const files = mergeFileRefs(base.files, event.payload.artifacts);
  const status: "ok" | "error" = event.payload.ok ? "ok" : "error";
  const toolCalls = base.toolCalls.map((call) =>
    call.stepId === event.payload.step_id
      ? { ...call, status, outputPreview: event.payload.output_preview, artifacts: event.payload.artifacts, error: event.payload.error ?? null, finishedAt: event.ts }
      : call,
  );
  return { ...base, files, toolCalls };
}

function assertNever(value: never): never {
  throw new Error(`Unhandled event variant: ${JSON.stringify(value)}`);
}

function applyInOrder(state: TaskExecutionState, event: AnyEvent): TaskExecutionState {
  const base: TaskExecutionState = {
    ...state,
    taskId: state.taskId ?? event.task_id,
    lastSeq: Math.max(state.lastSeq, event.seq),
    seenSeqs: { ...state.seenSeqs, [event.seq]: true },
    events: [...state.events, event],
  };
  switch (event.type) {
    case "task_started":
      return { ...base, status: "running", mode: event.payload.mode };
    case "task_done":
      return {
        ...finalizeTerminal(base, "done"),
        files: mergeFileRefs(base.files, event.payload.deliverables),
        deliverables: mergeFileRefs(base.deliverables, event.payload.deliverables),
        completion: { summary: event.payload.summary, deliverables: event.payload.deliverables, assumptions: event.payload.assumptions },
        messages: appendMessage(base.messages, event, "assistant", event.payload.summary),
      };
    case "task_failed":
      return { ...finalizeTerminal(base, "failed"), errors: [...base.errors, event.payload.error] };
    case "task_cancelled":
      return { ...finalizeTerminal(base, "cancelled"), cancellationReason: event.payload.reason };
    case "budget_warning":
      return { ...base, budgetWarning: event.payload };
    case "error":
      return { ...base, errors: [...base.errors, event.payload.error] };
    case "thought":
      return applyThoughtEvent(base, event);
    case "plan_updated":
      return { ...base, plan: event.payload.plan };
    case "subagent_started":
      return { ...base, subagents: [...base.subagents, { subagentId: event.payload.subagent_id, role: event.payload.role, instruction: event.payload.instruction, status: "running", summary: null, startedAt: event.ts, finishedAt: null }] };
    case "subagent_finished":
      return { ...base, subagents: base.subagents.map((item) => item.subagentId === event.payload.subagent_id ? { ...item, status: event.payload.ok ? "done" : "failed", summary: event.payload.summary, finishedAt: event.ts } : item) };
    case "tool_call":
      return { ...base, toolCalls: [...base.toolCalls, { stepId: event.payload.step_id, tool: event.payload.tool, argsPreview: event.payload.args_preview, status: "running", outputPreview: "", artifacts: [], error: null, startedAt: event.ts, finishedAt: null }] };
    case "tool_result":
      return applyToolResultEvent(base, event);
    case "terminal_output":
      return { ...base, terminalLines: [...base.terminalLines, { sessionId: event.payload.session_id, stream: event.payload.stream, chunk: event.payload.chunk, seq: event.seq, ts: event.ts }] };
    case "browser_frame": {
      const frame: BrowserFrameEntry = { imageRef: event.payload.image_ref, url: event.payload.url, title: event.payload.title, seq: event.seq, ts: event.ts };
      return { ...base, browserFrames: [...base.browserFrames, frame], latestBrowserFrame: frame };
    }
    case "file_created": {
      const ref = event.payload.file_ref;
      return { ...base, files: mergeFileRefs(base.files, [ref]), deliverables: ref.is_deliverable ? mergeFileRefs(base.deliverables, [ref]) : base.deliverables };
    }
    case "ask_user":
      return { ...base, status: "waiting_user", pendingAskUser: event.payload, messages: appendMessage(base.messages, event, "assistant", event.payload.question) };
    case "user_message":
      return { ...base, status: resumeIfWaiting(base.status), pendingAskUser: null, messages: appendMessage(base.messages, event, "user", event.payload.content, event.payload.message_id ?? event.id) };
    case "approval_requested":
      return { ...base, status: "waiting_user", pendingApproval: event.payload };
    case "approval_resolved":
      return {
        ...base,
        status: resumeIfWaiting(base.status),
        pendingApproval: base.pendingApproval?.approval_id === event.payload.approval_id ? null : base.pendingApproval,
        resolvedApprovals: [...base.resolvedApprovals, event.payload],
      };
    default:
      return assertNever(event);
  }
}

/** Apply a single event idempotently, maintaining deterministic sequence ordering. */
export function applyTaskEvent(state: TaskExecutionState, event: AnyEvent): TaskExecutionState {
  if (state.seenSeqs[event.seq]) return state;
  if (event.seq > state.lastSeq) return applyInOrder(state, event);
  const sorted = [...state.events, event].sort((a, b) => a.seq - b.seq);
  let rebuilt = createInitialTaskExecutionState(state.taskId ?? event.task_id, "queued");
  for (const item of sorted) rebuilt = applyInOrder(rebuilt, item);
  return rebuilt;
}

/** Reduce an array of events deterministically into UI task execution state. */
export function reduceTaskEvents(events: readonly AnyEvent[], initialState: TaskExecutionState = createInitialTaskExecutionState()): TaskExecutionState {
  return [...events].sort((a, b) => a.seq - b.seq).reduce((acc, event) => applyTaskEvent(acc, event), initialState);
}

/** Compute deterministic replay state up through target sequence number inclusive. */
export function sliceReplayState(events: readonly AnyEvent[], upToSeq: number, initialState: TaskExecutionState = createInitialTaskExecutionState()): TaskExecutionState {
  return reduceTaskEvents(events.filter((event) => event.seq <= upToSeq), initialState);
}
