import type { HTMLAttributes } from "react";
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";

export interface PaginationProps extends HTMLAttributes<HTMLElement> {
  /** Current 1-indexed page number. */
  page: number;
  /** Total number of available pages. */
  totalPages: number;
  /** Called when the user selects a new page. */
  onPageChange: (page: number) => void;
  /** Number of sibling pages shown on each side of the current page. */
  siblingCount?: number;
  /** Show first/last page jump buttons. */
  showFirstLast?: boolean;
  /** Optional handler for an additional "Load more" button. */
  onLoadMore?: () => void;
  /** Whether more items are available to load when using `onLoadMore`. */
  hasMore?: boolean;
  /** Loading state for the "Load more" button. */
  isLoadingMore?: boolean;
  /** Label for the "Load more" button. */
  loadMoreLabel?: string;
  /** Disable all pagination controls. */
  disabled?: boolean;
}

type PageToken = number | "ellipsis-left" | "ellipsis-right";

function buildPageRange(current: number, total: number, siblings: number): PageToken[] {
  if (total <= 1) return [1];
  const totalNumbers = siblings * 2 + 5;
  if (total <= totalNumbers) {
    return Array.from({ length: total }, (_, idx) => idx + 1);
  }

  const leftSibling = Math.max(current - siblings, 1);
  const rightSibling = Math.min(current + siblings, total);
  const showLeftDots = leftSibling > 2;
  const showRightDots = rightSibling < total - 1;

  if (!showLeftDots && showRightDots) {
    const leftCount = 3 + 2 * siblings;
    const leftRange = Array.from({ length: leftCount }, (_, idx) => idx + 1);
    return [...leftRange, "ellipsis-right", total];
  }

  if (showLeftDots && !showRightDots) {
    const rightCount = 3 + 2 * siblings;
    const rightRange = Array.from(
      { length: rightCount },
      (_, idx) => total - rightCount + idx + 1,
    );
    return [1, "ellipsis-left", ...rightRange];
  }

  const middleRange = Array.from(
    { length: rightSibling - leftSibling + 1 },
    (_, idx) => leftSibling + idx,
  );
  return [1, "ellipsis-left", ...middleRange, "ellipsis-right", total];
}

/**
 * Accessible page navigation with first/previous/next/last controls and optional load-more action.
 */
export function Pagination({
  page,
  totalPages,
  onPageChange,
  siblingCount = 1,
  showFirstLast = true,
  onLoadMore,
  hasMore = false,
  isLoadingMore = false,
  loadMoreLabel = "Load more",
  disabled = false,
  className,
  "aria-label": ariaLabel = "Pagination",
  ...rest
}: PaginationProps) {
  const safeTotal = Math.max(1, totalPages);
  const current = Math.min(safeTotal, Math.max(1, page));
  const tokens = buildPageRange(current, safeTotal, siblingCount);

  const btnBase = cn(
    "inline-flex h-8 min-w-[2rem] items-center justify-center rounded-md border border-border bg-surface-elevated px-2 text-xs font-medium text-text transition-colors duration-fast",
    "hover:bg-surface disabled:pointer-events-none disabled:opacity-45",
    focusRingClass,
  );

  return (
    <nav
      aria-label={ariaLabel}
      className={cn("flex flex-wrap items-center justify-between gap-3", className)}
      {...rest}
    >
      <ul className="flex flex-wrap items-center gap-1">
        {showFirstLast ? (
          <li>
            <button
              type="button"
              className={btnBase}
              onClick={() => onPageChange(1)}
              disabled={disabled || current <= 1}
              aria-label="First page"
            >
              <ChevronsLeft className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </li>
        ) : null}
        <li>
          <button
            type="button"
            className={btnBase}
            onClick={() => onPageChange(current - 1)}
            disabled={disabled || current <= 1}
            aria-label="Previous page"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </li>

        {tokens.map((token) =>
          typeof token === "number" ? (
            <li key={token}>
              <button
                type="button"
                onClick={() => onPageChange(token)}
                disabled={disabled}
                aria-current={token === current ? "page" : undefined}
                aria-label={`Page ${token}`}
                className={cn(
                  btnBase,
                  token === current &&
                    "border-primary bg-primary text-primary-foreground hover:bg-primary/90",
                )}
              >
                {token}
              </button>
            </li>
          ) : (
            <li key={token} aria-hidden="true" className="px-1.5 text-xs text-text-muted">
              ...
            </li>
          ),
        )}

        <li>
          <button
            type="button"
            className={btnBase}
            onClick={() => onPageChange(current + 1)}
            disabled={disabled || current >= safeTotal}
            aria-label="Next page"
          >
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </li>
        {showFirstLast ? (
          <li>
            <button
              type="button"
              className={btnBase}
              onClick={() => onPageChange(safeTotal)}
              disabled={disabled || current >= safeTotal}
              aria-label="Last page"
            >
              <ChevronsRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </li>
        ) : null}
      </ul>

      {onLoadMore && hasMore ? (
        <button
          type="button"
          onClick={onLoadMore}
          disabled={disabled || isLoadingMore}
          className={cn(btnBase, "px-3")}
        >
          {isLoadingMore ? "Loading..." : loadMoreLabel}
        </button>
      ) : null}
    </nav>
  );
}
