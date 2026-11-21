/**
 * Task templates hook backed by TanStack Query and apiClient.request.
 *
 * Purpose: List task templates, fetch template details, and instantiate a task from a template.
 */

"use client";

import type { TaskResponse } from "@agent/contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export interface TemplateVariable {
  readonly name: string;
  readonly label: string;
  readonly required?: boolean;
  readonly default_value?: string;
}

export interface TemplateSummary {
  readonly id: string;
  readonly title: string;
  readonly description: string;
  readonly category: string;
  readonly mode: "fast" | "deep";
}

export interface TemplateDetail extends TemplateSummary {
  readonly prompt_template: string;
  readonly variables: readonly TemplateVariable[];
}

export interface InstantiateTemplateInput {
  readonly variables?: Readonly<Record<string, string>>;
  readonly title?: string;
}

export interface UseTemplatesOptions {
  readonly templateId?: string | null;
  readonly category?: string;
  readonly enabled?: boolean;
}

const enc = encodeURIComponent;

/** Query task templates, inspect template detail, and instantiate tasks from templates. */
export function useTemplates(options: UseTemplatesOptions = {}) {
  const { templateId = null, category, enabled = true } = options;
  const queryClient = useQueryClient();

  const listPath = category
    ? `/v1/templates?category=${enc(category)}`
    : "/v1/templates";

  const listQuery = useQuery({
    queryKey: ["templates", { category: category ?? "all" }],
    queryFn: () => apiClient.request<TemplateSummary[]>(listPath),
    enabled,
  });

  const detailQuery = useQuery({
    queryKey: ["templates", "detail", templateId],
    queryFn: () =>
      apiClient.request<TemplateDetail>(`/v1/templates/${enc(templateId ?? "")}`),
    enabled: enabled && Boolean(templateId),
  });

  const instantiateMutation = useMutation({
    mutationFn: ({
      id,
      input,
    }: {
      id: string;
      input?: InstantiateTemplateInput;
    }) =>
      apiClient.request<TaskResponse>(`/v1/templates/${enc(id)}/instantiate`, {
        method: "POST",
        body: input ?? {},
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
    },
  });

  return {
    templates: listQuery.data ?? [],
    template: detailQuery.data ?? null,
    isLoading: listQuery.isLoading || detailQuery.isLoading,
    isInstantiating: instantiateMutation.isPending,
    error:
      ((listQuery.error ?? detailQuery.error) as ApiClientError | Error | null) ?? null,
    instantiateTemplate: (id: string, input?: InstantiateTemplateInput) =>
      instantiateMutation.mutateAsync({ id, input }),
    refetch: () => listQuery.refetch(),
  };
}
