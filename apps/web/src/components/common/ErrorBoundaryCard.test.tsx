/**
 * Unit tests for ErrorBoundaryCard verifying request_id display and retry callback.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClientError } from "@/lib/api-client";

import { ErrorBoundaryCard } from "./ErrorBoundaryCard";

describe("ErrorBoundaryCard", () => {
  afterEach(() => {
    cleanup();
  });

  it("displays request_id from prop and triggers onRetry", () => {
    const onRetry = vi.fn();
    render(
      <ErrorBoundaryCard
        message="Upstream timeout"
        request_id="req_abc123"
        onRetry={onRetry}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Upstream timeout");
    expect(screen.getByTestId("error-request-id")).toHaveTextContent("req_abc123");

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("extracts request_id from ApiClientError", () => {
    const err = new ApiClientError({
      status: 503,
      code: "SANDBOX_UNAVAILABLE",
      message: "Sandbox offline",
      requestId: "req_from_api_err",
    });

    render(<ErrorBoundaryCard error={err} />);
    expect(screen.getByTestId("error-request-id")).toHaveTextContent("req_from_api_err");
  });
});
