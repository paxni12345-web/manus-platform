import type { HTMLAttributes, ReactNode } from "react";
import { Inbox } from "lucide-react";
import { cn } from "../../utils/cn";

export type EmptyStateSize = "sm" | "md" | "lg";

export interface EmptyStateProps extends HTMLAttributes<HTMLDivElement> {
  /** Primary heading text describing the empty state. */
  title: string;
  /** Optional supporting description text. */
  description?: string;
  /** Optional custom icon or illustration element. */
  icon?: ReactNode;
  /** Primary call-to-action button or element. */
  action?: ReactNode;
  /** Optional secondary action element. */
  secondaryAction?: ReactNode;
  /** Visual density preset. */
  size?: EmptyStateSize;
}

const SIZE_CLASSES: Record<EmptyStateSize, { container: string; iconBox: string; title: string }> = {
  sm: {
    container: "px-4 py-6 gap-2",
    iconBox: "h-10 w-10",
    title: "text-sm font-semibold",
  },
  md: {
    container: "px-6 py-10 gap-3",
    iconBox: "h-12 w-12",
    title: "text-base font-semibold",
  },
  lg: {
    container: "px-8 py-14 gap-4",
    iconBox: "h-14 w-14",
    title: "text-lg font-semibold",
  },
};

/**
 * Displays a centered placeholder when a list, search result, or workspace has no content.
 */
export function EmptyState({
  title,
  description,
  icon,
  action,
  secondaryAction,
  size = "md",
  className,
  ...rest
}: EmptyStateProps) {
  const styles = SIZE_CLASSES[size];

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-surface/60 text-center text-text",
        styles.container,
        className,
      )}
      {...rest}
    >
      <div
        aria-hidden="true"
        className={cn(
          "flex items-center justify-center rounded-full bg-surface-elevated text-text-muted shadow-panel ring-1 ring-border/70",
          styles.iconBox,
        )}
      >
        {icon ?? <Inbox className="h-5 w-5" />}
      </div>
      <div className="max-w-md space-y-1">
        <h3 className={cn("break-words text-text", styles.title)}>{title}</h3>
        {description ? (
          <p className="break-words text-sm leading-relaxed text-text-muted">{description}</p>
        ) : null}
      </div>
      {action || secondaryAction ? (
        <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
          {action}
          {secondaryAction}
        </div>
      ) : null}
    </div>
  );
}
