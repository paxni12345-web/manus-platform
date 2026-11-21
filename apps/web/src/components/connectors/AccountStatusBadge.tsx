/**
 * Status badge for connected external accounts (connected, expired, error).
 *
 * Purpose: Provide consistent, accessible visual status indicators for connector accounts.
 */

"use client";

import { clsx } from "clsx";
import { AlertCircle, CheckCircle2, Clock } from "lucide-react";
import { twMerge } from "tailwind-merge";

import type { ConnectedAccount } from "@/hooks/use-connectors";

export type AccountStatus = ConnectedAccount["status"];

export interface AccountStatusBadgeProps {
  readonly status: AccountStatus;
  readonly className?: string;
}

const STATUS_CONFIG: Readonly<
  Record<
    AccountStatus,
    {
      readonly label: string;
      readonly classes: string;
      readonly Icon: typeof CheckCircle2;
    }
  >
> = {
  connected: {
    label: "Connected",
    classes: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    Icon: CheckCircle2,
  },
  expired: {
    label: "Expired",
    classes: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    Icon: Clock,
  },
  error: {
    label: "Error",
    classes: "border-danger/30 bg-danger/10 text-danger",
    Icon: AlertCircle,
  },
};

/** Displays the connection health of a linked connector account. */
export function AccountStatusBadge({ status, className }: AccountStatusBadgeProps) {
  const { label, classes, Icon } = STATUS_CONFIG[status];

  return (
    <span
      role="status"
      aria-label={`Account status: ${label}`}
      className={twMerge(
        clsx(
          "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
          classes,
          className,
        ),
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
