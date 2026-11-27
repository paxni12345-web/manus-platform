/**
 * Usage and monthly quota dashboard page combining QuotaBar, summary cards, and UsageChart.
 *
 * Purpose: Display real-time quota limits, concurrent task usage, and model/tool cost breakdown.
 * Constraints: Zero `any`, Thai/English i18n, < 130 LOC.
 */

"use client";

import { RefreshCw } from "lucide-react";

import { QuotaBar } from "@/components/settings/QuotaBar";
import { UsageChart } from "@/components/settings/UsageChart";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { useUsage } from "@/hooks/use-usage";
import { formatMoney } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

/** Usage and quota overview route page. */
export default function UsagePage() {
  const locale = useUiStore((state) => state.locale);
  const { quota, breakdown, isLoading, isError, error, refetch } = useUsage();

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-text">{t("settings.usage.title", locale)}</h1>
        <Button
          variant="outline"
          size="sm"
          loading={isLoading}
          onClick={() => void refetch()}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
        >
          {t("common.retry", locale)}
        </Button>
      </div>

      {isError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          <span>{error?.message ?? t("common.unknownError", locale)}</span>
          <Button variant="outline" size="sm" onClick={() => void refetch()}>
            {t("common.retry", locale)}
          </Button>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-border bg-surface p-4">
          <p className="text-xs text-text-muted">{t("settings.usage.plan", locale)}</p>
          <div className="mt-1 text-lg font-semibold capitalize text-text">
            {isLoading && !quota ? <Skeleton variant="text" width="50%" /> : (quota?.plan_name ?? "-")}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4">
          <p className="text-xs text-text-muted">{t("settings.usage.monthlyQuota", locale)}</p>
          <div className="mt-1 font-mono text-lg font-semibold text-text">
            {isLoading && !quota ? (
              <Skeleton variant="text" width="70%" />
            ) : (
              `${formatMoney(quota?.monthly_used_usd ?? "0", locale)} / ${formatMoney(quota?.monthly_limit_usd ?? "0", locale)}`
            )}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-4">
          <p className="text-xs text-text-muted">{t("settings.usage.concurrentTasks", locale)}</p>
          <div className="mt-1 font-mono text-lg font-semibold text-text">
            {isLoading && !quota ? (
              <Skeleton variant="text" width="40%" />
            ) : quota ? (
              `${quota.active_tasks} / ${quota.max_concurrent_tasks}`
            ) : (
              "-"
            )}
          </div>
        </div>
      </div>

      <QuotaBar quota={quota} locale={locale} />

      <UsageChart breakdown={breakdown} loading={isLoading} locale={locale} />
    </div>
  );
}
