/**
 * Unit tests for Zustand task, UI, and auth stores covering replay scrubbing and state transitions.
 *
 * Purpose: Verify live SSE buffering vs replay cursor scrubbing, task resets, Thai default locale,
 * and in-memory auth/logout session clearing.
 */

import type { AnyEvent, QuotaState, TaskDetailResponse, UserProfileResponse } from "@agent/contracts";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { clearSession, setAccessToken } from "@/lib/auth";
import { useAuthStore } from "./auth-store";
import { useTaskStore } from "./task-store";
import { useUiStore } from "./ui-store";

const TASK_ID = "01JTASK000000000000000099";

function makeTaskDetail(): TaskDetailResponse {
  return {
    id: TASK_ID,
    user_id: "01JUSER01",
    title: "ทดสอบ Task",
    prompt: "สร้างสรุปเอกสาร",
    mode: "fast",
    status: "queued",
    budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
    spent_usd: "0.00",
    sandbox_id: null,
    created_at: "2026-11-13T00:00:00Z",
    finished_at: null,
    messages: [],
    deliverables: [],
    plan: { items: [] },
    steps: [],
  };
}

function makeEvents(): AnyEvent[] {
  return [
    {
      id: "01JEV01",
      task_id: TASK_ID,
      seq: 1,
      type: "task_started",
      ts: "2026-11-13T00:00:01Z",
      payload: { mode: "fast" },
    },
    {
      id: "01JEV02",
      task_id: TASK_ID,
      seq: 2,
      type: "ask_user",
      ts: "2026-11-13T00:00:02Z",
      payload: { question: "ดำเนินการต่อหรือไม่?", options: ["ต่อ", "หยุด"], allow_free_text: false },
    },
    {
      id: "01JEV03",
      task_id: TASK_ID,
      seq: 3,
      type: "user_message",
      ts: "2026-11-13T00:00:03Z",
      payload: { message_id: "01JMSG01", content: "ต่อ" },
    },
    {
      id: "01JEV04",
      task_id: TASK_ID,
      seq: 4,
      type: "task_done",
      ts: "2026-11-13T00:00:04Z",
      payload: { summary: "เสร็จสิ้น", deliverables: [], assumptions: [] },
    },
  ];
}

describe("useTaskStore", () => {
  beforeEach(() => {
    clearSession();
    useTaskStore.getState().reset();
    useUiStore.getState().resetUi();
    useAuthStore.getState().reset();
  });

  it("initializes active task and applies live events", () => {
    useTaskStore.getState().setActiveTask(makeTaskDetail());
    const events = makeEvents();
    useTaskStore.getState().applyEvents([events[0]!, events[1]!]);

    const state = useTaskStore.getState();
    expect(state.execution.taskId).toBe(TASK_ID);
    expect(state.execution.status).toBe("waiting_user");
    expect(state.execution.pendingAskUser?.question).toBe("ดำเนินการต่อหรือไม่?");
    expect(state.activeTask?.status).toBe("waiting_user");
    expect(state.replayEvents).toHaveLength(2);
  });

  it("supports replay scrubbing while buffering incoming live events until returnToLive", () => {
    useTaskStore.getState().setActiveTask(makeTaskDetail());
    const events = makeEvents();
    useTaskStore.getState().loadReplayTimeline([events[0]!, events[1]!, events[2]!], 2);

    expect(useTaskStore.getState().replayMode).toBe("replay");
    expect(useTaskStore.getState().replayCursorSeq).toBe(2);
    expect(useTaskStore.getState().execution.status).toBe("waiting_user");

    useTaskStore.getState().applyEvent(events[3]!);
    expect(useTaskStore.getState().replayEvents).toHaveLength(4);
    expect(useTaskStore.getState().execution.status).toBe("waiting_user");

    useTaskStore.getState().seekReplay(1);
    expect(useTaskStore.getState().execution.lastSeq).toBe(1);
    expect(useTaskStore.getState().execution.status).toBe("running");

    useTaskStore.getState().returnToLive();
    const live = useTaskStore.getState();
    expect(live.replayMode).toBe("live");
    expect(live.replayCursorSeq).toBeNull();
    expect(live.execution.status).toBe("done");
    expect(live.execution.completion?.summary).toBe("เสร็จสิ้น");
  });

  it("updates streaming flags and resets cleanly", () => {
    useTaskStore.getState().setStreaming(true, "reconnecting");
    expect(useTaskStore.getState().isStreaming).toBe(true);
    expect(useTaskStore.getState().streamError).toBe("reconnecting");

    useTaskStore.getState().reset();
    expect(useTaskStore.getState().activeTask).toBeNull();
    expect(useTaskStore.getState().isStreaming).toBe(false);
    expect(useTaskStore.getState().streamError).toBeNull();
  });
});

describe("useUiStore & useAuthStore", () => {
  beforeEach(() => {
    clearSession();
    useUiStore.getState().resetUi();
    useAuthStore.getState().reset();
  });

  it("defaults locale to Thai and clamps layout split ratio", () => {
    expect(useUiStore.getState().locale).toBe("th");
    useUiStore.getState().setLocale("en");
    expect(useUiStore.getState().locale).toBe("en");
    useUiStore.getState().setLocale("invalid");
    expect(useUiStore.getState().locale).toBe("th");
    useUiStore.getState().setComputerTab("browser");
    expect(useUiStore.getState().computerTab).toBe("browser");
    useUiStore.getState().setSplitRatio(95);
    expect(useUiStore.getState().splitRatio).toBe(75);
    useUiStore.getState().setSplitRatio(10);
    expect(useUiStore.getState().splitRatio).toBe(25);
  });

  it("tracks authenticated user, session sync, and logout clearing", async () => {
    const user: UserProfileResponse = {
      id: "01JUSER01",
      email: "a@b.com",
      name: "Narin",
      locale: "th",
      plan: "free",
      created_at: "2026-11-13T00:00:00Z",
    };
    const quota: QuotaState = {
      plan_name: "free",
      monthly_limit_usd: "5.00",
      monthly_used_usd: "1.20",
      max_concurrent_tasks: 2,
      active_tasks: 0,
    };
    const logoutMock = vi.fn(async () => ({ ok: true }));

    setAccessToken("mem-tok", 900);
    useAuthStore.getState().setAuthenticated(user, quota);
    expect(useAuthStore.getState().status).toBe("authenticated");
    expect(useAuthStore.getState().quota?.monthly_used_usd).toBe("1.20");

    await useAuthStore.getState().logout({ logout: logoutMock });
    expect(logoutMock).toHaveBeenCalledTimes(1);
    expect(useAuthStore.getState().status).toBe("unauthenticated");
    expect(useAuthStore.getState().user).toBeNull();
  });
});
