/**
 * Displays permissions required by a skill before installation or execution.
 *
 * Purpose: Surface skill capability/permission declarations clearly to users.
 */

"use client";

import { Lock } from "lucide-react";

export interface SkillPermissionListProps {
  readonly permissions: readonly string[];
  readonly emptyText?: string;
}

/** Renders a list of required skill permissions or an empty-state notice. */
export function SkillPermissionList({
  permissions,
  emptyText = "No special permissions required.",
}: SkillPermissionListProps) {
  if (permissions.length === 0) {
    return <p className="text-sm text-text-muted">{emptyText}</p>;
  }

  return (
    <ul aria-label="Skill permissions" className="space-y-2">
      {permissions.map((perm) => (
        <li
          key={perm}
          className="flex items-center gap-2.5 rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs text-text"
        >
          <Lock className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
          <span className="font-mono">{perm}</span>
        </li>
      ))}
    </ul>
  );
}
