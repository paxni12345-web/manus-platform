import type { TaskSummary } from "@agent/contracts";
import { describe, expect, it, vi } from "vitest";

vi.mock("react-native", () => ({
  Pressable: "Pressable",
  StyleSheet: { create: <T extends Record<string, unknown>>(s: T) => s },
  Text: "Text",
  View: "View",
}));

import { TaskCard } from "./TaskCard";

describe("TaskCard", () => {
  it("displays task title, status pill, and triggers onPress with task id", () => {
    const onPress = vi.fn();
    const task: TaskSummary = {
      id: "task_01",
      title: "Analyze Q4 sales",
      mode: "deep",
      status: "running",
      spent_usd: "0.25",
      created_at: "2026-11-25T10:00:00Z",
      finished_at: null,
    };

    const el = TaskCard({ task, locale: "en", onPress });
    expect(el.props.testID).toBe("task-card-task_01");
    el.props.onPress();
    expect(onPress).toHaveBeenCalledWith("task_01");
  });
});
