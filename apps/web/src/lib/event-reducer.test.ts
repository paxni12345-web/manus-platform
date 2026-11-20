/**
 * Unit tests for event-reducer covering all 19 EventTypes, idempotency, ordering, and replay.
 *
 * Purpose: Guarantee pure deterministic SSE/replay state reduction regardless of arrival order.
 * Validates timeline/plan/tool/terminal/browser/files/subagent/approval/budget/error transitions.
 */

import type { AnyEvent, FileRef } from "@agent/contracts";
import { describe, expect, it } from "vitest";

import {
  applyTaskEvent,
  createInitialTaskExecutionState,
  reduceTaskEvents,
  sliceReplayState,
} from "./event-reducer";

const TASK_ID = "01JTASK000000000000000001";

function ev<TType extends AnyEvent["type"]>(
  seq: number,
  type: TType,
  payload: Extract<AnyEvent, { type: TType }>["payload"],
): Extract<AnyEvent, { type: TType }> {
  return {
    id: `01JEV${String(seq).padStart(21, "0")}`,
    task_id: TASK_ID,
    seq,
    type,
    ts: `2026-11-13T00:00:${String(seq).padStart(2, "0")}Z`,
    payload,
  } as Extract<AnyEvent, { type: TType }>;
}

const sampleFile: FileRef = {
  id: "01JFILE000000000000000001",
  task_id: TASK_ID,
  path: "reports/summary.md",
  mime: "text/markdown",
  size: 512,
  storage_key: "tasks/1/reports/summary.md",
  is_deliverable: true,
};

function buildFullSuccessTimeline(): AnyEvent[] {
  return [
    ev(1, "task_started", { mode: "deep", prompt_preview: "วิเคราะห์ข้อมูล" }),
    ev(2, "thought", { delta: "กำลัง", full: null }),
    ev(3, "thought", { delta: "คิด", full: null }),
    ev(4, "thought", { delta: null, full: "กำลังคิดแผนการทำงาน" }),
    ev(5, "plan_updated", {
      plan: { items: [{ id: "step-1", text: "ค้นหาข้อมูล", status: "in_progress" }] },
    }),
    ev(6, "subagent_started", { subagent_id: "sub-1", role: "researcher", instruction: "Fetch docs" }),
    ev(7, "tool_call", { step_id: "st-1", tool: "shell_exec", args_preview: { cmd: "ls -la" } }),
    ev(8, "terminal_output", { session_id: "term-1", chunk: "total 12\n", stream: "stdout" }),
    ev(9, "browser_frame", { image_ref: "frames/1.png", url: "https://example.com", title: "Example" }),
    ev(10, "file_created", { file_ref: sampleFile }),
    ev(11, "tool_result", { step_id: "st-1", ok: true, output_preview: "ok", artifacts: [sampleFile], error: null }),
    ev(12, "subagent_finished", { subagent_id: "sub-1", role: "researcher", summary: "Found 3 docs", ok: true }),
    ev(13, "ask_user", { question: "ต้องการรูปแบบไฟล์ใด?", options: ["PDF", "Markdown"], allow_free_text: true }),
    ev(14, "user_message", { message_id: "01JMSG01", content: "เอาเป็น Markdown ครับ" }),
    ev(15, "approval_requested", {
      approval_id: "01JAPR01",
      action: "Publish report",
      risk: "high",
      expires_at: "2026-11-13T01:00:00Z",
    }),
    ev(16, "approval_resolved", { approval_id: "01JAPR01", approved: true, resolved_by: "01JUSER01" }),
    ev(17, "budget_warning", { pct: 80, spent_usd: "0.80", limit_usd: "1.00" }),
    ev(18, "error", { error: { code: "LLM_RATE_LIMITED", message: "Retrying LLM", retryable: true } }),
    ev(19, "task_done", {
      summary: "สร้างรายงานสำเร็จแล้ว",
      deliverables: [sampleFile],
      assumptions: ["ใช้ข้อมูลไตรมาสล่าสุด"],
    }),
  ];
}

describe("event-reducer", () => {
  it("reduces lifecycle, agent, tool/computer, and interaction events into expected slices", () => {
    const timeline = buildFullSuccessTimeline();
    const state = reduceTaskEvents(timeline);

    expect(state.taskId).toBe(TASK_ID);
    expect(state.status).toBe("done");
    expect(state.mode).toBe("deep");
    expect(state.lastSeq).toBe(19);
    expect(state.streamingThought).toBe("");
    expect(state.plan.items).toHaveLength(1);
    expect(state.subagents[0]).toMatchObject({ subagentId: "sub-1", status: "done", summary: "Found 3 docs" });
    expect(state.toolCalls[0]).toMatchObject({ stepId: "st-1", tool: "shell_exec", status: "ok" });
    expect(state.terminalLines[0]?.chunk).toBe("total 12\n");
    expect(state.latestBrowserFrame).toMatchObject({ imageRef: "frames/1.png", url: "https://example.com" });
    expect(state.files).toHaveLength(1);
    expect(state.deliverables).toHaveLength(1);
    expect(state.pendingAskUser).toBeNull();
    expect(state.pendingApproval).toBeNull();
    expect(state.resolvedApprovals).toHaveLength(1);
    expect(state.budgetWarning).toMatchObject({ pct: 80, spent_usd: "0.80" });
    expect(state.errors[0]?.code).toBe("LLM_RATE_LIMITED");
    expect(state.completion).toMatchObject({ summary: "สร้างรายงานสำเร็จแล้ว" });
    expect(state.messages.map((m) => m.role)).toEqual(["assistant", "assistant", "user", "assistant"]);
    expect(state.messages[0]?.content).toBe("กำลังคิดแผนการทำงาน");
  });

  it("handles task_failed and task_cancelled while clearing pending prompts", () => {
    const failedState = reduceTaskEvents([
      ev(1, "task_started", { mode: "fast" }),
      ev(2, "thought", { delta: "partial", full: null }),
      ev(3, "ask_user", { question: "Confirm?", options: ["Yes"], allow_free_text: false }),
      ev(4, "task_failed", { error: { code: "TOOL_TIMEOUT", message: "Timed out", retryable: false } }),
    ]);
    expect(failedState.status).toBe("failed");
    expect(failedState.pendingAskUser).toBeNull();
    expect(failedState.streamingThought).toBe("");
    expect(failedState.errors[0]?.code).toBe("TOOL_TIMEOUT");

    const cancelledState = reduceTaskEvents([
      ev(1, "task_started", { mode: "fast" }),
      ev(2, "approval_requested", {
        approval_id: "01JAPR02",
        action: "Delete files",
        risk: "high",
        expires_at: "2026-11-13T01:00:00Z",
      }),
      ev(3, "task_cancelled", { reason: "User stopped task" }),
    ]);
    expect(cancelledState.status).toBe("cancelled");
    expect(cancelledState.pendingApproval).toBeNull();
    expect(cancelledState.cancellationReason).toBe("User stopped task");
  });

  it("ignores duplicate seq events idempotently", () => {
    const first = applyTaskEvent(
      createInitialTaskExecutionState(TASK_ID),
      ev(1, "terminal_output", { session_id: "term-1", chunk: "hello\n", stream: "stdout" }),
    );
    const duplicate = applyTaskEvent(
      first,
      ev(1, "terminal_output", { session_id: "term-1", chunk: "duplicate\n", stream: "stdout" }),
    );

    expect(duplicate).toBe(first);
    expect(duplicate.terminalLines).toHaveLength(1);
    expect(duplicate.terminalLines[0]?.chunk).toBe("hello\n");
  });

  it("produces identical state for out-of-order vs ascending seq delivery", () => {
    const ordered = buildFullSuccessTimeline();
    const expected = reduceTaskEvents(ordered);

    const shuffled = [
      ordered[18],
      ordered[4],
      ordered[0],
      ordered[10],
      ordered[2],
      ordered[1],
      ordered[3],
      ordered[6],
      ordered[5],
      ordered[9],
      ordered[7],
      ordered[8],
      ordered[14],
      ordered[12],
      ordered[11],
      ordered[13],
      ordered[17],
      ordered[15],
      ordered[16],
    ].filter((item): item is AnyEvent => item !== undefined);

    let replayed = createInitialTaskExecutionState();
    for (const item of shuffled) {
      replayed = applyTaskEvent(replayed, item);
    }

    expect(replayed).toEqual(expected);
  });

  it("slices replay state cleanly up to a target sequence cursor", () => {
    const timeline = buildFullSuccessTimeline();
    const mid = sliceReplayState(timeline, 13);

    expect(mid.lastSeq).toBe(13);
    expect(mid.status).toBe("waiting_user");
    expect(mid.pendingAskUser?.question).toBe("ต้องการรูปแบบไฟล์ใด?");
    expect(mid.completion).toBeNull();
    expect(mid.resolvedApprovals).toHaveLength(0);
    expect(mid.events.map((item) => item.seq)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]);
  });
});
