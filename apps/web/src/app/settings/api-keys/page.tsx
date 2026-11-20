/**
 * API key management page composing ApiKeyTable and CreateApiKeyDialog.
 *
 * Purpose: Fetch user API keys, create keys with one-time secret reveal, and revoke keys safely.
 * Constraints: Zero `any`, Thai/English i18n, < 130 LOC.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ApiKeyTable } from "@/components/settings/ApiKeyTable";
import { CreateApiKeyDialog } from "@/components/settings/CreateApiKeyDialog";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

const API_KEYS_QUERY_KEY = ["api-keys"] as const;

/** Settings subpage for listing, generating, and revoking personal API keys. */
export default function ApiKeysPage() {
  const locale = useUiStore((state) => state.locale);
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [createOpen, setCreateOpen] = useState(false);
  const [revokingId, setRevokingId] = useState<string | null>(null);

  const keysQuery = useQuery({
    queryKey: API_KEYS_QUERY_KEY,
    queryFn: () => apiClient.listApiKeys(),
  });

  const revokeMutation = useMutation({
    mutationFn: (keyId: string) => apiClient.revokeApiKey(keyId),
    onMutate: (keyId) => setRevokingId(keyId),
    onSettled: () => setRevokingId(null),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: API_KEYS_QUERY_KEY });
      toast({ title: t("settings.apiKeys.revoked", locale), variant: "success" });
    },
    onError: (err) => {
      toast({
        title: err instanceof Error ? err.message : t("common.unknownError", locale),
        variant: "error",
      });
    },
  });

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <Link
            href="/settings"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-text-muted hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t("common.back", locale)}</span>
          </Link>
          <h1 className="text-2xl font-semibold text-text">{t("settings.apiKeys.title", locale)}</h1>
        </div>

        <Button
          onClick={() => setCreateOpen(true)}
          leftIcon={<Plus className="h-4 w-4" aria-hidden="true" />}
        >
          {t("settings.apiKeys.create", locale)}
        </Button>
      </div>

      {keysQuery.isError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          <span>
            {keysQuery.error instanceof Error
              ? keysQuery.error.message
              : t("common.unknownError", locale)}
          </span>
          <Button variant="outline" size="sm" onClick={() => void keysQuery.refetch()}>
            {t("common.retry", locale)}
          </Button>
        </div>
      )}

      <ApiKeyTable
        keys={keysQuery.data ?? []}
        loading={keysQuery.isLoading}
        revokingId={revokingId}
        onRevoke={async (keyId) => {
          await revokeMutation.mutateAsync(keyId);
        }}
        locale={locale}
      />

      <CreateApiKeyDialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        locale={locale}
        onCreated={() => {
          void queryClient.invalidateQueries({ queryKey: API_KEYS_QUERY_KEY });
        }}
      />
    </div>
  );
}
