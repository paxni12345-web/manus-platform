/**
 * Unit tests for AttachmentPicker verifying oversized/disallowed file errors, progress, and retry UI.
 *
 * Purpose: Confirm client-side size/type rejection renders accessible alert and upload items render controls.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { UploadItem } from "@/hooks/use-uploads";

import { AttachmentPicker } from "./AttachmentPicker";

describe("AttachmentPicker", () => {
  afterEach(() => {
    cleanup();
  });

  it("shows localized error alert when an oversized or unsupported file is selected", () => {
    const onFilesSelected = vi.fn();
    render(
      <AttachmentPicker
        locale="en"
        maxFileBytes={100}
        onFilesSelected={onFilesSelected}
      />,
    );

    const fileInput = screen.getByLabelText("Attach files") as HTMLInputElement;
    const tooBig = new File([new Uint8Array(256)], "dataset.csv", { type: "text/csv" });
    const badExt = new File(["MZ"], "malware.exe", { type: "application/x-msdownload" });

    fireEvent.change(fileInput, { target: { files: [tooBig, badExt] } });

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("File dataset.csv exceeds the maximum size limit");
    expect(alert).toHaveTextContent("Unsupported file type for malware.exe");
    expect(onFilesSelected).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("supports drag-and-drop for valid files and renders progressbar + retry/remove controls", () => {
    const onFilesSelected = vi.fn();
    const onRetry = vi.fn();
    const onRemove = vi.fn();
    const items: UploadItem[] = [
      {
        localId: "up-1",
        file: new File(["a"], "spec.md", { type: "text/markdown" }),
        filename: "spec.md",
        mime: "text/markdown",
        size: 1024,
        status: "uploading",
        progress: 65,
        fileId: null,
        fileRef: null,
        error: null,
      },
      {
        localId: "up-2",
        file: new File(["b"], "chart.png", { type: "image/png" }),
        filename: "chart.png",
        mime: "image/png",
        size: 2048,
        status: "error",
        progress: 20,
        fileId: null,
        fileRef: null,
        error: "Network upload failed",
      },
    ];

    const { container } = render(
      <AttachmentPicker
        locale="en"
        items={items}
        onFilesSelected={onFilesSelected}
        onRetry={onRetry}
        onRemove={onRemove}
      />,
    );

    const bar = screen.getByRole("progressbar", { name: "spec.md" });
    expect(bar).toHaveAttribute("aria-valuenow", "65");
    expect(screen.getByText("Network upload failed")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Retry chart.png" }));
    expect(onRetry).toHaveBeenCalledWith("up-2");

    fireEvent.click(screen.getByRole("button", { name: "Delete spec.md" }));
    expect(onRemove).toHaveBeenCalledWith("up-1");

    const dropzone = container.querySelector('[data-dragging]')!;
    const valid = new File(["col1\n1"], "clean.csv", { type: "text/csv" });
    fireEvent.drop(dropzone, { dataTransfer: { files: [valid] } });
    expect(onFilesSelected).toHaveBeenCalledWith([valid]);
  });
});
