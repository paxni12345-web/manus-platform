/**
 * Connectors catalog and connected accounts management page.
 *
 * Purpose: Let users browse connectors, authorize accounts via OAuthConnectDialog, and manage MCP servers.
 */

"use client";

import { Plug, Server } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ConnectorGrid } from "@/components/connectors/ConnectorGrid";
import { OAuthConnectDialog } from "@/components/connectors/OAuthConnectDialog";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import {
  useConnectors,
  type ConnectAccountInput,
  type ConnectedAccount,
  type ConnectorCatalogItem,
} from "@/hooks/use-connectors";
import { useFeatureFlag } from "@/hooks/use-feature-flag";

/** Connectors directory page gated behind the default-OFF `connectors` feature flag. */
export default function ConnectorsPage() {
  const enabled = useFeatureFlag("connectors");
  const { toast } = useToast();
  const {
    catalog,
    accounts,
    isLoading,
    error,
    connectAccount,
    disconnectAccount,
    reauthAccount,
  } = useConnectors({ enabled });

  const [selectedConnector, setSelectedConnector] = useState<ConnectorCatalogItem | null>(null);
  const [busy, setBusy] = useState(false);

  if (!enabled) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center space-y-4">
        <Plug className="mx-auto h-10 w-10 text-text-muted" aria-hidden="true" />
        <h1 className="text-xl font-semibold text-text">Connectors are not enabled</h1>
        <p className="text-sm text-text-muted">
          This feature is currently disabled for your workspace.
        </p>
        <Link href="/" className="inline-block text-sm font-medium text-primary hover:underline">
          Back to home
        </Link>
      </div>
    );
  }

  const handleConfirmConnect = async (input: ConnectAccountInput) => {
    setBusy(true);
    try {
      await connectAccount(input);
      toast({ title: "Connector linked successfully", variant: "success" });
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async (account: ConnectedAccount) => {
    setBusy(true);
    try {
      await disconnectAccount(account.id);
      toast({ title: `Disconnected ${account.label}`, variant: "success" });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : "Failed to disconnect",
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleReauth = async (account: ConnectedAccount) => {
    setBusy(true);
    try {
      await reauthAccount(account.id);
      toast({ title: `Re-authenticated ${account.label}`, variant: "success" });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : "Failed to re-authenticate",
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-text">Connectors</h1>
          <p className="text-sm text-text-muted">
            Link external services and review least-privilege permissions.
          </p>
        </div>

        <Link href="/connectors/mcp">
          <Button variant="outline" leftIcon={<Server className="h-4 w-4" />}>
            MCP Servers
          </Button>
        </Link>
      </header>

      {error && (
        <div role="alert" className="rounded-lg border border-danger/30 bg-danger/10 p-4 text-sm text-danger">
          {error.message}
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-border bg-surface p-8 text-center text-sm text-text-muted">
          Loading connectors...
        </div>
      ) : (
        <ConnectorGrid
          catalog={catalog}
          accounts={accounts}
          onConnect={(c) => setSelectedConnector(c)}
          onDisconnect={handleDisconnect}
          onReauth={handleReauth}
          busy={busy}
        />
      )}

      <OAuthConnectDialog
        open={selectedConnector !== null}
        onOpenChange={(open) => {
          if (!open) setSelectedConnector(null);
        }}
        connector={selectedConnector}
        onConfirm={handleConfirmConnect}
        loading={busy}
      />
    </div>
  );
}
