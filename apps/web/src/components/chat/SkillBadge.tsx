/**
 * Compact badge indicating an active or invoked agent skill.
 *
 * Purpose: Surface skill usage in chat messages or composer with status styling.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind only.
 */

"use client";

import { clsx } from "clsx";
import { Sparkles, X } from "lucide-react";
import { twMerge } from "tailwind-merge";

export type SkillBadgeStatus = "active" | "completed" | "error";

export interface SkillBadgeProps {
  readonly name: string;
  readonly version?: string;
  readonly status?: SkillBadgeStatus;
  readonly onClick?: () => void;
  readonly onRemove?: () => void;
  readonly className?: string;
}

const STATUS_STYLES: Readonly<Record<SkillBadgeStatus, string>> = {
  active: "border-primary/40 bg-primary/10 text-primary",
  completed: "border-success/40 bg-success/10 text-success",
  error: "border-danger/40 bg-danger/10 text-danger",
};

/** Pill badge representing an agent skill invocation. */
export function SkillBadge({
  name,
  version,
  status = "active",
  onClick,
  onRemove,
  className,
}: SkillBadgeProps) {
  const Tag = onClick ? "button" : "span";

  return (
    <span
      className={twMerge(
        clsx(
          "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
          STATUS_STYLES[status],
          className,
        ),
      )}
    >
      <Tag
        {...(onClick ? { type: "button" as const, onClick } : {})}
        className={clsx(
          "inline-flex items-center gap-1",
          onClick && "hover:underline focus-visible:outline-none",
        )}
      >
        <Sparkles className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span>{name}</span>
        {version && <span className="opacity-70">v{version}</span>}
      </Tag>
      {onRemove && (
        <button
          type="button"
          onClick={onRemove}
          aria-label={`Remove ${name} skill`}
          className="ml-0.5 inline-flex h-3.5 w-3.5 items-center justify-center rounded-full hover:bg-black/10 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-primary"
        >
          <X className="h-2.5 w-2.5" aria-hidden="true" />
        </button>
      )}
    </span>
  );
}
