/**
 * User memory management hook backed by TanStack Query and apiClient.request.
 *
 * Purpose: Perform memory CRUD, semantic/text search, JSON export, and memory-enabled toggle.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export interface MemoryItem {
  readonly id: string;
  readonly content: string;
  readonly category?: string;
  readonly source_task_id?: string | null;
  readonly created_at: string;
  readonly updated_at: string;
}

export interface CreateMemoryInput {
  readonly content: string;
  readonly category?: string;
}

export interface UpdateMemoryInput {
  readonly content?: string;
  readonly category?: string;
}

export interface MemorySettings {
  readonly enabled: boolean;
}

export interface MemoryExportPayload {
  readonly exported_at: string;
  readonly items: readonly MemoryItem[];
}

export interface UseMemoryOptions {
  readonly search?: string;
  readonly enabled?: boolean;
}

const enc = encodeURIComponent;

/** Manage user memories, search, export, and memory-enabled preference. */
export function useMemory(options: UseMemoryOptions = {}) {
  const { search = "", enabled = true } = options;
  const queryClient = useQueryClient();
  const trimmedSearch = search.trim();

  const listQuery = useQuery({
    queryKey: ["memories", "list", { search: trimmedSearch }],
    queryFn: () =>
      trimmedSearch
        ? apiClient.request<MemoryItem[]>(`/v1/memories/search?q=${enc(trimmedSearch)}`)
        : apiClient.request<MemoryItem[]>("/v1/memories"),
    enabled,
  });

  const settingsQuery = useQuery({
    queryKey: ["memories", "settings"],
    queryFn: () => apiClient.request<MemorySettings>("/v1/memories/settings"),
    enabled,
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["memories", "list"] });

  const createMutation = useMutation({
    mutationFn: (input: CreateMemoryInput) =>
      apiClient.request<MemoryItem>("/v1/memories", { method: "POST", body: input }),
    onSuccess: invalidate,
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateMemoryInput }) =>
      apiClient.request<MemoryItem>(`/v1/memories/${enc(id)}`, {
        method: "PATCH",
        body: input,
      }),
    onSuccess: invalidate,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<void>(`/v1/memories/${enc(id)}`, { method: "DELETE" }),
    onSuccess: invalidate,
  });

  const toggleMutation = useMutation({
    mutationFn: (nextEnabled: boolean) =>
      apiClient.request<MemorySettings>("/v1/memories/settings", {
        method: "PATCH",
        body: { enabled: nextEnabled },
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["memories", "settings"], updated);
    },
  });

  const searchMemories = useCallback(
    (queryText: string) =>
      apiClient.request<MemoryItem[]>(`/v1/memories/search?q=${enc(queryText.trim())}`),
    [],
  );

  const exportMemories = useCallback(
    () => apiClient.request<MemoryExportPayload>("/v1/memories/export"),
    [],
  );

  return {
    memories: listQuery.data ?? [],
    memoryEnabled: settingsQuery.data?.enabled ?? true,
    isLoading: listQuery.isLoading || settingsQuery.isLoading,
    error:
      ((listQuery.error ?? settingsQuery.error) as ApiClientError | Error | null) ?? null,
    createMemory: (input: CreateMemoryInput) => createMutation.mutateAsync(input),
    updateMemory: (id: string, input: UpdateMemoryInput) =>
      updateMutation.mutateAsync({ id, input }),
    deleteMemory: (id: string) => deleteMutation.mutateAsync(id),
    setMemoryEnabled: (nextEnabled: boolean) => toggleMutation.mutateAsync(nextEnabled),
    searchMemories,
    exportMemories,
    refetch: () => listQuery.refetch(),
  };
}
