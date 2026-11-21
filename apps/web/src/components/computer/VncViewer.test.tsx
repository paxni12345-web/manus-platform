/**
 * Tests for VncViewer verifying frame rendering and readOnly input blocking.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { VncViewer } from "@/components/computer/VncViewer";

describe("VncViewer", () => {
  afterEach(() => {
    cleanup();
  });

  it("blocks all pointer, keyboard, and wheel input events in readOnly mode", () => {
    const onInput = vi.fn();
    render(<VncViewer connected readOnly onInput={onInput} />);

    expect(screen.getByText("Read-only")).toBeInTheDocument();
    const viewport = screen.getByTestId("vnc-viewport");

    fireEvent.mouseMove(viewport, { clientX: 25, clientY: 40 });
    fireEvent.click(viewport, { clientX: 25, clientY: 40 });
    fireEvent.keyDown(viewport, { key: "Enter" });
    fireEvent.keyUp(viewport, { key: "Enter" });
    fireEvent.wheel(viewport, { deltaY: 100 });

    expect(onInput).not.toHaveBeenCalled();
  });

  it("forwards input events when interactive (readOnly=false)", () => {
    const onInput = vi.fn();
    render(
      <VncViewer
        connected
        readOnly={false}
        frame={{ type: "frame", data: "data:image/png;base64,AAA" }}
        onInput={onInput}
      />,
    );

    expect(screen.getByAltText("Remote browser frame")).toBeInTheDocument();
    const viewport = screen.getByTestId("vnc-viewport");

    fireEvent.click(viewport, { clientX: 10, clientY: 20 });
    fireEvent.keyDown(viewport, { key: "a" });

    expect(onInput).toHaveBeenCalledWith({ type: "click", x: 10, y: 20, button: "left" });
    expect(onInput).toHaveBeenCalledWith({ type: "keydown", key: "a" });
  });
});
