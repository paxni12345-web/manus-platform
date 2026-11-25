import type { ApprovalRequestedPayload } from "@agent/contracts";
import { describe, expect, it, vi } from "vitest";

vi.mock("react-native", () => ({
  Pressable: "Pressable",
  StyleSheet: { create: <T extends Record<string, unknown>>(s: T) => s },
  Text: "Text",
  View: "View",
}));

import { ApprovalSheet } from "./ApprovalSheet";

describe("ApprovalSheet", () => {
  it("invokes onResolve with exact approval_id and boolean decision", () => {
    const onResolve = vi.fn();
    const approval: ApprovalRequestedPayload = {
      approval_id: "apr_42",
      action: "Delete staging database",
      risk: "high",
      expires_at: "2026-11-25T12:00:00Z",
    };

    const tree = ApprovalSheet({ approval, locale: "en", onResolve });
    expect(tree).not.toBeNull();
    const children = tree!.props.children;
    const actionsView = children[3];
    const [rejectBtn, approveBtn] = actionsView.props.children;

    rejectBtn.props.onPress();
    expect(onResolve).toHaveBeenCalledWith("apr_42", false);

    approveBtn.props.onPress();
    expect(onResolve).toHaveBeenCalledWith("apr_42", true);
  });
});
