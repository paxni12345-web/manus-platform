/**
 * Tests for PolicyDeniedNotice verifying alert semantics and action callbacks.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PolicyDeniedNotice } from "@/components/chat/PolicyDeniedNotice";

describe("PolicyDeniedNotice", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders accessible alert with policy details and callbacks", () => {
    const onRequestException = vi.fn();
    const onDismiss = vi.fn();

    render(
      <PolicyDeniedNotice
        action="curl https://internal.corp/secret"
        reason="Outbound access to internal hosts is blocked."
        policyName="egress-deny-private"
        onRequestException={onRequestException}
        onDismiss={onDismiss}
      />,
    );

    const alert = screen.getByRole("alert");
    expect(alert).toBeInTheDocument();
    expect(screen.getByText("Action blocked by policy")).toBeInTheDocument();
    expect(screen.getByText("egress-deny-private")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Request exception" }));
    expect(onRequestException).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Dismiss policy notice" }));
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });
});
