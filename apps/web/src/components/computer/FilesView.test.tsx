/**
 * Unit tests for FilesView verifying recency sorting and open/download callbacks.
 *
 * Purpose: Confirm workspace files render newest-first by timestamp and trigger selection handlers cleanly.
 * Constraints: Zero `any`, explicit cleanup, < 110 LOC.
 */

import type { FileRef } from "@agent/contracts";
import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { FilesView } from "./FilesView";

function makeFile(id: string, path: string, createdAt: string): FileRef {
  return {
    id,
    task_id: "t_1",
    path,
    mime: "text/plain",
    size: 512,
    storage_key: `tasks/t_1/${path}`,
    is_deliverable: false,
    created_at: createdAt,
  };
}

describe("FilesView", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders Thai empty state when workspace has no files", () => {
    render(<FilesView files={[]} />);
    expect(screen.getByText("ยังไม่มีไฟล์ใน workspace")).toBeInTheDocument();
  });

  it("sorts workspace files newest-first by created_at and triggers open + download", () => {
    const oldest = makeFile("f_old", "notes.txt", "2026-11-14T01:00:00Z");
    const newest = makeFile("f_new", "src/report.md", "2026-11-14T03:00:00Z");
    const middle = makeFile("f_mid", "chart.png", "2026-11-14T02:00:00Z");

    act(() => {
      const store = useTaskStore.getState();
      store.applyEvent({ id: "e1", task_id: "t_1", seq: 1, type: "file_created", ts: oldest.created_at!, payload: { file_ref: oldest } });
      store.applyEvent({ id: "e2", task_id: "t_1", seq: 2, type: "file_created", ts: newest.created_at!, payload: { file_ref: newest } });
      store.applyEvent({ id: "e3", task_id: "t_1", seq: 3, type: "file_created", ts: middle.created_at!, payload: { file_ref: middle } });
    });

    const onSelectFile = vi.fn();
    const onDownloadFile = vi.fn();
    render(
      <FilesView
        locale="en"
        selectedFileId="f_new"
        onSelectFile={onSelectFile}
        onDownloadFile={onDownloadFile}
      />,
    );

    const openButtons = screen
      .getAllByRole("button")
      .filter((btn) => !btn.getAttribute("aria-label")?.startsWith("Download"));

    expect(openButtons[0]).toHaveTextContent("report.md");
    expect(openButtons[0]).toHaveAttribute("aria-pressed", "true");
    expect(openButtons[1]).toHaveTextContent("chart.png");
    expect(openButtons[2]).toHaveTextContent("notes.txt");

    fireEvent.click(openButtons[1]!);
    expect(onSelectFile).toHaveBeenCalledWith(middle);

    fireEvent.click(screen.getByRole("button", { name: "Download report.md" }));
    expect(onDownloadFile).toHaveBeenCalledWith(newest);
  });
});
