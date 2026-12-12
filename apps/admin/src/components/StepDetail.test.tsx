import "@testing-library/jest-dom/vitest";

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StepDetail } from "./StepDetail";

describe("StepDetail", () => {
  it("displays server-redacted secrets and masks any sensitive keys", () => {
    render(
      <StepDetail
        step={{
          id: "step_1",
          title: "HTTP Request",
          toolName: "http_fetch",
          status: "completed",
          durationMs: 340,
          costUsd: "0.0045",
          args: {
            url: "https://api.example.com/v1/data",
            api_key: "[REDACTED_SERVER]",
            token: "should-not-leak",
          },
          result: { ok: true, secret: "[REDACTED]" },
        }}
      />,
    );

    expect(screen.getByText("HTTP Request")).toBeInTheDocument();
    expect(screen.queryByText(/should-not-leak/)).not.toBeInTheDocument();
    expect(screen.getAllByText(/\[REDACTED\]/).length).toBeGreaterThanOrEqual(2);
  });
});
