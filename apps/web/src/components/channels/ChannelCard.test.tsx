/**
 * Unit tests for ChannelCard verifying disconnect stops webhook activity.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChannelCard } from "./ChannelCard";

describe("ChannelCard", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("shows webhook paused when disconnected and calls onToggleConnect", () => {
    const onToggle = vi.fn();
    const { rerender } = render(
      <ChannelCard
        channel="line_oa"
        label="LINE Official Account"
        connected={true}
        webhookActive={true}
        onToggleConnect={onToggle}
      />,
    );

    expect(screen.getByText(/Webhook active/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Disconnect/i }));
    expect(onToggle).toHaveBeenCalledWith("line_oa", false);

    rerender(
      <ChannelCard
        channel="line_oa"
        label="LINE Official Account"
        connected={false}
        webhookActive={false}
        onToggleConnect={onToggle}
      />,
    );
    expect(screen.getByText(/Webhook paused/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Test/i })).not.toBeInTheDocument();
  });
});
