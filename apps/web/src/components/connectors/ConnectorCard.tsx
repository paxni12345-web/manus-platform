/**
 * Card displaying a single connector catalog entry and its linked account actions.
 *
 * Purpose: Let users inspect a connector, view account status, and trigger connect/reauth/disconnect.
 */

"use client";

import { KeyRound, Link2, RefreshCw, Unlink } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/Button";
import type { ConnectedAccount, ConnectorCatalogItem } from "@/hooks/use-connectors";

import { AccountStatusBadge } from "./AccountStatusBadge";

export interface ConnectorCardProps {
  readonly connector: ConnectorCatalogItem;
  readonly account?: ConnectedAccount;
  readonly onConnect?: (connector: ConnectorCatalogItem) => void;
  readonly onDisconnect?: (account: ConnectedAccount) => void;
  readonly onReauth?: (account: ConnectedAccount) => void;
  readonly busy?: boolean;
}

/** Connector catalog card with link to detail view and connection controls. */
export function ConnectorCard({
  connector,
  account,
  onConnect,
  onDisconnect,
  onReauth,
  busy = false,
}: ConnectorCardProps) {
  const needsReauth = account?.status === "expired" || account?.status === "error";

  return (
    <article className="flex flex-col justify-between rounded-xl border border-border bg-surface p-5 shadow-panel transition-colors hover:border-primary/40">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <Link
              href={`/connectors/${encodeURIComponent(connector.id)}`}
              className="text-base font-semibold text-text hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              {connector.name}
            </Link>
            <p className="mt-0.5 text-xs text-text-muted">
              {connector.provider} · {connector.auth_type === "oauth2" ? "OAuth 2.0" : "API Key"}
            </p>
          </div>
          {account && <AccountStatusBadge status={account.status} />}
        </div>

        <p className="text-sm text-text-muted line-clamp-2">{connector.description}</p>

        {account && (
          <p className="text-xs text-text-muted">
            Account: <span className="font-medium text-text">{account.label}</span>
          </p>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-3">
        {!account ? (
          <Button
            size="sm"
            variant="primary"
            disabled={busy}
            leftIcon={
              connector.auth_type === "oauth2" ? (
                <Link2 className="h-3.5 w-3.5" />
              ) : (
                <KeyRound className="h-3.5 w-3.5" />
              )
            }
            onClick={() => onConnect?.(connector)}
          >
            Connect
          </Button>
        ) : (
          <>
            {needsReauth && onReauth && (
              <Button
                size="sm"
                variant="primary"
                disabled={busy}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
                onClick={() => onReauth(account)}
              >
                Re-authenticate
              </Button>
            )}
            {onDisconnect && (
              <Button
                size="sm"
                variant="outline"
                disabled={busy}
                leftIcon={<Unlink className="h-3.5 w-3.5" />}
                onClick={() => onDisconnect(account)}
              >
                Disconnect
              </Button>
            )}
          </>
        )}

        <Link
          href={`/connectors/${encodeURIComponent(connector.id)}`}
          className="ml-auto text-xs font-medium text-primary hover:underline"
        >
          Details
        </Link>
      </div>
    </article>
  );
}
