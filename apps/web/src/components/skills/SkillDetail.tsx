/**
 * Detailed view of a skill including sanitized markdown documentation and permissions.
 *
 * Purpose: Safely render skill README/instructions with DOMPurify and expose install/toggle controls.
 */

"use client";

import { Download, Power, Trash2 } from "lucide-react";
import { useMemo } from "react";

import { Button } from "@/components/ui/Button";
import type { SkillItem } from "@/hooks/use-skills";
import { renderMarkdown } from "@/lib/markdown";

import { SkillPermissionList } from "./SkillPermissionList";

export interface SkillDetailProps {
  readonly skill: SkillItem;
  readonly markdown?: string;
  readonly permissions?: readonly string[];
  readonly onInstall?: (skill: SkillItem) => void;
  readonly onUninstall?: (skill: SkillItem) => void;
  readonly onToggle?: (skill: SkillItem) => void;
  readonly busy?: boolean;
}

/** Skill detail panel rendering sanitized markdown documentation and permission list. */
export function SkillDetail({
  skill,
  markdown,
  permissions = [],
  onInstall,
  onUninstall,
  onToggle,
  busy = false,
}: SkillDetailProps) {
  const sanitizedHtml = useMemo(
    () => renderMarkdown(markdown ?? skill.description),
    [markdown, skill.description],
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-border bg-surface p-6 shadow-panel">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-semibold text-text">{skill.name}</h1>
            <span className="rounded-full border border-border bg-surface-elevated px-2.5 py-0.5 text-xs font-medium text-text-muted">
              v{skill.version}
            </span>
            <span className="rounded-full border border-border bg-surface-elevated px-2.5 py-0.5 text-xs font-medium text-text-muted">
              {skill.scope}
            </span>
          </div>
          <p className="text-sm text-text-muted">{skill.description}</p>
        </div>

        <div className="flex items-center gap-2">
          {!skill.installed ? (
            <Button
              variant="primary"
              disabled={busy}
              leftIcon={<Download className="h-4 w-4" />}
              onClick={() => onInstall?.(skill)}
            >
              Install Skill
            </Button>
          ) : (
            <>
              {onToggle && (
                <Button
                  variant={skill.enabled ? "secondary" : "primary"}
                  disabled={busy}
                  leftIcon={<Power className="h-4 w-4" />}
                  onClick={() => onToggle(skill)}
                >
                  {skill.enabled ? "Disable" : "Enable"}
                </Button>
              )}
              {onUninstall && (
                <Button
                  variant="outline"
                  disabled={busy}
                  leftIcon={<Trash2 className="h-4 w-4" />}
                  onClick={() => onUninstall(skill)}
                >
                  Uninstall
                </Button>
              )}
            </>
          )}
        </div>
      </div>

      <section className="rounded-xl border border-border bg-surface p-6 shadow-panel space-y-3">
        <h2 className="text-base font-semibold text-text">Permissions</h2>
        <SkillPermissionList permissions={permissions} />
      </section>

      <section className="rounded-xl border border-border bg-surface p-6 shadow-panel space-y-3">
        <h2 className="text-base font-semibold text-text">Documentation</h2>
        <div
          data-testid="skill-markdown"
          className="prose prose-sm max-w-none text-text dark:prose-invert"
          dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
        />
      </section>
    </div>
  );
}
