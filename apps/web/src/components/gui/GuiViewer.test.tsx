/**
 * Component tests for GuiViewer covering connect, disconnect, and reconnect transitions.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { GuiViewer } from "@/components/gui/GuiViewer";

describe("GuiViewer", () => {
  afterEach(() => {
    cleanup();
  });

  it("supports connect, disconnect, and reconnect actions", () => {
    const onConnect = vi.fn();
    const onDisconnect = vi.fn();
    const onReconnect = vi.fn();

    const { rerender } = render(
      <GuiViewer
        sessionId="gui-1"
        streamUrl={null}
        status="disconnected"
        onConnect={onConnect}
        onDisconnect={onDisconnect}
        onReconnect={onReconnect}
      />,
    );

    expect(screen.getByTestId("gui-connection-status")).toHaveTextContent(
      "Disconnected",
    );
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));
    expect(onConnect).toHaveBeenCalledTimes(1);

    rerender(
      <GuiViewer
        sessionId="gui-1"
        streamUrl="/gui-sessions/gui-1/stream?token=abc"
        status="connected"
        onConnect={onConnect}
        onDisconnect={onDisconnect}
        onReconnect={onReconnect}
      />,
    );
    expect(screen.getByTitle("GUI Stream gui-1")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));
    expect(onDisconnect).toHaveBeenCalledTimes(1);

    rerender(
      <GuiViewer
        sessionId="gui-1"
        streamUrl={null}
        status="error"
        onConnect={onConnect}
        onDisconnect={onDisconnect}
        onReconnect={onReconnect}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Reconnect" }));
    expect(onReconnect).toHaveBeenCalledTimes(1);
  });
});
