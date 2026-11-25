import type { AnyEvent } from "@agent/contracts";
import { describe, expect, it, vi } from "vitest";

vi.mock("react-native", () => ({
  StyleSheet: { create: <T extends Record<string, unknown>>(s: T) => s },
  Text: "Text",
  View: "View",
}));

import { applyTaskEvent, createInitialTaskExecutionState } from "@/lib/event-reducer";
import { PlanChecklist } from "./PlanChecklist";

describe("PlanChecklist", () => {
  it("renders null when plan is empty and updates when plan_updated arrives", () => {
    const empty = createInitialTaskExecutionState("t1");
    expect(PlanChecklist({ plan: empty.plan, locale: "en" })).toBeNull();

    const ev: AnyEvent = {
      id: "ev_plan",
      task_id: "t1",
      seq: 1,
      type: "plan_updated",
      ts: "2026-11-25T10:00:00Z",
      payload: {
        plan: {
          items: [
            { id: "1", text: "Search docs", status: "done" },
            { id: "2", text: "Draft report", status: "in_progress" },
          ],
        },
      },
    };

    const next = applyTaskEvent(empty, ev);
    const el = PlanChecklist({ plan: next.plan, locale: "en" });
    expect(el).not.toBeNull();
    expect(el?.props.testID).toBe("plan-checklist");
  });
});
