/**
 * Unit tests for WebhookUrlCopy verifying clipboard copy and copied state.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { WebhookUrlCopy } from "./WebhookUrlCopy";

describe("WebhookUrlCopy", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("copies webhook URL and secret to clipboard", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      writable: true,
      configurable: true,
      value: { writeText },
    });

    render(
      <WebhookUrlCopy
        url="https://api.example.com/hooks/1"
        secret="whsec_abc"
        locale="en"
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Copy URL" }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith("https://api.example.com/hooks/1");
      expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Copy Secret" }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith("whsec_abc");
    });
  });
});
