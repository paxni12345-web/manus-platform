import type { TaskStatus } from "@agent/contracts";
import { describe, expect, it, vi } from "vitest";

vi.mock("react-native", () => ({
  StyleSheet: { create: <T extends Record<string, unknown>>(s: T) => s },
  Text: "Text",
  View: "View",
}));

import { getTaskStatusLabel, TaskStatusPill } from "./TaskStatusPill";

const ALL_STATUSES: TaskStatus[] = [
  "queued",
  "running",
  "waiting_user",
  "done",
  "failed",
  "cancelled",
];

describe("TaskStatusPill", () => {
  it("renders localized labels for all 6 task statuses", () => {
    for (const status of ALL_STATUSES) {
      const thLabel = getTaskStatusLabel(status, "th");
      const enLabel = getTaskStatusLabel(status, "en");
      expect(thLabel.length).toBeGreaterThan(0);
      expect(enLabel.length).toBeGreaterThan(0);

      const element = TaskStatusPill({ status, locale: "en" });
      expect(element.props.testID).toBe(`status-pill-${status}`);
      expect(element.props.accessibilityLabel).toBe(enLabel);
    }
  });
});
