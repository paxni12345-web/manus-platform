/**
 * Skills catalog and installation hook backed by TanStack Query and apiClient.request.
 *
 * Purpose: List builtin/mine/org skills and install, uninstall, or toggle skills.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export type SkillScope = "builtin" | "mine" | "org";

export interface SkillItem {
  readonly id: string;
  readonly name: string;
  readonly description: string;
  readonly scope: SkillScope;
  readonly version: string;
  readonly installed: boolean;
  readonly enabled: boolean;
}

export interface UseSkillsOptions {
  readonly scope?: SkillScope | "all";
  readonly enabled?: boolean;
}

const enc = encodeURIComponent;

/** Query skills by scope and manage install, uninstall, and enable/disable toggles. */
export function useSkills(options: UseSkillsOptions = {}) {
  const { scope = "all", enabled = true } = options;
  const queryClient = useQueryClient();

  const queryPath = scope === "all" ? "/v1/skills" : `/v1/skills?scope=${enc(scope)}`;

  const skillsQuery = useQuery({
    queryKey: ["skills", scope],
    queryFn: () => apiClient.request<SkillItem[]>(queryPath),
    enabled,
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["skills"] });

  const installMutation = useMutation({
    mutationFn: (skillId: string) =>
      apiClient.request<SkillItem>(`/v1/skills/${enc(skillId)}/install`, {
        method: "POST",
      }),
    onSuccess: invalidate,
  });

  const uninstallMutation = useMutation({
    mutationFn: (skillId: string) =>
      apiClient.request<void>(`/v1/skills/${enc(skillId)}/install`, {
        method: "DELETE",
      }),
    onSuccess: invalidate,
  });

  const toggleMutation = useMutation({
    mutationFn: ({ skillId, nextEnabled }: { skillId: string; nextEnabled: boolean }) =>
      apiClient.request<SkillItem>(`/v1/skills/${enc(skillId)}`, {
        method: "PATCH",
        body: { enabled: nextEnabled },
      }),
    onSuccess: invalidate,
  });

  const skills = skillsQuery.data ?? [];

  return {
    skills,
    builtinSkills: skills.filter((s) => s.scope === "builtin"),
    mySkills: skills.filter((s) => s.scope === "mine"),
    orgSkills: skills.filter((s) => s.scope === "org"),
    isLoading: skillsQuery.isLoading,
    error: (skillsQuery.error as ApiClientError | Error | null) ?? null,
    installSkill: (skillId: string) => installMutation.mutateAsync(skillId),
    uninstallSkill: (skillId: string) => uninstallMutation.mutateAsync(skillId),
    toggleSkill: (skillId: string, nextEnabled: boolean) =>
      toggleMutation.mutateAsync({ skillId, nextEnabled }),
    refetch: () => skillsQuery.refetch(),
  };
}
