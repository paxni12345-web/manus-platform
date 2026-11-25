import { describe, expect, it, vi } from "vitest";

vi.mock("react-native", () => ({
  Linking: { openURL: vi.fn() },
  StyleSheet: { create: <T extends Record<string, unknown>>(s: T) => s },
  Text: "Text",
  View: "View",
}));

import { isSafeLinkUrl, parseSafeMarkdownSegments, sanitizeMarkdownText } from "./MessageBubble";

describe("MessageBubble sanitization", () => {
  it("strips script tags, event handlers, and unsafe URI schemes", () => {
    const dirty =
      'Hello <script>alert(1)</script><img src=x onerror="alert(2)"> [click](javascript:alert(3))';
    const cleaned = sanitizeMarkdownText(dirty);

    expect(cleaned).not.toContain("<script>");
    expect(cleaned).not.toContain("alert(1)");
    expect(cleaned).not.toContain("onerror");
    expect(cleaned).not.toContain("javascript:");
  });

  it("allows https links and drops unsafe link targets in segments", () => {
    const segments = parseSafeMarkdownSegments(
      "Visit [Docs](https://docs.manus.ai) or [Bad](javascript:void(0)) and `code`",
    );

    expect(segments.find((s) => s.type === "link")?.href).toBe("https://docs.manus.ai");
    expect(segments.some((s) => s.href?.includes("javascript:"))).toBe(false);
    expect(segments.find((s) => s.type === "code")?.text).toBe("code");
  });

  it("validates safe schemes accurately", () => {
    expect(isSafeLinkUrl("https://manus.ai")).toBe(true);
    expect(isSafeLinkUrl("javascript:alert(1)")).toBe(false);
    expect(isSafeLinkUrl("data:text/html,<script>")).toBe(false);
  });
});
