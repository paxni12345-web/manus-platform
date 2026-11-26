/**
 * Non-blocking visual overlay showing the agent's latest GUI action target (circle/arrow).
 */

"use client";

export interface GuiActionMarker {
  readonly kind: string;
  readonly x?: number | null;
  readonly y?: number | null;
  readonly toX?: number | null;
  readonly toY?: number | null;
  readonly label?: string;
}

export interface ActionOverlayProps {
  readonly action: GuiActionMarker;
  readonly viewportWidth?: number;
  readonly viewportHeight?: number;
}

function clampPercent(value: number): number {
  return Math.max(4, Math.min(96, value));
}

/** Renders a pointer-events-none target ring and optional drag arrow on top of the stream. */
export function ActionOverlay({
  action,
  viewportWidth = 1280,
  viewportHeight = 720,
}: ActionOverlayProps) {
  if (action.x == null || action.y == null) {
    return null;
  }

  const leftPct = clampPercent((action.x / viewportWidth) * 100);
  const topPct = clampPercent((action.y / viewportHeight) * 100);
  const hasDragTarget = action.toX != null && action.toY != null;

  return (
    <div
      aria-hidden="true"
      data-testid="gui-action-overlay"
      className="pointer-events-none absolute inset-0 overflow-hidden"
    >
      <div
        data-testid="gui-action-ring"
        style={{ left: `${leftPct}%`, top: `${topPct}%` }}
        className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2"
      >
        <span className="block h-6 w-6 rounded-full border-2 border-amber-400 bg-amber-400/20" />
        <span className="mt-1 inline-block rounded bg-black/75 px-1.5 py-0.5 text-[10px] font-medium text-white">
          {action.label ?? action.kind}
        </span>
      </div>

      {hasDragTarget ? (
        <span
          data-testid="gui-action-arrow"
          style={{
            left: `${clampPercent(((action.toX ?? 0) / viewportWidth) * 100)}%`,
            top: `${clampPercent(((action.toY ?? 0) / viewportHeight) * 100)}%`,
          }}
          className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 text-xs font-bold text-amber-300"
        >
          →
        </span>
      ) : null}
    </div>
  );
}
