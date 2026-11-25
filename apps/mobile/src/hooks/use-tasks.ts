/**
 * TanStack Query hooks for listing, creating, inspecting, and cancelling tasks.
 */

import type { CreateTaskRequest, Page, TaskDetailResponse, TaskResponse, TaskSummary } from "@agent/contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "@/lib/api-client";

export const taskKeys = {
  all: ["tasks"] as const,
  list: (limit: number) => ["tasks", "list", limit] as const,
  detail: (taskId: string) => ["tasks", "detail", taskId] as const,
};

export function useTasks(limit = 20) {
  return useQuery<Page<TaskSummary>>({
    queryKey: taskKeys.list(limit),
    queryFn: () => apiClient.listTasks({ limit }),
    staleTime: 15_000,
  });
}

export function useTaskDetail(taskId: string | undefined) {
  return useQuery<TaskDetailResponse>({
    queryKey: taskKeys.detail(taskId ?? ""),
    queryFn: () => apiClient.getTask(taskId!),
    enabled: Boolean(taskId),
  });
}

export function useCreateTask() {
  const queryClient = useQueryClient();
  return useMutation<TaskResponse, Error, CreateTaskRequest>({
    mutationFn: (body) => apiClient.createTask(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: taskKeys.all });
    },
  });
}

export function useCancelTask() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (taskId: string) => apiClient.cancelTask(taskId),
    onSuccess: (_data, taskId) => {
      void queryClient.invalidateQueries({ queryKey: taskKeys.detail(taskId) });
      void queryClient.invalidateQueries({ queryKey: taskKeys.all });
    },
  });
}
