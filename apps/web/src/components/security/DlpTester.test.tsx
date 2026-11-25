import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DlpTester } from "./DlpTester";

describe("DlpTester", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("evaluates text ephemerally without persisting input", async () => {
    const onTest = vi.fn().mockResolvedValue({
      persisted: false,
      matched_count: 1,
      findings: [
        {
          rule_id: "r-1",
          category: "api_key",
          action: "block",
          redacted_preview: "[REDACTED]",
        },
      ],
    });

    render(<DlpTester onTest={onTest} />);
    const input = screen.getByLabelText("Sample text to test");
    fireEvent.change(input, { target: { value: "sk-secret1234567890abcdef" } });
    fireEvent.click(screen.getByRole("button", { name: "Test Text" }));

    await waitFor(() => expect(onTest).toHaveBeenCalledTimes(1));
    expect(onTest).toHaveBeenCalledWith("sk-secret1234567890abcdef", "user_prompt");
    expect(await screen.findByText(/Persisted:/)).toHaveTextContent("Persisted: no");
    expect(screen.getByText(/\[REDACTED\]/)).toBeInTheDocument();
  });
});
