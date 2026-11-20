/**
 * Unit tests for AskUserCard verifying option click submission, free-text input, and closing upon answer.
 *
 * Purpose: Confirm ask_user interactions submit via callback or apiClient and close the card once answered.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";

import { AskUserCard } from "./AskUserCard";

describe("AskUserCard", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("submits selected option via postTaskMessage and closes card when answered", async () => {
    const postSpy = vi.spyOn(apiClient, "postTaskMessage").mockResolvedValue({ ok: true });

    render(
      <AskUserCard
        locale="en"
        taskId="01JTASK55"
        askUser={{
          question: "Which output format do you prefer?",
          options: ["PDF", "Markdown"],
          allow_free_text: false,
        }}
      />,
    );

    expect(screen.getByText("Which output format do you prefer?")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "PDF" }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("01JTASK55", { content: "PDF" });
      expect(screen.queryByText("Which output format do you prefer?")).not.toBeInTheDocument();
    });
  });

  it("supports free-text submission and re-opens when a new question arrives", async () => {
    const onSubmitAnswer = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(
      <AskUserCard
        locale="th"
        askUser={{
          question: "ระบุหัวข้อที่ต้องการ",
          options: [],
          allow_free_text: true,
        }}
        onSubmitAnswer={onSubmitAnswer}
      />,
    );

    const input = screen.getByPlaceholderText("พิมพ์คำตอบของคุณ...");
    fireEvent.change(input, { target: { value: "AI Security" } });
    fireEvent.click(screen.getByRole("button", { name: "ส่งคำตอบ" }));

    await waitFor(() => {
      expect(onSubmitAnswer).toHaveBeenCalledWith("AI Security");
      expect(screen.queryByText("ระบุหัวข้อที่ต้องการ")).not.toBeInTheDocument();
    });

    rerender(
      <AskUserCard
        locale="th"
        askUser={{
          question: "ต้องการเพิ่มกราฟไหม?",
          options: ["ต้องการ", "ไม่ต้อง"],
          allow_free_text: false,
        }}
        onSubmitAnswer={onSubmitAnswer}
      />,
    );

    expect(screen.getByText("ต้องการเพิ่มกราฟไหม?")).toBeInTheDocument();
  });
});
