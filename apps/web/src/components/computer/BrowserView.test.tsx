/**
 * Unit tests for BrowserView verifying flicker-free frame updates and read-only URL bar.
 *
 * Purpose: Confirm new browser_frame swaps image src in place without unmounting/flickering DOM img.
 * Constraints: Zero `any`, explicit cleanup, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { BrowserView } from "./BrowserView";

describe("BrowserView", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders Thai empty state when no browser frame has arrived", () => {
    render(<BrowserView />);
    expect(screen.getByText("ยังไม่มีภาพหน้าจอจากเบราว์เซอร์")).toBeInTheDocument();
  });

  it("replaces frame smoothly without unmounting img node and keeps URL input read-only", () => {
    act(() => {
      useTaskStore.getState().applyEvent({
        id: "e1",
        task_id: "t_1",
        seq: 1,
        type: "browser_frame",
        ts: "2026-11-14T00:00:01Z",
        payload: { url: "https://example.com/1", title: "Page 1", image_ref: "/v1/files/f1" },
      });
    });

    render(<BrowserView locale="en" />);

    const urlInput = screen.getByLabelText("URL (read-only)") as HTMLInputElement;
    expect(urlInput).toHaveAttribute("readonly");
    expect(urlInput.value).toBe("https://example.com/1");

    const imgBefore = screen.getByRole("img", { name: "Page 1" });
    expect(imgBefore).toHaveAttribute("src", "/v1/files/f1");

    act(() => {
      useTaskStore.getState().applyEvent({
        id: "e2",
        task_id: "t_1",
        seq: 2,
        type: "browser_frame",
        ts: "2026-11-14T00:00:02Z",
        payload: {
          url: "https://example.com/2",
          title: "Page 2",
          image_ref: "data:image/png;base64,iVBORw0KGgo=",
        },
      });
    });

    const imgAfter = screen.getByRole("img", { name: "Page 2" });
    expect(imgAfter).toBe(imgBefore);
    expect(imgAfter).toHaveAttribute("src", "data:image/png;base64,iVBORw0KGgo=");
    expect(urlInput.value).toBe("https://example.com/2");
  });
});
