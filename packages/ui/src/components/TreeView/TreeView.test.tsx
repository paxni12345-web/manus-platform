import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { TreeView, type TreeNode } from "./TreeView";

const treeData: TreeNode[] = [
  {
    id: "docs",
    label: "docs",
    children: [
      { id: "guide", label: "guide.md" },
      { id: "api", label: "api.md" },
    ],
  },
  { id: "readme", label: "README.md" },
];

describe("TreeView", () => {
  it("expands and collapses nodes with ArrowRight and ArrowLeft", () => {
    const onExpandedChange = vi.fn();
    render(<TreeView items={treeData} onExpandedChange={onExpandedChange} />);

    const docsItem = screen.getByRole("treeitem", { name: "docs" });
    expect(docsItem).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("treeitem", { name: "guide.md" })).not.toBeInTheDocument();

    fireEvent.keyDown(docsItem, { key: "ArrowRight" });
    expect(docsItem).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("treeitem", { name: "guide.md" })).toBeInTheDocument();
    expect(onExpandedChange).toHaveBeenCalledWith(["docs"]);

    fireEvent.keyDown(docsItem, { key: "ArrowLeft" });
    expect(docsItem).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("treeitem", { name: "guide.md" })).not.toBeInTheDocument();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <TreeView items={treeData} defaultExpandedIds={["docs"]} defaultSelectedId="guide" />,
    );
    await expectNoA11yViolations(container);
  });
});
