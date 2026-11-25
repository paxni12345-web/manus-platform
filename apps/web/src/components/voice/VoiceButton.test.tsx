/**
 * Unit tests for VoiceButton verifying mic permission grant and denial handling.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { VoiceButton } from "./VoiceButton";

describe("VoiceButton", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("handles mic permission request and denial status", () => {
    const onStart = vi.fn();
    const onStop = vi.fn();
    const { rerender } = render(
      <VoiceButton
        connectionState="idle"
        micPermission="prompt"
        onStart={onStart}
        onStop={onStop}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Start Voice/i }));
    expect(onStart).toHaveBeenCalledTimes(1);

    rerender(
      <VoiceButton
        connectionState="error"
        micPermission="denied"
        onStart={onStart}
        onStop={onStop}
      />,
    );
    expect(screen.getByTestId("mic-status")).toHaveTextContent(
      /Microphone permission denied/i,
    );

    rerender(
      <VoiceButton
        connectionState="connected"
        micPermission="granted"
        onStart={onStart}
        onStop={onStop}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Stop Voice/i }));
    expect(onStop).toHaveBeenCalledTimes(1);
  });
});
