/**
 * Card representing an installable or installed skill in the skills catalog.
 *
 * Purpose: Show skill metadata, scope badge, and install/uninstall/toggle actions.
 */

"use client";

import { Download, Power, Trash2 } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/Button";
import type { SkillItem } from "@/hooks/use-skills";

export interface SkillCardProps {
  readonly skill: SkillItem;
  readonly onInstall?: (skill: SkillItem) => void;
  readonly onUninstall?: (skill: SkillItem) => void;
  readonly onToggle?: (skill: SkillItem) => void;
  readonly busy?: boolean;
}

const SCOPE_LABEL: Readonly<Record<SkillItem["scope"], string>> = {
  builtin: "Built-in",
  mine: "My Skill",
  org: "Organization",
};

/** Skill summary card linking to its detail page and exposing lifecycle actions. */
export function SkillCard({
  skill,
  onInstall,
  onUninstall,
  onToggle,
  busy = false,
}: SkillCardProps) {
  return (
    <article className="flex flex-col justify-between rounded-xl border border-border bg-surface p-5 shadow-panel transition-colors hover:border-primary/40">
      <div className="space-y-2.5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <Link
              href={`/skills/${encodeURIComponent(skill.name)}`}
              className="text-base font-semibold text-text hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              {skill.name}
            </Link>
            <p className="text-xs text-text-muted">v{skill.version}</p>
          </div>
          <span className="shrink-0 rounded-full border border-border bg-surface-elevated px-2.5 py-0.5 text-xs font-medium text-text-muted">
            {SCOPE_LABEL[skill.scope]}
          </span>
        </div>

        <p className="text-sm text-text-muted line-clamp-2">{skill.description}</p>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-3">
        {!skill.installed ? (
          <Button
            size="sm"
            variant="primary"
            disabled={busy}
            leftIcon={<Download className="h-3.5 w-3.5" />}
            onClick={() => onInstall?.(skill)}
          >
            Install
          </Button>
        ) : (
          <>
            {onToggle && (
              <Button
                size="sm"
                variant={skill.enabled ? "secondary" : "primary"}
                disabled={busy}
                leftIcon={<Power className="h-3.5 w-3.5" />}
                onClick={() => onToggle(skill)}
              >
                {skill.enabled ? "Disable" : "Enable"}
              </Button>
            )}
            {onUninstall && (
              <Button
                size="sm"
                variant="outline"
                disabled={busy}
                leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                onClick={() => onUninstall(skill)}
              >
                Uninstall
              </Button>
            )}
          </>
        )}

        <Link
          href={`/skills/${encodeURIComponent(skill.name)}`}
          className="ml-auto text-xs font-medium text-primary hover:underline"
        >
          Details
        </Link>
      </div>
    </article>
  );
}
