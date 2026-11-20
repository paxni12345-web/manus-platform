/**
 * Unit tests for MessageItem verifying XSS sanitization, safe markdown/code, copy button, and deliverable download.
 *
 * Purpose: Guarantee malicious scripts, inline handlers, and javascript: URIs are stripped cleanly.
 */

import "@testing-library/jest-dom/vitest";
import type { FileRef } from "@agent/contracts";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { TimelineMessage } from "@/lib/event-reducer";

import { MessageItem } from "./MessageItem";

function makeMessage(overrides: Partial<TimelineMessage> = {}): TimelineMessage {
  return {
    id: "01JMSG01",
    role: "assistant",
    content: "Hello world",
    ts: "2026-11-14T10:00:00Z",
    seq: 1,
    ...overrides,
  };
}

describe("MessageItem", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("sanitizes XSS payloads (<script>, onerror, svg, javascript: URI) and hardens external links", () => {
    const xssContent = [
      "# Report",
      `<script>window.__xss = true; alert("xss")</script>`,
      `<img src="https://example.com/a.png" onerror="alert(1)" alt="pic" />`,
      `<svg onload="alert(1)"><circle r="5" /></svg>`,
      `[Click me](javascript:alert(1))`,
      `[Safe](https://example.com/out)`,
      "```ts\nconst x = 1;\n```",
    ].join("\n\n");

    const { container } = render(
      <MessageItem locale="en" message={makeMessage({ content: xssContent })} />,
    );

    const prose = container.querySelector(".prose-agent");
    expect(prose).not.toBeNull();
    expect(prose?.querySelector("script")).toBeNull();
    expect(prose?.querySelector("svg")).toBeNull();
    expect(container.querySelector("circle")).toBeNull();
    expect(container.innerHTML.toLowerCase()).not.toContain("onerror");
    expect(container.innerHTML.toLowerCase()).not.toContain("onload");
    expect(container.innerHTML.toLowerCase()).not.toContain("javascript:");

    const safeLink = screen.getByRole("link", { name: "Safe" });
    expect(safeLink).toHaveAttribute("href", "https://example.com/out");
    expect(safeLink).toHaveAttribute("target", "_blank");
    expect(safeLink).toHaveAttribute("rel", "noopener noreferrer");

    expect(container.querySelector("pre code")).not.toBeNull();
  });

  it("copies message text to clipboard and downloads deliverable files", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      writable: true,
      configurable: true,
      value: { writeText },
    });
    const onDownloadFile = vi.fn().mockResolvedValue(undefined);
    const deliverable: FileRef = {
      id: "01JFILE01",
      task_id: "01JTASK01",
      path: "reports/summary.pdf",
      mime: "application/pdf",
      size: 2048,
      storage_key: "tasks/01/summary.pdf",
      is_deliverable: true,
    };

    render(
      <MessageItem
        locale="en"
        message={makeMessage({ content: "Final summary ready" })}
        deliverables={[deliverable]}
        onDownloadFile={onDownloadFile}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Copy" }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith("Final summary ready");
      expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Download file: summary\.pdf/i }));
    await waitFor(() => {
      expect(onDownloadFile).toHaveBeenCalledWith(deliverable);
    });
  });
});
