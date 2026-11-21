/**
 * Unit tests for useMemory hook.
 *
 * Purpose: Verify memory CRUD, search, export, and memory-enabled toggle via apiClient.request.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";

import { useMemory } from "./use-memory";

function createWrapper(): React.FC<{ readonly children: React.ReactNode }> {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }) =>
    React.createElement(QueryClientProvider, { client }, children);
}

describe("useMemory", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("loads memories and performs create, update, delete, and toggle", async () => {
    const reqSpy = vi.spyOn(apiClient, "request").mockImplementation(async (path, opts) => {
      if (path === "/v1/memories" && !opts?.method) {
        return [
          {
            id: "mem-1",
            content: "Prefers TypeScript",
            created_at: "2026-11-20T00:00:00Z",
            updated_at: "2026-11-20T00:00:00Z",
          },
        ];
      }
      if (path === "/v1/memories/settings" && !opts?.method) {
        return { enabled: true };
      }
      if (path === "/v1/memories/settings" && opts?.method === "PATCH") {
        return { enabled: false };
      }
      return { ok: true };
    });

    const { result } = renderHook(() => useMemory(), { wrapper: createWrapper() });

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.memories).toHaveLength(1);
    expect(result.current.memoryEnabled).toBe(true);

    await act(async () => {
      await result.current.createMemory({ content: "Uses pnpm", category: "tools" });
      await result.current.updateMemory("mem-1", { content: "Prefers strict TS" });
      await result.current.deleteMemory("mem-1");
      await result.current.setMemoryEnabled(false);
    });

    expect(reqSpy).toHaveBeenCalledWith("/v1/memories", {
      method: "POST",
      body: { content: "Uses pnpm", category: "tools" },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/memories/mem-1", {
      method: "PATCH",
      body: { content: "Prefers strict TS" },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/memories/mem-1", { method: "DELETE" });
    await waitFor(() => expect(result.current.memoryEnabled).toBe(false));
  });

  it("searches and exports memories", async () => {
    const reqSpy = vi.spyOn(apiClient, "request").mockImplementation(async (path) => {
      if (path === "/v1/memories/search?q=pnpm") {
        return [{ id: "mem-2", content: "Uses pnpm", created_at: "", updated_at: "" }];
      }
      if (path === "/v1/memories/export") {
        return { exported_at: "2026-11-21T00:00:00Z", items: [] };
      }
      if (path === "/v1/memories/settings") return { enabled: true };
      return [];
    });

    const { result } = renderHook(() => useMemory(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    const found = await result.current.searchMemories("pnpm");
    const exported = await result.current.exportMemories();

    expect(found).toHaveLength(1);
    expect(exported.exported_at).toBe("2026-11-21T00:00:00Z");
    expect(reqSpy).toHaveBeenCalledWith("/v1/memories/search?q=pnpm");
    expect(reqSpy).toHaveBeenCalledWith("/v1/memories/export");
  });
});
