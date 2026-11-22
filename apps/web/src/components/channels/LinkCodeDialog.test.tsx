/**
 * Unit tests for LinkCodeDialog verifying expired codes cannot be copied/used.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LinkCodeDialog } from "./LinkCodeDialog";

describe("LinkCodeDialog", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("disables copy and offers regeneration when code is expired", () => {
    const onRegenerate = vi.fn();
    const onClose = vi.fn();

    render(
      <LinkCodeDialog
        open={true}
        channelLabel="Telegram"
        code="DEAD9999"
        remainingSeconds={0}
        onRegenerate={onRegenerate}
        onClose={onClose}
      />,
    );

    expect(screen.getByText("Expired")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Copy command/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Generate new code/i }));
    expect(onRegenerate).toHaveBeenCalledOnce();
  });
});
