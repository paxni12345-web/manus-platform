/**
 * Unit tests for KnowledgeUploader verifying file type/size validation and upload payload.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { KnowledgeUploader } from "./KnowledgeUploader";

describe("KnowledgeUploader", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("rejects unsupported file types and oversized files", () => {
    const onUpload = vi.fn();
    render(<KnowledgeUploader onUpload={onUpload} maxSizeBytes={100} locale="en" />);

    const fileInput = screen.getByLabelText("Select document");

    const badFile = new File(["binary"], "malware.exe", { type: "application/x-msdownload" });
    fireEvent.change(fileInput, { target: { files: [badFile] } });
    expect(screen.getByRole("alert")).toHaveTextContent("Unsupported file type");

    const bigFile = new File(["x".repeat(200)], "notes.txt", { type: "text/plain" });
    fireEvent.change(fileInput, { target: { files: [bigFile] } });
    expect(screen.getByRole("alert")).toHaveTextContent("File size exceeds");
  });

  it("reads and uploads a valid document", async () => {
    const onUpload = vi.fn().mockResolvedValue(undefined);
    render(<KnowledgeUploader onUpload={onUpload} locale="en" />);

    const validFile = new File(["Hello world"], "guide.md", { type: "text/markdown" });
    Object.defineProperty(validFile, "text", {
      value: vi.fn().mockResolvedValue("Hello world"),
    });

    fireEvent.change(screen.getByLabelText("Select document"), { target: { files: [validFile] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload document" }));

    await waitFor(() => {
      expect(onUpload).toHaveBeenCalledWith({
        title: "guide",
        filename: "guide.md",
        mime: "text/markdown",
        content: "Hello world",
      });
    });
  });
});
