/**
 * Scheduled tasks and triggers hook backed by TanStack Query and apiClient.request.
 *
 * Purpose: Manage schedule CRUD, pause/resume, manual run-now, and trigger history.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export type ScheduleStatus = "active" | "paused";

export interface ScheduleItem {
  readonly id: string;
  readonly name: string;
  readonly cron: string;
  readonly timezone: string;
  readonly prompt: string;
  readonly status: ScheduleStatus;
  readonly next_run_at?: string | null;
  readonly last_run_at?: string | null;
}

export interface ScheduleTrigger {
  readonly id: string;
  readonly schedule_id: string;
  readonly task_id?: string | null;
  readonly triggered_at: string;
  readonly status: "pending" | "dispatched" | "failed";
}

export interface CreateScheduleInput {
  readonly name: string;
  readonly cron: string;
  readonly timezone?: string;
  readonly prompt: string;
}

export interface UpdateScheduleInput {
  readonly name?: string;
  readonly cron?: string;
  readonly timezone?: string;
  readonly prompt?: string;
}

export interface UseSchedulesOptions {
  readonly scheduleId?: string | null;
  readonly enabled?: boolean;
}

const enc = encodeURIComponent;

/** Manage recurring schedules, pause/resume, run-now, and trigger logs. */
export function useSchedules(options: UseSchedulesOptions = {}) {
  const { scheduleId, enabled = true } = options;
  const queryClient = useQueryClient();

  const schedulesQuery = useQuery({
    queryKey: ["schedules"],
    queryFn: () => apiClient.request<ScheduleItem[]>("/v1/schedules"),
    enabled,
  });

  const triggersQuery = useQuery({
    queryKey: ["schedules", scheduleId, "triggers"],
    queryFn: () =>
      apiClient.request<ScheduleTrigger[]>(
        scheduleId ? `/v1/schedules/${enc(scheduleId)}/triggers` : "/v1/schedules/triggers",
      ),
    enabled,
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["schedules"] });

  const createMutation = useMutation({
    mutationFn: (input: CreateScheduleInput) =>
      apiClient.request<ScheduleItem>("/v1/schedules", { method: "POST", body: input }),
    onSuccess: invalidate,
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateScheduleInput }) =>
      apiClient.request<ScheduleItem>(`/v1/schedules/${enc(id)}`, {
        method: "PATCH",
        body: input,
      }),
    onSuccess: invalidate,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<void>(`/v1/schedules/${enc(id)}`, { method: "DELETE" }),
    onSuccess: invalidate,
  });

  const pauseMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<ScheduleItem>(`/v1/schedules/${enc(id)}/pause`, { method: "POST" }),
    onSuccess: invalidate,
  });

  const resumeMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<ScheduleItem>(`/v1/schedules/${enc(id)}/resume`, { method: "POST" }),
    onSuccess: invalidate,
  });

  const runNowMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<ScheduleTrigger>(`/v1/schedules/${enc(id)}/run`, { method: "POST" }),
    onSuccess: invalidate,
  });

  return {
    schedules: schedulesQuery.data ?? [],
    triggers: triggersQuery.data ?? [],
    isLoading: schedulesQuery.isLoading || triggersQuery.isLoading,
    error:
      ((schedulesQuery.error ?? triggersQuery.error) as ApiClientError | Error | null) ?? null,
    createSchedule: (input: CreateScheduleInput) => createMutation.mutateAsync(input),
    updateSchedule: (id: string, input: UpdateScheduleInput) =>
      updateMutation.mutateAsync({ id, input }),
    deleteSchedule: (id: string) => deleteMutation.mutateAsync(id),
    pauseSchedule: (id: string) => pauseMutation.mutateAsync(id),
    resumeSchedule: (id: string) => resumeMutation.mutateAsync(id),
    runNow: (id: string) => runNowMutation.mutateAsync(id),
    refetch: () => schedulesQuery.refetch(),
  };
}
