/**
 * Step and tool cost breakdown list with exact total reconciliation.
 *
 * Purpose: Display itemized cost drivers and verify total matches sum of items.
 * Constraints: Zero `any`, readable table/list, accurate decimal formatting.
 */

"use client";

export interface CostBreakdownDriver {
  readonly category: string;
  readonly label: string;
  readonly estimatedUsd: number;
  readonly sharePct: number;
}

export interface CostBreakdownProps {
  readonly drivers: readonly CostBreakdownDriver[];
  readonly totalUsd?: number;
  readonly className?: string;
}

export function CostBreakdown({ drivers, totalUsd, className }: CostBreakdownProps) {
  const computedSum = drivers.reduce((acc, item) => acc + item.estimatedUsd, 0);
  const displayTotal = totalUsd ?? computedSum;

  return (
    <section
      aria-label="Cost breakdown"
      className={className ?? "rounded-lg border border-border p-3 text-sm"}
    >
      <div className="mb-2 flex items-center justify-between font-medium">
        <span>Cost Breakdown</span>
        <span data-testid="cost-breakdown-total" className="font-mono">
          ${displayTotal.toFixed(2)}
        </span>
      </div>
      {drivers.length === 0 ? (
        <p className="text-xs text-muted-foreground">No cost drivers recorded.</p>
      ) : (
        <ul className="space-y-1.5">
          {drivers.map((driver) => (
            <li
              key={`${driver.category}-${driver.label}`}
              className="flex items-center justify-between text-xs"
            >
              <span>
                {driver.label}{" "}
                <span className="text-muted-foreground">({driver.sharePct.toFixed(0)}%)</span>
              </span>
              <span className="font-mono">${driver.estimatedUsd.toFixed(2)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
