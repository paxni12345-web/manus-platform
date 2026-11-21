/**
 * Unit tests for TriggerForm verifying one-time webhook URL + secret display and dismissal.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TriggerForm } from "./TriggerForm";

describe("TriggerForm", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("creates a webhook trigger, displays URL and secret once, and clears on Done", async () => {
    const onCreateTrigger = vi.fn().mockResolvedValue({
      webhook_url: "https://api.example.com/hooks/trig-1",
      secret: "whsec_once_12345",
    });

    render(<TriggerForm onCreateTrigger={onCreateTrigger} locale="en" />);

    fireEvent.change(screen.getByLabelText("Trigger name"), {
      target: { value: "Deploy Hook" },
    });
    fireEvent.change(screen.getByLabelText("Prompt template"), {
      target: { value: "Check deploy {{payload}}" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create webhook trigger" }));

    await waitFor(() => {
      expect(screen.getByTestId("webhook-url-value")).toHaveTextContent(
        "https://api.example.com/hooks/trig-1",
      );
      expect(screen.getByTestId("webhook-secret-value")).toHaveTextContent("whsec_once_12345");
      expect(screen.getByText(/displayed only once/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByTestId("webhook-secret-value")).not.toBeInTheDocument();
  });
});
