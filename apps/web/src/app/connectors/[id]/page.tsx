/**
 * Connector detail page displaying scopes, linked account status, and connection controls.
 *
 * Purpose: Provide a focused view for a single connector identified by route param `[id]`.
 */

"use client";

import { ArrowLeft, Link2, RefreshCw, Unlink } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { AccountStatusBadge } from "@/components/connectors/AccountStatusBadge";
import { OAuthConnectDialog } from "@/components/connectors/OAuthConnectDialog";
import { ScopeList } from "@/components/connectors/ScopeList";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { useConnectors, type ConnectAccountInput } from "@/hooks/use-connectors";
import { useFeatureFlag } from "@/hooks/use-feature-flag";

/** Connector detail route gated behind the default-OFF `connectors` feature flag. */
export default function ConnectorDetailPage() {
  const enabled = useFeatureFlag("connectors");
  const params = useParams<{ id: string }>();
  const connectorId = params?.id ? decodeURIComponent(params.id) : "";
  const { toast } = useToast();

  const {
    catalog,
    accounts,
    isLoading,
    connectAccount,
    disconnectAccount,
    reauthAccount,
  } = useConnectors({ enabled });

  const [dialogOpen, setDialogOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  if (!enabled) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center space-y-4">
        <h1 className="text-xl font-semibold text-text">Connectors are not enabled</h1>
        <Link href="/" className="inline-block text-sm font-medium text-primary hover:underline">
          Back to home
        </Link>
      </div>
    );
  }

  const connector = catalog.find((item) => item.id === connectorId) ?? null;
  const account = accounts.find((item) => item.connector_id === connectorId) ?? null;

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8 text-sm text-text-muted">
        Loading connector details...
      </div>
    );
  }

  if (!connector) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center space-y-4">
        <h1 className="text-xl font-semibold text-text">Connector not found</h1>
        <Link
          href="/connectors"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to connectors
        </Link>
      </div>
    );
  }

  const handleConnect = async (input: ConnectAccountInput) => {
    setBusy(true);
    try {
      await connectAccount(input);
      toast({ title: `Connected ${connector.name}`, variant: "success" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
      <Link
        href="/connectors"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-text-muted hover:text-text"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to connectors
      </Link>

      <section className="rounded-xl border border-border bg-surface p-6 shadow-panel space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-text">{connector.name}</h1>
            <p className="text-sm text-text-muted">
              {connector.provider} · {connector.auth_type === "oauth2" ? "OAuth 2.0" : "API Key"}
            </p>
          </div>
          {account && <AccountStatusBadge status={account.status} />}
        </div>

        <p className="text-sm text-text">{connector.description}</p>

        <div className="flex flex-wrap items-center gap-2 pt-2">
          {!account ? (
            <Button
              variant="primary"
              disabled={busy}
              leftIcon={<Link2 className="h-4 w-4" />}
              onClick={() => setDialogOpen(true)}
            >
              Connect {connector.name}
            </Button>
          ) : (
            <>
              {(account.status === "expired" || account.status === "error") && (
                <Button
                  variant="primary"
                  disabled={busy}
                  leftIcon={<RefreshCw className="h-4 w-4" />}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await reauthAccount(account.id);
                      toast({ title: "Re-authenticated", variant: "success" });
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Re-authenticate
                </Button>
              )}
              <Button
                variant="outline"
                disabled={busy}
                leftIcon={<Unlink className="h-4 w-4" />}
                onClick={async () => {
                  setBusy(true);
                  try {
                    await disconnectAccount(account.id);
                    toast({ title: "Disconnected", variant: "success" });
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                Disconnect
              </Button>
            </>
          )}
        </div>
      </section>

      <section className="rounded-xl border border-border bg-surface p-6 shadow-panel space-y-3">
        <h2 className="text-base font-semibold text-text">Requested Permissions</h2>
        <ScopeList scopes={connector.scopes ?? []} />
      </section>

      <OAuthConnectDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        connector={connector}
        onConfirm={handleConnect}
        loading={busy}
      />
    </div>
  );
}
