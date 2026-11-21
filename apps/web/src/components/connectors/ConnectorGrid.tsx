/**
 * Responsive grid of ConnectorCard items with search filtering and empty state.
 *
 * Purpose: Present available and connected connectors with quick search and actions.
 */

"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";

import type { ConnectedAccount, ConnectorCatalogItem } from "@/hooks/use-connectors";

import { ConnectorCard } from "./ConnectorCard";

export interface ConnectorGridProps {
  readonly catalog: readonly ConnectorCatalogItem[];
  readonly accounts: readonly ConnectedAccount[];
  readonly onConnect?: (connector: ConnectorCatalogItem) => void;
  readonly onDisconnect?: (account: ConnectedAccount) => void;
  readonly onReauth?: (account: ConnectedAccount) => void;
  readonly busy?: boolean;
}

/** Searchable grid of connector cards paired with their linked account state. */
export function ConnectorGrid({
  catalog,
  accounts,
  onConnect,
  onDisconnect,
  onReauth,
  busy = false,
}: ConnectorGridProps) {
  const [query, setQuery] = useState("");

  const accountsByConnector = useMemo(() => {
    const map = new Map<string, ConnectedAccount>();
    for (const acc of accounts) {
      map.set(acc.connector_id, acc);
    }
    return map;
  }, [accounts]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return catalog;
    return catalog.filter(
      (item) =>
        item.name.toLowerCase().includes(q) ||
        item.provider.toLowerCase().includes(q) ||
        item.description.toLowerCase().includes(q),
    );
  }, [catalog, query]);

  return (
    <div className="space-y-4">
      <div className="relative max-w-sm">
        <Search
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted"
          aria-hidden="true"
        />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter connectors..."
          aria-label="Filter connectors"
          className="h-9 w-full rounded-md border border-border bg-surface pl-9 pr-3 text-sm text-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        />
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-text-muted">
          No connectors match your filter.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((connector) => (
            <ConnectorCard
              key={connector.id}
              connector={connector}
              account={accountsByConnector.get(connector.id)}
              onConnect={onConnect}
              onDisconnect={onDisconnect}
              onReauth={onReauth}
              busy={busy}
            />
          ))}
        </div>
      )}
    </div>
  );
}
