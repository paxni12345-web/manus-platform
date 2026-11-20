/**
 * Unit tests for FileTree verifying folder expand/collapse and WAI-ARIA keyboard navigation.
 *
 * Purpose: Confirm tree sorting, folder toggling via click/keys, Arrow/Home/End focus movement, and selection.
 * Constraints: Zero `any`, tests accessible tree/treeitem semantics, < 105 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { FileRef } from "@agent/contracts";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { FileTree } from "./FileTree";

const SAMPLE_FILES: readonly FileRef[] = [
  {
    id: "01JF1",
    task_id: "01JT1",
    path: "src/index.ts",
    mime: "text/typescript",
    size: 256,
    storage_key: "k1",
    is_deliverable: false,
  },
  {
    id: "01JF2",
    task_id: "01JT1",
    path: "README.md",
    mime: "text/markdown",
    size: 512,
    storage_key: "k2",
    is_deliverable: true,
  },
];

describe("FileTree", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders folders before files and expands/collapses folders cleanly", () => {
    render(<FileTree files={SAMPLE_FILES} locale="en" />);
    const treeItems = screen.getAllByRole("treeitem");
    expect(treeItems[0]).toHaveTextContent("src");
    expect(treeItems[1]).toHaveTextContent("index.ts");
    expect(treeItems[2]).toHaveTextContent("README.md");

    const srcFolder = treeItems[0]!;
    expect(srcFolder).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(srcFolder);
    expect(srcFolder).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("index.ts")).not.toBeInTheDocument();

    fireEvent.click(srcFolder);
    expect(srcFolder).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("index.ts")).toBeInTheDocument();
  });

  it("supports keyboard navigation and Enter selection across folders and files", () => {
    const onSelectFile = vi.fn();
    render(<FileTree files={SAMPLE_FILES} onSelectFile={onSelectFile} locale="en" />);

    const srcFolder = screen.getByRole("treeitem", { name: /src/i });
    srcFolder.focus();

    fireEvent.keyDown(srcFolder, { key: "ArrowLeft" });
    expect(srcFolder).toHaveAttribute("aria-expanded", "false");

    fireEvent.keyDown(srcFolder, { key: "ArrowRight" });
    expect(srcFolder).toHaveAttribute("aria-expanded", "true");

    fireEvent.keyDown(srcFolder, { key: "ArrowDown" });
    const indexItem = screen.getByRole("treeitem", { name: /index\.ts/i });
    expect(indexItem).toHaveFocus();

    fireEvent.keyDown(indexItem, { key: "Enter" });
    expect(onSelectFile).toHaveBeenCalledWith(SAMPLE_FILES[0]);

    fireEvent.keyDown(indexItem, { key: "End" });
    const readmeItem = screen.getByRole("treeitem", { name: /README\.md/i });
    expect(readmeItem).toHaveFocus();
  });
});
