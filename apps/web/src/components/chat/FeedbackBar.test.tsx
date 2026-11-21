/**
 * Tests for FeedbackBar verifying rating selection, submission, and thanks confirmation.
 */

import "@testing-library/jest-dom/vitest";

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { FeedbackBar } from "@/components/chat/FeedbackBar";

describe("FeedbackBar", () => {
  afterEach(() => {
    cleanup();
  });

  it("submits rating with optional comment and displays thanks state", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<FeedbackBar messageId="msg-1" onSubmit={onSubmit} />);

    fireEvent.click(screen.getByRole("button", { name: "Thumbs up" }));
    const input = screen.getByRole("textbox", { name: "Feedback comment" });
    fireEvent.change(input, { target: { value: "Very helpful!" } });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Submit" }));
    });

    expect(onSubmit).toHaveBeenCalledWith({ rating: "up", comment: "Very helpful!" });
    expect(screen.getByRole("status")).toHaveTextContent("Thanks for your feedback!");
  });
});
