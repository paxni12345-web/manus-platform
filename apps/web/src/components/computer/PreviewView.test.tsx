/**
 * Unit tests for PreviewView verifying strict iframe sandbox attributes and URL safety filtering.
 *
 * Purpose: Confirm sandboxed iframe omits allow-same-origin and rejects unsafe javascript:/data: URLs.
 * Constraints: Zero `any`, explicit cleanup, < 115 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { PreviewView, STRICT_IFRAME_SANDBOX } from "./PreviewView";

describe("PreviewView", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders empty state when no port is exposed or preview URL uses unsafe protocol", () => {
    const { rerender } = render(<PreviewView locale="th" />);
    expect(screen.getByText("ยังไม่มีพอร์ตเว็บที่เปิดให้ดูตัวอย่าง")).toBeInTheDocument();
    expect(document.querySelector("iframe")).toBeNull();

    rerender(<PreviewView locale="en" previewUrl="javascript:alert(1)" />);
    expect(screen.getByText("No exposed web preview available yet")).toBeInTheDocument();
    expect(document.querySelector("iframe")).toBeNull();
  });

  it("renders iframe with strict sandbox attribute from live expose_port tool output", () => {
    act(() => {
      const store = useTaskStore.getState();
      store.applyEvent({
        id: "e1",
        task_id: "t_1",
        seq: 1,
        type: "tool_call",
        ts: "2026-11-14T00:00:01Z",
        payload: { step_id: "s1", tool: "expose_port", args_preview: { port: 3000 } },
      });
      store.applyEvent({
        id: "e2",
        task_id: "t_1",
        seq: 2,
        type: "tool_result",
        ts: "2026-11-14T00:00:02Z",
        payload: {
          step_id: "s1",
          ok: true,
          output_preview: JSON.stringify({ url: "https://sandbox-3000.example.test/" }),
          artifacts: [],
        },
      });
    });

    render(<PreviewView locale="en" />);

    const iframe = screen.getByTitle("Preview") as HTMLIFrameElement;
    expect(iframe).toHaveAttribute("src", "https://sandbox-3000.example.test/");
    expect(iframe).toHaveAttribute("sandbox", STRICT_IFRAME_SANDBOX);
    expect(iframe.getAttribute("sandbox")).not.toContain("allow-same-origin");
    expect(iframe).toHaveAttribute("referrerpolicy", "no-referrer");

    const externalLink = screen.getByRole("link", { name: "Open in new tab" });
    expect(externalLink).toHaveAttribute("rel", "noopener noreferrer");

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(screen.getByTitle("Preview")).toHaveAttribute("sandbox", STRICT_IFRAME_SANDBOX);
  });
});
