/**
 * Workspace top navigation bar showing task title, live status, budget cost, Stop/Share actions, and UI controls.
 *
 * Purpose: Provide primary header actions for active tasks alongside language and theme switchers.
 * Constraints: Zero `any`, accessible action controls, strict LOC < 190.
 */

"use client";

import type { TaskStatus } from "@agent/contracts";
import { clsx } from "clsx";
import { Bell, Menu, Share2, Square } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { LanguageSwitcher } from "@/components/layout/LanguageSwitcher";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { isFeatureEnabled } from "@/lib/feature-flags";
import { formatMoney } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

const ACTIVE_STATUSES: readonly TaskStatus[] = ["queued", "running", "waiting_user"];

const STATUS_BADGE_CLASS: Readonly<Record<TaskStatus, string>> = {
  queued: "border-info/40 bg-info/10 text-info",
  running: "border-success/40 bg-success/10 text-success",
  waiting_user: "border-warning/40 bg-warning/10 text-warning",
  done: "border-success/40 bg-success/10 text-success",
  failed: "border-danger/40 bg-danger/10 text-danger",
  cancelled: "border-border bg-surface-elevated text-text-muted",
};

export interface TopBarProps {
  readonly title?: string;
  readonly taskId?: string | null;
  readonly status?: TaskStatus | null;
  readonly spentUsd?: string | null;
  readonly budgetMaxUsd?: string | null;
  readonly onOpenMobileMenu?: () => void;
  readonly onStop?: (taskId: string) => Promise<void> | void;
  readonly onShare?: (taskId: string) => Promise<void> | void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Resolve budget alert tint based on Cost Guard thresholds (80% warning, 95% critical). */
function getCostToneClass(spentUsd: string, maxUsd: string | null): string {
  const spent = Number(spentUsd);
  const max = maxUsd ? Number(maxUsd) : 0;
  if (!Number.isFinite(spent) || !Number.isFinite(max) || max <= 0) {
    return "text-text-muted";
  }
  const ratio = spent / max;
  if (ratio >= 0.95) return "font-semibold text-danger";
  if (ratio >= 0.8) return "font-semibold text-warning";
  return "text-text-muted";
}

/** Top header bar for task metadata, cost indicator, cancellation, sharing, and preferences. */
export function TopBar({
  title: titleProp,
  taskId: taskIdProp,
  status: statusProp,
  spentUsd: spentProp,
  budgetMaxUsd: budgetMaxProp,
  onOpenMobileMenu,
  onStop,
  onShare,
  locale: localeProp,
  className,
}: TopBarProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const activeTask = useTaskStore((state) => state.activeTask);
  const liveTaskId = useTaskStore((state) => state.execution.taskId);
  const liveStatus = useTaskStore((state) => state.execution.status);
  const { toast } = useToast();

  const [stopping, setStopping] = useState(false);
  const [sharing, setSharing] = useState(false);

  const locale = localeProp ?? storeLocale;
  const resolvedTaskId = taskIdProp !== undefined ? taskIdProp : (activeTask?.id ?? liveTaskId);
  const resolvedStatus =
    statusProp !== undefined
      ? statusProp
      : liveTaskId && resolvedTaskId === liveTaskId
        ? liveStatus
        : (activeTask?.status ?? null);

  const resolvedTitle = titleProp ?? activeTask?.title ?? t("common.appName", locale);
  const resolvedSpent = spentProp !== undefined ? spentProp : (activeTask?.spent_usd ?? null);
  const resolvedMax =
    budgetMaxProp !== undefined ? budgetMaxProp : (activeTask?.budget.max_usd ?? null);
  const canStop =
    Boolean(resolvedTaskId) &&
    resolvedStatus !== null &&
    ACTIVE_STATUSES.includes(resolvedStatus);

  const handleStop = async () => {
    if (!resolvedTaskId || stopping) return;
    setStopping(true);
    try {
      if (onStop) {
        await onStop(resolvedTaskId);
      } else {
        await apiClient.cancelTask(resolvedTaskId);
      }
    } catch {
      toast({ title: t("task.errors.cancelFailed", locale), variant: "error" });
    } finally {
      setStopping(false);
    }
  };

  const handleShare = async () => {
    if (!resolvedTaskId || sharing) return;
    setSharing(true);
    try {
      if (onShare) {
        await onShare(resolvedTaskId);
      } else {
        const result = await apiClient.shareTask(resolvedTaskId);
        const url =
          typeof window !== "undefined"
            ? new URL(result.share_url, window.location.origin).toString()
            : result.share_url;
        if (typeof navigator !== "undefined" && navigator.clipboard) {
          await navigator.clipboard.writeText(url);
        }
        toast({ title: t("common.copied", locale), description: url, variant: "success" });
      }
    } catch {
      toast({ title: t("common.unknownError", locale), variant: "error" });
    } finally {
      setSharing(false);
    }
  };

  return (
    <header
      className={clsx(
        "flex h-14 shrink-0 items-center justify-between gap-2 border-b border-border bg-surface px-3 sm:px-4",
        className,
      )}
    >
      <div className="flex min-w-0 items-center gap-2 sm:gap-3">
        {onOpenMobileMenu && (
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label={t("nav.toggleSidebar", locale)}
            className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border text-text hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent md:hidden"
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
          </button>
        )}

        <p className="truncate text-sm font-semibold text-text sm:text-base">{resolvedTitle}</p>

        {resolvedStatus && (
          <span
            className={clsx(
              "hidden shrink-0 items-center rounded-full border px-2 py-0.5 text-xs font-medium sm:inline-flex",
              STATUS_BADGE_CLASS[resolvedStatus],
            )}
          >
            {t(`task.status.${resolvedStatus}`, locale)}
          </span>
        )}

        {resolvedTaskId && resolvedSpent !== null && (
          <span
            aria-label={t("task.budget.title", locale)}
            className={clsx(
              "hidden shrink-0 font-mono text-xs lg:inline-block",
              getCostToneClass(resolvedSpent, resolvedMax),
            )}
          >
            {formatMoney(resolvedSpent, locale)}
            {resolvedMax ? ` / ${formatMoney(resolvedMax, locale)}` : ""}
          </span>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-2">
        {canStop && (
          <Button
            variant="danger"
            size="sm"
            loading={stopping}
            onClick={() => void handleStop()}
            leftIcon={<Square className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            <span className="hidden sm:inline">
              {stopping ? t("task.actions.stopping", locale) : t("task.actions.stop", locale)}
            </span>
          </Button>
        )}

        {resolvedTaskId && (
          <Button
            variant="outline"
            size="sm"
            loading={sharing}
            onClick={() => void handleShare()}
            aria-label={t("task.actions.share", locale)}
            leftIcon={<Share2 className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            <span className="hidden sm:inline">{t("task.actions.share", locale)}</span>
          </Button>
        )}

        {isFeatureEnabled("notifications") && (
          <Link
            href="/notifications"
            aria-label="Notifications"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-border text-text hover:bg-surface-elevated"
          >
            <Bell className="h-4 w-4" aria-hidden="true" />
          </Link>
        )}

        <LanguageSwitcher className="hidden sm:inline-flex" />
        <ThemeToggle locale={locale} />
      </div>
    </header>
  );
}
