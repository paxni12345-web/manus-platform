import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { McpServerForm } from "./McpServerForm";

afterEach(cleanup);

describe("McpServerForm", () => {
  it("rejects non-https URLs such as http:// or javascript:", () => {
    const onSubmit = vi.fn();
    render(<McpServerForm onSubmit={onSubmit} />);

    fireEvent.change(screen.getByLabelText("Server name"), { target: { value: "Local MCP" } });
    fireEvent.change(screen.getByLabelText("Server URL (https://)"), {
      target: { value: "http://localhost:8080/mcp" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add Server" }));

    expect(screen.getByRole("alert")).toHaveTextContent("MCP server URL must use https://.");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("submits valid https:// server URL", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<McpServerForm onSubmit={onSubmit} />);

    fireEvent.change(screen.getByLabelText("Server name"), { target: { value: "Docs MCP" } });
    fireEvent.change(screen.getByLabelText("Server URL (https://)"), {
      target: { value: "https://mcp.example.com/sse" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add Server" }));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        name: "Docs MCP",
        url: "https://mcp.example.com/sse",
      });
    });
  });
});
