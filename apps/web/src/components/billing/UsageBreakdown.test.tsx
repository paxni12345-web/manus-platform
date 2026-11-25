/**
 * Unit tests for UsageBreakdown verifying exact credit sum across categories.
 *
 * Constraints: Zero `any`, explicit Vitest imports, cleanup() in afterEach.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { UsageBreakdown } from "./UsageBreakdown";

describe("UsageBreakdown", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("sums model, sandbox, and tool credit rows accurately", () => {
    render(
      <UsageBreakdown
        items={[
          { kind: "llm", label: "claude-sonnet", credits: 12.5 },
          { kind: "sandbox", label: "docker-exec", credits: 4.25 },
          { kind: "tool", label: "web_search", credits: 1.75 },
        ]}
      />,
    );

    expect(screen.getByTestId("usage-breakdown-total")).toHaveTextContent("18.50 credits");
    const table = within(screen.getByRole("table"));
    expect(table.getByText("claude-sonnet")).toBeInTheDocument();
    expect(table.getByText("docker-exec")).toBeInTheDocument();
    expect(table.getByText("web_search")).toBeInTheDocument();
  });
});
