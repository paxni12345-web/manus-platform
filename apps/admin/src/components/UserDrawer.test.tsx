import "@testing-library/jest-dom/vitest";

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { UserDrawer } from "./UserDrawer";

describe("UserDrawer", () => {
  it("masks PII and hides prompt content by default", () => {
    render(
      <UserDrawer
        open={true}
        onClose={() => {}}
        promptPreview="secret user prompt"
        user={{
          id: "usr_123",
          email: "alice.wonderland@example.com",
          name: "Alice Wonderland",
          plan: "pro",
          credits_usd: "42.50",
          status: "active",
          created_at: "2026-11-01T00:00:00Z",
        }}
      />,
    );

    expect(screen.getByTestId("user-drawer-email")).toHaveTextContent("al***@example.com");
    expect(screen.queryByText("alice.wonderland@example.com")).not.toBeInTheDocument();
    expect(screen.queryByText("secret user prompt")).not.toBeInTheDocument();
    expect(screen.getByText(/PII and prompt content hidden/i)).toBeInTheDocument();
  });
});
