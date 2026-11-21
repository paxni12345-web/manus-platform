import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);

import type { McpToolConfig } from "@/hooks/use-connectors";

import { McpToolList } from "./McpToolList";

const TOOLS: McpToolConfig[] = [
  { name: "search_docs", description: "Search internal docs", enabled: true },
  { name: "delete_doc", description: "Delete a document", enabled: false },
];

describe("McpToolList", () => {
  it("renders empty state when no tools exist", () => {
    render(<McpToolList serverId="srv-1" tools={[]} onToggleTool={vi.fn()} />);
    expect(screen.getByText("No tools reported by this server.")).toBeInTheDocument();
  });

  it("renders tools and toggles enabled state on switch click", () => {
    const onToggleTool = vi.fn();
    render(<McpToolList serverId="srv-1" tools={TOOLS} onToggleTool={onToggleTool} />);

    const searchSwitch = screen.getByRole("switch", { name: "Toggle search_docs" });
    expect(searchSwitch).toHaveAttribute("aria-checked", "true");

    fireEvent.click(searchSwitch);
    expect(onToggleTool).toHaveBeenCalledWith("srv-1", "search_docs", false);

    const deleteSwitch = screen.getByRole("switch", { name: "Toggle delete_doc" });
    expect(deleteSwitch).toHaveAttribute("aria-checked", "false");
    fireEvent.click(deleteSwitch);
    expect(onToggleTool).toHaveBeenCalledWith("srv-1", "delete_doc", true);
  });
});
