/**
 * Knowledge base documents hook backed by TanStack Query and apiClient.request.
 *
 * Purpose: Upload, list, and delete knowledge documents with live ingest status polling.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export type KnowledgeIngestStatus = "pending" | "processing" | "ready" | "failed";

export interface KnowledgeDoc {
  readonly id: string;
  readonly title: string;
  readonly filename: string;
  readonly mime: string;
  readonly size_bytes: number;
  readonly chunk_count: number;
  readonly status: KnowledgeIngestStatus;
  readonly error_message?: string | null;
  readonly created_at: string;
}

export interface UploadKnowledgeDocInput {
  readonly title: string;
  readonly filename: string;
  readonly mime: string;
  readonly content: string;
}

export interface UseKnowledgeOptions {
  readonly enabled?: boolean;
  readonly pollIntervalMs?: number;
}

const enc = encodeURIComponent;
const ACTIVE_INGEST_STATUSES = new Set<KnowledgeIngestStatus>(["pending", "processing"]);

/** Manage knowledge base documents and automatically poll while any document is ingesting. */
export function useKnowledge(options: UseKnowledgeOptions = {}) {
  const { enabled = true, pollIntervalMs = 2000 } = options;
  const queryClient = useQueryClient();

  const docsQuery = useQuery({
    queryKey: ["knowledge", "docs"],
    queryFn: () => apiClient.request<KnowledgeDoc[]>("/v1/knowledge/docs"),
    enabled,
    refetchInterval: (query) => {
      const items = query.state.data;
      if (!items) return false;
      return items.some((doc) => ACTIVE_INGEST_STATUSES.has(doc.status))
        ? pollIntervalMs
        : false;
    },
  });

  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ["knowledge", "docs"] });

  const uploadMutation = useMutation({
    mutationFn: (input: UploadKnowledgeDocInput) =>
      apiClient.request<KnowledgeDoc>("/v1/knowledge/docs", {
        method: "POST",
        body: input,
      }),
    onSuccess: invalidate,
  });

  const deleteMutation = useMutation({
    mutationFn: (docId: string) =>
      apiClient.request<void>(`/v1/knowledge/docs/${enc(docId)}`, {
        method: "DELETE",
      }),
    onSuccess: invalidate,
  });

  const docs = docsQuery.data ?? [];
  const hasActiveIngest = docs.some((doc) => ACTIVE_INGEST_STATUSES.has(doc.status));

  return {
    docs,
    hasActiveIngest,
    isLoading: docsQuery.isLoading,
    isUploading: uploadMutation.isPending,
    error: (docsQuery.error as ApiClientError | Error | null) ?? null,
    uploadDoc: (input: UploadKnowledgeDocInput) => uploadMutation.mutateAsync(input),
    deleteDoc: (docId: string) => deleteMutation.mutateAsync(docId),
    refetch: () => docsQuery.refetch(),
  };
}
