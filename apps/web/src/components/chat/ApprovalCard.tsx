/**
 * High-risk action ApprovalCard showing action details, risk level, countdown timer, and Approve/Deny actions.
 *
 * Purpose: Gate destructive/external actions until user approval and disable controls upon expiry.
 * Constraints: Zero `any`, non-color-only risk badge, live countdown expiry check, < 185 LOC.
 */

"use client";

import type { ApprovalRequestedPayload, RiskLevel } from "@agent/contracts";
import { clsx } from "clsx";
import { AlertTriangle, Check, Info, ShieldAlert, X } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { useApproval } from "@/hooks/use-approval";
import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface ApprovalCardProps {
  readonly approval?: ApprovalRequestedPayload | null;
  readonly taskId?: string | null;
  readonly onResolve?: (approvalId: string, approved: boolean) => Promise<void> | void;
  readonly locale?: Locale;
  readonly className?: string;
}

const RISK_STYLE: Readonly<Record<RiskLevel, { readonly cls: string; readonly icon: typeof Info }>> = {
  low: { cls: "border-info/40 bg-info/10 text-info", icon: Info },
  medium: { cls: "border-warning/40 bg-warning/10 text-warning", icon: AlertTriangle },
  high: { cls: "border-danger/40 bg-danger/10 text-danger", icon: ShieldAlert },
};

function computeRemainingSeconds(expiresAt: string, nowMs: number): number {
  const target = Date.parse(expiresAt);
  if (Number.isNaN(target)) return 0;
  return Math.max(0, Math.ceil((target - nowMs) / 1000));
}

/** Accessible approval prompt card with risk level badge, expiry countdown, and approve/deny actions. */
export function ApprovalCard({
  approval: approvalProp,
  taskId,
  onResolve,
  locale: localeProp,
  className,
}: ApprovalCardProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const storeApproval = useTaskStore((s) => s.execution.pendingApproval);
  const locale = localeProp ?? storeLocale;
  const approval = approvalProp !== undefined ? approvalProp : storeApproval;

  const [nowMs, setNowMs] = useState(() => Date.now());
  const [resolvedMap, setResolvedMap] = useState<Readonly<Record<string, boolean>>>({});
  const [localSubmitting, setLocalSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const approvalHook = useApproval({ taskId, locale });

  useEffect(() => {
    setNowMs(Date.now());
    if (!approval) return;
    const timer = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [approval]);

  if (!approval) return null;

  const remainingSeconds = computeRemainingSeconds(approval.expires_at, nowMs);
  const isExpired = remainingSeconds <= 0;
  const resolvedDecision = resolvedMap[approval.approval_id] ?? approvalHook.resolvedApprovals[approval.approval_id];
  const isResolved = resolvedDecision !== undefined;
  const busy = localSubmitting || approvalHook.submitting;
  const actionsDisabled = isExpired || isResolved || busy;
  const activeError = localError ?? approvalHook.error;

  const riskMeta = RISK_STYLE[approval.risk];
  const RiskIcon = riskMeta.icon;

  const handleDecision = async (approved: boolean): Promise<void> => {
    if (actionsDisabled) return;
    setLocalError(null);
    if (onResolve) {
      setLocalSubmitting(true);
      try {
        await onResolve(approval.approval_id, approved);
        setResolvedMap((prev) => ({ ...prev, [approval.approval_id]: approved }));
      } catch (err) {
        setLocalError(err instanceof Error && err.message ? err.message : t("common.unknownError", locale));
      } finally {
        setLocalSubmitting(false);
      }
      return;
    }

    const ok = await approvalHook.submitApproval(approval.approval_id, approved);
    if (ok) setResolvedMap((prev) => ({ ...prev, [approval.approval_id]: approved }));
  };

  return (
    <section
      aria-label={t("chat.approval.title", locale)}
      className={clsx(
        "rounded-xl border p-3.5 shadow-sm",
        isExpired ? "border-border bg-surface-elevated/60" : "border-danger/40 bg-danger/5",
        className,
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <h3 className="text-xs font-semibold text-text">{t("chat.approval.title", locale)}</h3>
        </div>
        <span
          className={clsx(
            "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium",
            riskMeta.cls,
          )}
        >
          <RiskIcon className="h-3 w-3" aria-hidden="true" />
          <span>
            {t("chat.approval.riskLabel", locale)}: {t(`chat.approval.risk.${approval.risk}`, locale)}
          </span>
        </span>
      </div>

      <p className="mt-2 rounded-md border border-border bg-surface px-2.5 py-2 font-mono text-xs text-text break-words">
        {approval.action}
      </p>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
        <span
          aria-live="polite"
          className={clsx("text-xs font-medium", isExpired ? "text-danger" : "text-text-muted")}
        >
          {isResolved
            ? t(resolvedDecision ? "chat.approval.approved" : "chat.approval.denied", locale)
            : isExpired
              ? t("chat.approval.expired", locale)
              : t("chat.approval.expiresIn", locale, { seconds: remainingSeconds })}
        </span>

        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={actionsDisabled}
            onClick={() => void handleDecision(false)}
            leftIcon={<X className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            {t("chat.approval.deny", locale)}
          </Button>
          <Button
            type="button"
            variant="danger"
            size="sm"
            loading={busy}
            disabled={actionsDisabled}
            onClick={() => void handleDecision(true)}
            leftIcon={<Check className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            {t("chat.approval.approve", locale)}
          </Button>
        </div>
      </div>

      {activeError && (
        <p role="alert" className="mt-2 text-xs text-danger">
          {activeError}
        </p>
      )}
    </section>
  );
}
