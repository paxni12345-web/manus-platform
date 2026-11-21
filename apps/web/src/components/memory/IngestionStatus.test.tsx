/**
 * Unit tests for IngestionStatus verifying status badges, error messages, and delete button.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { KnowledgeDoc } from "@/hooks/use-knowledge";

import { IngestionStatus } from "./IngestionStatus";

const DOCS: KnowledgeDoc[] = [
  {
    id: "d1",
    title: "Architecture",
    filename: "arch.md",
    mime: "text/markdown",
    size_bytes: 2048,
    chunk_count: 5,
    status: "ready",
    created_at: "2026-11-10T00:00:00Z",
  },
  {
    id: "d2",
    title: "Broken PDF",
    filename: "broken.pdf",
    mime: "application/pdf",
    size_bytes: 1024,
    chunk_count: 0,
    status: "failed",
    error_message: "Parse error on page 1",
    created_at: "2026-11-10T00:00:00Z",
  },
];

describe("IngestionStatus", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders ingestion statuses, error message, and triggers delete", () => {
    const onDelete = vi.fn();
    render(<IngestionStatus docs={DOCS} onDelete={onDelete} locale="en" />);

    expect(screen.getByText("Architecture")).toBeInTheDocument();
    expect(screen.getByText("ready")).toBeInTheDocument();
    expect(screen.getByText("Parse error on page 1")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Delete Architecture" }));
    expect(onDelete).toHaveBeenCalledWith("d1");
  });
});
