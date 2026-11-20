/**
 * Unit tests for FileViewer verifying MIME/extension viewer dispatch across all supported modes.
 *
 * Purpose: Ensure Markdown, Code, PDF, Image, Text, Binary, empty, loading, and error states render right.
 * Constraints: Zero `any`, tests resolveViewerKind and mounted child viewers, < 110 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { FileRef } from "@agent/contracts";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { FileViewer, resolveViewerKind } from "./FileViewer";

function makeFile(path: string, mime: string): FileRef {
  return {
    id: `01JF_${path}`,
    task_id: "01JT1",
    path,
    mime,
    size: 1024,
    storage_key: `tasks/1/${path}`,
    is_deliverable: true,
  };
}

describe("FileViewer", () => {
  afterEach(() => {
    cleanup();
  });

  it("maps file extensions and MIME types to the expected viewerKind", () => {
    expect(resolveViewerKind(makeFile("docs/summary.md", "text/markdown"))).toBe("markdown");
    expect(resolveViewerKind(makeFile("src/app.py", "text/x-python"))).toBe("code");
    expect(resolveViewerKind(makeFile("output/report.pdf", "application/pdf"))).toBe("pdf");
    expect(resolveViewerKind(makeFile("charts/plot.png", "image/png"))).toBe("image");
    expect(resolveViewerKind(makeFile("data/rows.csv", "text/csv"))).toBe("text");
    expect(resolveViewerKind(makeFile("bundle/archive.zip", "application/zip"))).toBe("binary");
  });

  it("dispatches Markdown, Code, PDF, Image, and Binary previews cleanly", () => {
    const highlighter = vi.fn(async () => [[{ content: "print('hi')" }]]);

    const { rerender } = render(
      <FileViewer file={makeFile("README.md", "text/markdown")} content="# Hello MD" locale="en" />,
    );
    expect(screen.getByRole("heading", { name: "Hello MD" })).toBeInTheDocument();

    rerender(
      <FileViewer
        file={makeFile("main.py", "text/x-python")}
        content="print('hi')"
        highlighter={highlighter}
        locale="en"
      />,
    );
    expect(screen.getByText("python")).toBeInTheDocument();
    expect(screen.getByText("1")).toBeInTheDocument();

    rerender(
      <FileViewer
        file={makeFile("report.pdf", "application/pdf")}
        contentUrl="https://cdn.example/report.pdf"
        locale="en"
      />,
    );
    expect(screen.getByText("PDF preview deferred until viewed")).toBeInTheDocument();

    rerender(
      <FileViewer
        file={makeFile("chart.png", "image/png")}
        contentUrl="https://cdn.example/chart.png"
        locale="en"
      />,
    );
    expect(screen.getByRole("img", { name: "chart.png" })).toHaveAttribute(
      "src",
      "https://cdn.example/chart.png",
    );

    rerender(<FileViewer file={makeFile("archive.zip", "application/zip")} locale="en" />);
    expect(screen.getByText("Binary file preview is not supported")).toBeInTheDocument();
  });

  it("handles empty, loading, and error states cleanly", () => {
    const { rerender } = render(<FileViewer file={null} locale="th" />);
    expect(screen.getByText("เลือกไฟล์เพื่อดูเนื้อหา")).toBeInTheDocument();

    rerender(<FileViewer file={makeFile("a.txt", "text/plain")} isLoading locale="en" />);
    expect(screen.getByRole("status", { name: "Loading..." })).toBeInTheDocument();

    rerender(<FileViewer file={makeFile("a.txt", "text/plain")} error="Permission denied" locale="en" />);
    expect(screen.getByRole("alert")).toHaveTextContent("Permission denied");
  });
});
