/**
 * Keyset-paginated task list hook backed by TanStack Query infinite queries and ApiClient.
 *
 * Purpose: Fetch and paginate user tasks cleanly with status filtering, search, and cache invalidation.
 * Constraints: Zero `any`, strictly typed against @agent/contracts Page<TaskSummary>, < 110 LOC.
 */

"use client";

import type { CreateTaskRequest, TaskResponse, TaskStatus, TaskSummary } from "@agent/contracts";
import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useMemo } from "react";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export interface UseTasksOptions {
  readonly limit?: number;
  readonly statusFilter?: TaskStatus | "all";
  readonly search?: string;
  readonly enabled?: boolean;
}

export interface UseTasksResult {
  readonly tasks: readonly TaskSummary[];
  readonly allTasks: readonly TaskSummary[];
  readonly isLoading: boolean;
  readonly isFetchingNextPage: boolean;
  readonly isError: boolean;
  readonly error: ApiClientError | Error | null;
  readonly hasNextPage: boolean;
  readonly fetchNextPage: () => Promise<unknown>;
  readonly refetch: () => Promise<unknown>;
  readonly createTask: (body: CreateTaskRequest) => Promise<TaskResponse>;
  readonly isCreating: boolean;
}

export const TASKS_QUERY_KEY = ["tasks"] as const;

/** Query paginated task summaries via cursor keyset pagination with filtering and creation mutation. */
export function useTasks(options: UseTasksOptions = {}): UseTasksResult {
  const limit = options.limit ?? 20;
  const statusFilter = options.statusFilter ?? "all";
  const search = options.search?.trim().toLowerCase() ?? "";
  const enabled = options.enabled ?? true;
  const queryClient = useQueryClient();

  const query = useInfiniteQuery({
    queryKey: [...TASKS_QUERY_KEY, { limit }],
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => apiClient.listTasks({ cursor: pageParam, limit }),
    getNextPageParam: (lastPage) =>
      lastPage.has_more ? (lastPage.next_cursor ?? undefined) : undefined,
    enabled,
  });

  const createMutation = useMutation({
    mutationFn: (body: CreateTaskRequest) => apiClient.createTask(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: TASKS_QUERY_KEY });
    },
  });

  const allTasks = useMemo<readonly TaskSummary[]>(() => {
    const pages = query.data?.pages ?? [];
    const seen = new Set<string>();
    const items: TaskSummary[] = [];
    for (const page of pages) {
      for (const task of page.items) {
        if (!seen.has(task.id)) {
          seen.add(task.id);
          items.push(task);
        }
      }
    }
    return items;
  }, [query.data]);

  const tasks = useMemo<readonly TaskSummary[]>(() => {
    return allTasks.filter((task) => {
      if (statusFilter !== "all" && task.status !== statusFilter) return false;
      if (search && !task.title.toLowerCase().includes(search)) return false;
      return true;
    });
  }, [allTasks, search, statusFilter]);

  return {
    tasks,
    allTasks,
    isLoading: query.isLoading,
    isFetchingNextPage: query.isFetchingNextPage,
    isError: query.isError,
    error: (query.error as ApiClientError | Error | null) ?? null,
    hasNextPage: Boolean(query.hasNextPage),
    fetchNextPage: () => query.fetchNextPage(),
    refetch: () => query.refetch(),
    createTask: (body) => createMutation.mutateAsync(body),
    isCreating: createMutation.isPending,
  };
}
