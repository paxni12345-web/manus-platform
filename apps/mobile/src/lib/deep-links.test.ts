import { describe, expect, it } from "vitest";

import { parseDeepLinkUrl, parsePushNotificationData } from "./deep-links";

describe("deep-links", () => {
  it("parses custom scheme and universal task/approval links", () => {
    expect(parseDeepLinkUrl("manus://task/task_01ABC")).toEqual({
      route: "/task/[id]",
      params: { id: "task_01ABC" },
    });

    expect(parseDeepLinkUrl("https://app.manus.ai/approval/apr_99?taskId=task_01ABC")).toEqual({
      route: "/approval/[id]",
      params: { id: "apr_99", taskId: "task_01ABC" },
    });

    expect(parseDeepLinkUrl("manus://new?prompt=Summarize%20PDF")).toEqual({
      route: "/new",
      params: { prompt: "Summarize PDF" },
    });
  });

  it("parses push notification payloads", () => {
    expect(
      parsePushNotificationData({ type: "approval", approval_id: "apr_1", task_id: "task_1" }),
    ).toEqual({
      route: "/approval/[id]",
      params: { id: "apr_1", taskId: "task_1" },
    });

    expect(parsePushNotificationData({ task_id: "task_2" })).toEqual({
      route: "/task/[id]",
      params: { id: "task_2" },
    });
  });

  it("returns null safely on malformed or unsafe links without crashing", () => {
    expect(parseDeepLinkUrl("")).toBeNull();
    expect(parseDeepLinkUrl(null)).toBeNull();
    expect(parseDeepLinkUrl("not a url :::")).toBeNull();
    expect(parseDeepLinkUrl("javascript:alert(1)")).toBeNull();
    expect(parseDeepLinkUrl("manus://task/../../etc/passwd")).toBeNull();
    expect(parsePushNotificationData({ task_id: "../bad" })).toBeNull();
  });
});
