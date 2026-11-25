import type { AnyEvent } from "@agent/contracts";
import { describe, expect, it } from "vitest";

import {
  applyTaskEvent,
  createInitialTaskExecutionState,
  reduceTaskEvents,
  sliceReplayState,
} from "./event-reducer";

const TASK_ID = "01J00000000000000000000001";

const SAMPLE_EVENTS: AnyEvent[] = [
  {
    id: "ev_1",
    task_id: TASK_ID,
    seq: 1,
    type: "task_started",
    ts: "2026-11-25T10:00:00Z",
    payload: { mode: "deep", prompt_preview: "Analyze Q4" },
  },
  {
    id: "ev_2",
    task_id: TASK_ID,
    seq: 2,
    type: "plan_updated",
    ts: "2026-11-25T10:00:01Z",
    payload: {
      plan: {
        items: [
          { id: "p1", text: "Fetch data", status: "in_progress" },
          { id: "p2", text: "Write summary", status: "pending" },
        ],
      },
    },
  },
  {
    id: "ev_3",
    task_id: TASK_ID,
    seq: 3,
    type: "thought",
    ts: "2026-11-25T10:00:02Z",
    payload: { delta: "Hello ", full: null },
  },
  {
    id: "ev_4",
    task_id: TASK_ID,
    seq: 4,
    type: "thought",
    ts: "2026-11-25T10:00:03Z",
    payload: { delta: null, full: "Hello world!" },
  },
  {
    id: "ev_5",
    task_id: TASK_ID,
    seq: 5,
    type: "approval_requested",
    ts: "2026-11-25T10:00:04Z",
    payload: {
      approval_id: "apr_1",
      action: "Send email",
      risk: "medium",
      expires_at: "2026-11-25T10:15:00Z",
    },
  },
  {
    id: "ev_6",
    task_id: TASK_ID,
    seq: 6,
    type: "approval_resolved",
    ts: "2026-11-25T10:00:05Z",
    payload: {
      approval_id: "apr_1",
      approved: true,
      resolved_by: "user_1",
    },
  },
  {
    id: "ev_7",
    task_id: TASK_ID,
    seq: 7,
    type: "task_done",
    ts: "2026-11-25T10:00:06Z",
    payload: {
      summary: "All done",
      deliverables: [],
      assumptions: [],
    },
  },
];

describe("event-reducer", () => {
  it("reduces ordered events deterministically and matches replay slice", () => {
    const full = reduceTaskEvents(SAMPLE_EVENTS);
    expect(full.status).toBe("done");
    expect(full.mode).toBe("deep");
    expect(full.plan.items).toHaveLength(2);
    expect(full.messages.map((m) => m.content)).toEqual(["Hello world!", "All done"]);
    expect(full.pendingApproval).toBeNull();
    expect(full.resolvedApprovals).toHaveLength(1);

    const mid = sliceReplayState(SAMPLE_EVENTS, 5);
    expect(mid.status).toBe("waiting_user");
    expect(mid.pendingApproval?.approval_id).toBe("apr_1");
  });

  it("ignores duplicate seq values and handles out-of-order insertion", () => {
    let state = createInitialTaskExecutionState(TASK_ID);
    state = applyTaskEvent(state, SAMPLE_EVENTS[3]!);
    state = applyTaskEvent(state, SAMPLE_EVENTS[0]!);
    state = applyTaskEvent(state, SAMPLE_EVENTS[2]!);
    state = applyTaskEvent(state, SAMPLE_EVENTS[2]!); // duplicate

    expect(state.lastSeq).toBe(4);
    expect(state.events).toHaveLength(3);
    expect(state.messages[0]?.content).toBe("Hello world!");
  });
});
