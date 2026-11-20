/**
 * Unit tests for DeliverableCard verifying complete artifact metadata and action callbacks.
 *
 * Purpose: Ensure deliverable name, relative path, description, size, MIME, preview, and download render.
 * Constraints: Zero `any`, localized Thai/English metadata coverage, < 85 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { FileRef } from "@agent/contracts";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DeliverableCard } from "./DeliverableCard";

const SAMPLE_FILE: FileRef = {
  id: "01JFILE001",
  task_id: "01JTASK001",
  path: "reports/q4-summary.md",
  mime: "text/markdown",
  size: 2048,
  storage_key: "tasks/1/reports/q4-summary.md",
  is_deliverable: true,
};

describe("DeliverableCard", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders file title, relative path, description, formatted size, MIME, and action buttons", async () => {
    const onPreview = vi.fn();
    const onDownload = vi.fn();
    const fetchSignedUrl = vi.fn(async () => ({
      url: "https://cdn.example/q4-summary.md",
      expires_at: "2099-01-01T00:00:00Z",
    }));

    render(
      <DeliverableCard
        file={SAMPLE_FILE}
        description="Executive revenue breakdown for Q4"
        onPreview={onPreview}
        fetchSignedUrl={fetchSignedUrl}
        onDownload={onDownload}
        locale="en"
      />,
    );

    expect(screen.getByRole("article", { name: "q4-summary.md" })).toBeInTheDocument();
    expect(screen.getByText("q4-summary.md")).toBeInTheDocument();
    expect(screen.getByText("reports/q4-summary.md")).toBeInTheDocument();
    expect(screen.getByText("Executive revenue breakdown for Q4")).toBeInTheDocument();
    expect(screen.getByText("2 KB")).toBeInTheDocument();
    expect(screen.getByText("text/markdown")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Open" }));
    expect(onPreview).toHaveBeenCalledWith(SAMPLE_FILE);

    fireEvent.click(screen.getByRole("button", { name: "Download file" }));
    await waitFor(() => {
      expect(onDownload).toHaveBeenCalledWith("https://cdn.example/q4-summary.md", "q4-summary.md");
    });
  });

  it("renders in Thai default without preview button when onPreview is omitted", () => {
    render(<DeliverableCard file={SAMPLE_FILE} locale="th" />);
    expect(screen.queryByRole("button", { name: "เปิด" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "ดาวน์โหลดไฟล์" })).toBeInTheDocument();
  });
});
