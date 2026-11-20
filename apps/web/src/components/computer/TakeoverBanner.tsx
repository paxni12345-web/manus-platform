/**
 * Human-takeover banner notifying the user when manual browser action (CAPTCHA/login/2FA) is needed.
 *
 * Purpose: Alert the user during waiting_user takeover pauses and submit a resume confirmation.
 * Constraints: Zero `any`, accessible role="alert", < 130 LOC.
 */

"use client";

import { clsx } from "clsx";
import { CheckCircle2, Hand } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { useApproval } from "@/hooks/use-approval";
import type { Locale } from "@/i18n/config";
import type { TaskExecutionState } from "@/lib/event-reducer";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface TakeoverBannerProps {
  readonly visible?: boolean;
  readonly taskId?: string | null;
  readonly reason?: string | null;
  readonly onResolve?: () => Promise<void> | void;
  readonly locale?: Locale;
  readonly className?: string;
}

const TAKEOVER_RE = /\b(takeover|captcha|login|2fa|manual|human|verify|challenge|sign[- ]?in)\b/i;

/** Detect whether execution state represents a manual browser/human takeover pause. */
export function detectTakeoverReason(execution: TaskExecutionState): {
  readonly active: boolean;
  readonly reason: string | null;
} {
  if (execution.status !== "waiting_user" || execution.pendingApproval !== null) {
    return { active: false, reason: null };
  }
  for (let i = execution.errors.length - 1; i >= 0; i -= 1) {
    const err = execution.errors[i];
    if (err && (TAKEOVER_RE.test(err.code) || TAKEOVER_RE.test(err.message))) {
      return { active: true, reason: err.message };
    }
  }
  if (execution.pendingAskUser && TAKEOVER_RE.test(execution.pendingAskUser.question)) {
    return { active: true, reason: execution.pendingAskUser.question };
  }
  if (!execution.pendingAskUser) {
    return { active: true, reason: null };
  }
  return { active: false, reason: null };
}

/** Banner displayed when manual user intervention is needed, with Continue button to resume task. */
export function TakeoverBanner({
  visible: visibleProp,
  taskId,
  reason: reasonProp,
  onResolve,
  locale: localeProp,
  className,
}: TakeoverBannerProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const execution = useTaskStore((s) => s.execution);
  const locale = localeProp ?? storeLocale;

  const detected = detectTakeoverReason(execution);
  const shouldShow = visibleProp !== undefined ? visibleProp : detected.active;
  const resolvedReason = reasonProp ?? detected.reason;
  const cycleKey = `${execution.status}:${execution.errors.length}:${resolvedReason ?? ""}`;

  const [resolvedCycle, setResolvedCycle] = useState<string | null>(null);
  const [localSubmitting, setLocalSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const approvalHook = useApproval({ taskId, locale });

  useEffect(() => {
    if (!shouldShow) setResolvedCycle(null);
  }, [shouldShow]);

  if (!shouldShow || resolvedCycle === cycleKey) return null;

  const busy = localSubmitting || approvalHook.submitting;
  const activeError = localError ?? approvalHook.error;

  const handleResolve = async (): Promise<void> => {
    if (busy) return;
    setLocalError(null);
    if (onResolve) {
      setLocalSubmitting(true);
      try {
        await onResolve();
        setResolvedCycle(cycleKey);
      } catch (err) {
        setLocalError(err instanceof Error && err.message ? err.message : t("common.unknownError", locale));
      } finally {
        setLocalSubmitting(false);
      }
      return;
    }

    const ok = await approvalHook.submitAnswer(t("computer.takeover.resolve", locale));
    if (ok) setResolvedCycle(cycleKey);
  };

  return (
    <div
      role="alert"
      aria-live="assertive"
      className={clsx(
        "flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/40 bg-warning/10 px-3.5 py-2.5",
        className,
      )}
    >
      <div className="flex min-w-0 items-start gap-2.5">
        <Hand className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
        <div className="min-w-0">
          <p className="text-xs font-semibold text-text">{t("computer.takeover.title", locale)}</p>
          <p className="mt-0.5 text-xs text-text-muted">
            {resolvedReason ?? t("computer.takeover.description", locale)}
          </p>
          {activeError && <p className="mt-1 text-xs text-danger">{activeError}</p>}
        </div>
      </div>

      <Button
        type="button"
        size="sm"
        variant="primary"
        loading={busy}
        onClick={() => void handleResolve()}
        leftIcon={<CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />}
      >
        {t("computer.takeover.resolve", locale)}
      </Button>
    </div>
  );
}
