/**
 * Unit tests for useConnectors hook.
 *
 * Purpose: Verify catalog/accounts/MCP server queries and connect/disconnect/reauth/CRUD/tool toggle mutations.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";

import { useConnectors } from "./use-connectors";

function createWrapper(): React.FC<{ readonly children: React.ReactNode }> {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }) =>
    React.createElement(QueryClientProvider, { client }, children);
}

describe("useConnectors", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("loads catalog, accounts, and MCP servers and performs connect/reauth/disconnect", async () => {
    const reqSpy = vi.spyOn(apiClient, "request").mockImplementation(async (path, opts) => {
      if (path === "/v1/connectors/catalog") {
        return [
          {
            id: "github",
            name: "GitHub",
            provider: "github",
            description: "Repos",
            auth_type: "oauth2",
          },
        ];
      }
      if (path === "/v1/connectors/accounts" && !opts?.method) {
        return [
          {
            id: "acc-1",
            connector_id: "github",
            provider: "github",
            label: "Work",
            status: "connected",
            connected_at: "2026-11-20T00:00:00Z",
          },
        ];
      }
      if (path === "/v1/mcp/servers" && !opts?.method) {
        return [
          {
            id: "mcp-1",
            name: "Docs MCP",
            url: "https://mcp.local/sse",
            enabled: true,
            tools: [{ name: "search", enabled: true }],
          },
        ];
      }
      return { ok: true };
    });

    const { result } = renderHook(() => useConnectors(), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.catalog).toHaveLength(1);
    expect(result.current.accounts).toHaveLength(1);
    expect(result.current.mcpServers).toHaveLength(1);

    await act(async () => {
      await result.current.connectAccount({ connector_id: "github", label: "Personal" });
      await result.current.reauthAccount("acc-1");
      await result.current.disconnectAccount("acc-1");
    });

    expect(reqSpy).toHaveBeenCalledWith("/v1/connectors/accounts", {
      method: "POST",
      body: { connector_id: "github", label: "Personal" },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/connectors/accounts/acc-1/reauth", {
      method: "POST",
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/connectors/accounts/acc-1", {
      method: "DELETE",
    });
  });

  it("performs MCP server CRUD and tool toggle", async () => {
    const reqSpy = vi.spyOn(apiClient, "request").mockResolvedValue([]);
    const { result } = renderHook(() => useConnectors(), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isLoading).toBe(false));

    await act(async () => {
      await result.current.createMcpServer({ name: "Local", url: "http://localhost:9000" });
      await result.current.updateMcpServer("mcp-1", { enabled: false });
      await result.current.toggleMcpTool("mcp-1", "search", false);
      await result.current.deleteMcpServer("mcp-1");
    });

    expect(reqSpy).toHaveBeenCalledWith("/v1/mcp/servers", {
      method: "POST",
      body: { name: "Local", url: "http://localhost:9000" },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/mcp/servers/mcp-1", {
      method: "PATCH",
      body: { enabled: false },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/mcp/servers/mcp-1/tools/search", {
      method: "PATCH",
      body: { enabled: false },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/mcp/servers/mcp-1", {
      method: "DELETE",
    });
  });
});
