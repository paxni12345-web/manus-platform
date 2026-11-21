import type { HTMLAttributes, ReactNode } from "react";
import { ChevronRight } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";

export interface BreadcrumbItem {
  label: ReactNode;
  href?: string;
  onClick?: () => void;
  current?: boolean;
}

export interface BreadcrumbProps extends HTMLAttributes<HTMLElement> {
  items: BreadcrumbItem[];
  separator?: ReactNode;
  "aria-label"?: string;
}

/**
 * Navigation breadcrumb trail with `aria-current="page"` on the active item.
 */
export function Breadcrumb({
  items,
  separator,
  "aria-label": ariaLabel = "Breadcrumb",
  className,
  ...rest
}: BreadcrumbProps) {
  const sep = separator ?? <ChevronRight className="h-4 w-4 text-text-muted" aria-hidden="true" />;

  return (
    <nav aria-label={ariaLabel} className={cn("font-sans text-sm", className)} {...rest}>
      <ol className="flex flex-wrap items-center gap-1.5">
        {items.map((item, idx) => {
          const isLast = idx === items.length - 1;
          const isCurrent = item.current ?? isLast;

          return (
            <li key={idx} className="inline-flex items-center gap-1.5 min-w-0">
              {idx > 0 && (
                <span aria-hidden="true" className="inline-flex items-center shrink-0">
                  {sep}
                </span>
              )}
              {isCurrent ? (
                <span
                  aria-current="page"
                  className="font-medium text-text truncate"
                >
                  {item.label}
                </span>
              ) : item.href ? (
                <a
                  href={item.href}
                  onClick={item.onClick}
                  className={cn(
                    "text-text-muted hover:text-text transition-colors rounded-sm truncate",
                    focusRingClass,
                  )}
                >
                  {item.label}
                </a>
              ) : item.onClick ? (
                <button
                  type="button"
                  onClick={item.onClick}
                  className={cn(
                    "text-text-muted hover:text-text transition-colors rounded-sm truncate",
                    focusRingClass,
                  )}
                >
                  {item.label}
                </button>
              ) : (
                <span className="text-text-muted truncate">{item.label}</span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
