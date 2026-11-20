/**
 * API key management table listing key metadata and requiring modal confirmation before revoking.
 *
 * Purpose: Display user API keys (prefix, scopes, created/last-used timestamps) with safe revocation.
 * Constraints: Zero `any`, confirmation dialog before onRevoke, accessible table markup, < 180 LOC.
 */

"use client";

import type { ApiKeySummary } from "@agent/contracts";
import { clsx } from "clsx";
import { KeyRound, Trash2 } from "lucide-react";
import { useState } from "react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { Skeleton } from "@/components/ui/Skeleton";
import type { Locale } from "@/i18n/config";
import { formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface ApiKeyTableProps {
  readonly keys: readonly ApiKeySummary[];
  readonly onRevoke: (keyId: string) => Promise<void> | void;
  readonly loading?: boolean;
  readonly revokingId?: string | null;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Accessible API key summary table with confirmation dialog before key revocation. */
export function ApiKeyTable({
  keys,
  onRevoke,
  loading = false,
  revokingId = null,
  locale: localeProp,
  className,
}: ApiKeyTableProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  const [confirmKey, setConfirmKey] = useState<ApiKeySummary | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleConfirmRevoke = async () => {
    if (!confirmKey || submitting) return;
    setSubmitting(true);
    try {
      await onRevoke(confirmKey.id);
      setConfirmKey(null);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div
        aria-busy="true"
        aria-label={t("common.loading", locale)}
        className={twMerge(clsx("space-y-2 rounded-lg border border-border bg-surface p-4", className))}
      >
        <Skeleton variant="text" lines={3} />
      </div>
    );
  }

  if (keys.length === 0) {
    return (
      <div
        className={twMerge(
          clsx(
            "flex flex-col items-center justify-center gap-2 rounded-lg border border-border bg-surface p-8 text-center text-sm text-text-muted",
            className,
          ),
        )}
      >
        <KeyRound className="h-6 w-6 text-text-muted" aria-hidden="true" />
        <p>{t("settings.apiKeys.empty", locale)}</p>
      </div>
    );
  }

  return (
    <>
      <div className={twMerge(clsx("overflow-x-auto rounded-lg border border-border bg-surface", className))}>
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-surface-elevated/60 text-xs text-text-muted">
              <th scope="col" className="px-4 py-2.5 font-medium">{t("settings.apiKeys.nameLabel", locale)}</th>
              <th scope="col" className="px-4 py-2.5 font-medium">{t("settings.apiKeys.prefix", locale)}</th>
              <th scope="col" className="px-4 py-2.5 font-medium">{t("settings.apiKeys.scopesLabel", locale)}</th>
              <th scope="col" className="px-4 py-2.5 font-medium">{t("settings.apiKeys.createdAt", locale)}</th>
              <th scope="col" className="px-4 py-2.5 font-medium">{t("settings.apiKeys.lastUsed", locale)}</th>
              <th scope="col" className="px-4 py-2.5 text-right font-medium">
                <span className="sr-only">{t("settings.apiKeys.revoke", locale)}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {keys.map((item) => {
              const isRevoked = item.revoked_at !== null;
              const isBusy = revokingId === item.id;
              return (
                <tr key={item.id} className="border-b border-border/70 last:border-b-0">
                  <td className="px-4 py-3 font-medium text-text">
                    <span>{item.name}</span>
                    {isRevoked && (
                      <span className="ml-2 inline-flex rounded-full border border-danger/30 bg-danger/10 px-2 py-0.5 text-[11px] font-medium text-danger">
                        {t("settings.apiKeys.revoked", locale)}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-text-muted">
                    <code>{item.prefix}…</code>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {item.scopes.map((scope) => (
                        <span
                          key={scope}
                          className="rounded border border-border bg-surface-elevated px-1.5 py-0.5 font-mono text-[11px] text-text-muted"
                        >
                          {scope}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-text-muted">
                    {formatDateTime(item.created_at, locale)}
                  </td>
                  <td className="px-4 py-3 text-xs text-text-muted">
                    {item.last_used_at ? formatDateTime(item.last_used_at, locale) : "-"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {!isRevoked && (
                      <Button
                        variant="danger"
                        size="sm"
                        loading={isBusy}
                        onClick={() => setConfirmKey(item)}
                        leftIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
                      >
                        {t("settings.apiKeys.revoke", locale)}
                      </Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <Dialog
        open={confirmKey !== null}
        onOpenChange={(nextOpen) => {
          if (!nextOpen && !submitting) setConfirmKey(null);
        }}
        title={t("settings.apiKeys.revoke", locale)}
        description={
          confirmKey
            ? t("settings.apiKeys.revokeConfirm", locale, { name: confirmKey.name })
            : undefined
        }
        closeLabel={t("common.close", locale)}
        footer={
          <>
            <Button variant="outline" onClick={() => setConfirmKey(null)} disabled={submitting}>
              {t("common.cancel", locale)}
            </Button>
            <Button variant="danger" loading={submitting} onClick={() => void handleConfirmRevoke()}>
              {t("common.confirm", locale)}
            </Button>
          </>
        }
      >
        <p className="text-sm text-text-muted">
          {confirmKey ? `${confirmKey.prefix}…` : ""}
        </p>
      </Dialog>
    </>
  );
}
