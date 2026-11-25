/**
 * Dismissible warning banner displayed in chat when credit balance is low.
 *
 * Constraints: Strict TypeScript (zero `any`), <= 300 LOC.
 */

"use client";

import { clsx } from "clsx";
import { AlertTriangle, X } from "lucide-react";
import { useState } from "react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export interface CreditLowBannerProps {
  readonly remainingCredits: number;
  readonly threshold?: number;
  readonly onUpgrade?: () => void;
  readonly onDismiss?: () => void;
  readonly className?: string;
}

/** Warning banner alerting users when remaining credits fall below threshold. */
export function CreditLowBanner({
  remainingCredits,
  threshold = 100,
  onUpgrade,
  onDismiss,
  className,
}: CreditLowBannerProps) {
  const [dismissed, setDismissed] = useState<boolean>(false);

  if (dismissed || remainingCredits > threshold) {
    return null;
  }

  function handleDismiss() {
    setDismissed(true);
    onDismiss?.();
  }

  return (
    <div
      role="alert"
      className={twMerge(
        clsx(
          "flex items-center justify-between gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-text",
          className,
        ),
      )}
    >
      <div className="flex items-center gap-2.5">
        <AlertTriangle
          className="h-4 w-4 shrink-0 text-amber-500"
          aria-hidden="true"
        />
        <p className="text-xs text-text">
          <span className="font-semibold">Low credits:</span>{" "}
          {remainingCredits} credits remaining. Top up or upgrade to avoid
          interruptions.
        </p>
      </div>

      <div className="flex items-center gap-1.5">
        {onUpgrade && (
          <Button variant="outline" size="sm" onClick={onUpgrade}>
            Add credits
          </Button>
        )}
        <Button
          variant="ghost"
          size="icon"
          aria-label="Dismiss low credit warning"
          onClick={handleDismiss}
        >
          <X className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );
}
