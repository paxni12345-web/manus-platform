/**
 * Unit tests for Composer verifying message submit, Shift+Enter newline, running interjection, and Thai/CJK IME guard.
 *
 * Purpose: Guarantee Enter does NOT submit during IME composition (isComposing / keyCode 229 / compositionStart).
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/components/ui/Toast";
import { apiClient } from "@/lib/api-client";

import { Composer } from "./Composer";

describe("Composer", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("submits trimmed text on Enter, allows newline on Shift+Enter, and clears input", async () => {
    const onSend = vi.fn().mockResolvedValue(undefined);
    render(
      <ToastProvider>
        <Composer locale="en" onSend={onSend} />
      </ToastProvider>,
    );

    const textarea = screen.getByRole("textbox");
    fireEvent.change(textarea, { target: { value: "Line 1" } });

    fireEvent.keyDown(textarea, { key: "Enter", shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();

    fireEvent.change(textarea, { target: { value: "  Summarize Q4 report  " } });
    fireEvent.keyDown(textarea, { key: "Enter", shiftKey: false });

    await waitFor(() => {
      expect(onSend).toHaveBeenCalledWith({
        content: "Summarize Q4 report",
        attachmentIds: [],
      });
      expect(textarea).toHaveValue("");
    });
  });

  it("does NOT submit when Enter is pressed during Thai/CJK IME composition", () => {
    const onSend = vi.fn();
    render(
      <ToastProvider>
        <Composer locale="th" onSend={onSend} />
      </ToastProvider>,
    );

    const textarea = screen.getByRole("textbox");
    fireEvent.change(textarea, { target: { value: "ทดสอบภาษาไทย" } });

    // Case 1: compositionStart -> Enter -> compositionEnd
    fireEvent.compositionStart(textarea);
    fireEvent.keyDown(textarea, { key: "Enter" });
    expect(onSend).not.toHaveBeenCalled();
    fireEvent.compositionEnd(textarea);

    // Case 2: nativeEvent.isComposing === true (e.g. CJK/Japanese IME)
    fireEvent.keyDown(textarea, { key: "Enter", isComposing: true });
    expect(onSend).not.toHaveBeenCalled();

    // Case 3: keyCode === 229 (Chromium/WebKit IME composition keyCode)
    fireEvent.keyDown(textarea, { key: "Enter", keyCode: 229, which: 229 });
    expect(onSend).not.toHaveBeenCalled();

    // Normal Enter after composition ends submits cleanly
    fireEvent.keyDown(textarea, { key: "Enter" });
    expect(onSend).toHaveBeenCalledTimes(1);
    expect(onSend).toHaveBeenCalledWith({ content: "ทดสอบภาษาไทย", attachmentIds: [] });
  });

  it("sends follow-up interjection messages to postTaskMessage while task is running", async () => {
    const postSpy = vi.spyOn(apiClient, "postTaskMessage").mockResolvedValue({ ok: true });
    render(
      <ToastProvider>
        <Composer locale="th" taskId="01JTASK99" taskStatus="running" />
      </ToastProvider>,
    );

    const textarea = screen.getByPlaceholderText("ส่งข้อความแทรกหรือคำแนะนำเพิ่มเติมระหว่างทำงาน...");
    fireEvent.change(textarea, { target: { value: "เปลี่ยนเป็นกราฟแท่ง" } });
    fireEvent.click(screen.getByRole("button", { name: "ส่ง" }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("01JTASK99", {
        content: "เปลี่ยนเป็นกราฟแท่ง",
        attachments: [],
      });
    });
  });
});
