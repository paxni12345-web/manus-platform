/**
 * Unit tests for AgentTree verifying hierarchy rendering and detail selection.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AgentTree, type AgentTreeNode } from "./AgentTree";

const SAMPLE_NODES: AgentTreeNode[] = [
  {
    id: "ag_root",
    parentId: null,
    role: "planner",
    state: "completed",
    costUsd: "0.0500",
  },
  {
    id: "ag_child",
    parentId: "ag_root",
    role: "researcher",
    state: "running",
    costUsd: "0.1200",
  },
];

describe("AgentTree", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders nodes with cost/status and shows details on click", () => {
    const onSelect = vi.fn();
    const { rerender } = render(
      <AgentTree nodes={SAMPLE_NODES} onSelectAgent={onSelect} />,
    );

    expect(screen.getByText("planner")).toBeInTheDocument();
    expect(screen.getByText("researcher")).toBeInTheDocument();
    expect(screen.getByText("$0.1200")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /researcher/i }));
    expect(onSelect).toHaveBeenCalledWith(SAMPLE_NODES[1]);

    rerender(
      <AgentTree
        nodes={SAMPLE_NODES}
        selectedAgentId="ag_child"
        onSelectAgent={onSelect}
      />,
    );
    expect(screen.getByLabelText("Selected agent details")).toHaveTextContent(
      "researcher (ag_child)",
    );
  });
});
