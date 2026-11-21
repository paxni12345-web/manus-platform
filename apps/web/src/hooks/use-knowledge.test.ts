/**
 * Unit tests for useKnowledge hook.
 *
 * Purpose: Verify knowledge doc listing, upload, delete, and live ingest status polling.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";

import { useKnowledge } from "./use-knowledge";

function createWrapper(): React.FC<{ readonly children: React.ReactNode }> {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }) =>
    React.createElement(QueryClientProvider, { client }, children);
}

describe("useKnowledge", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("uploads and deletes knowledge docs via apiClient.request", async () => {
    const reqSpy = vi.spyOn(apiClient, "request").mockImplementation(async (path, opts) => {
      if (path === "/v1/knowledge/docs" && !opts?.method) {
        return [
          {
            id: "doc-1",
            title: "Architecture",
            filename: "arch.md",
            mime: "text/markdown",
            size_bytes: 120,
            chunk_count: 3,
            status: "ready",
            created_at: "2026-11-20T00:00:00Z",
          },
        ];
      }
      if (path === "/v1/knowledge/docs" && opts?.method === "POST") {
        return {
          id: "doc-2",
          title: "Runbook",
          filename: "runbook.md",
          mime: "text/markdown",
          size_bytes: 200,
          chunk_count: 0,
          status: "pending",
          created_at: "2026-11-21T00:00:00Z",
        };
      }
      return undefined;
    });

    const { result } = renderHook(() => useKnowledge(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    expect(result.current.docs).toHaveLength(1);
    expect(result.current.hasActiveIngest).toBe(false);

    await act(async () => {
      await result.current.uploadDoc({
        title: "Runbook",
        filename: "runbook.md",
        mime: "text/markdown",
        content: "# Runbook",
      });
      await result.current.deleteDoc("doc-1");
    });

    expect(reqSpy).toHaveBeenCalledWith("/v1/knowledge/docs", {
      method: "POST",
      body: {
        title: "Runbook",
        filename: "runbook.md",
        mime: "text/markdown",
        content: "# Runbook",
      },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/knowledge/docs/doc-1", {
      method: "DELETE",
    });
  });

  it("polls for live ingest status until all docs become ready", async () => {
    let allowReady = false;
    vi.spyOn(apiClient, "request").mockImplementation(async () => {
      return [
        {
          id: "doc-1",
          title: "Spec",
          filename: "spec.md",
          mime: "text/markdown",
          size_bytes: 500,
          chunk_count: allowReady ? 5 : 0,
          status: allowReady ? "ready" : "processing",
          created_at: "2026-11-21T00:00:00Z",
        },
      ];
    });

    const { result } = renderHook(
      () => useKnowledge({ pollIntervalMs: 30 }),
      { wrapper: createWrapper() },
    );

    await waitFor(() => expect(result.current.docs[0]?.status).toBe("processing"));
    expect(result.current.hasActiveIngest).toBe(true);

    allowReady = true;
    await waitFor(() => expect(result.current.docs[0]?.status).toBe("ready"));
    expect(result.current.hasActiveIngest).toBe(false);
    expect(result.current.docs[0]?.chunk_count).toBe(5);
  });
});
