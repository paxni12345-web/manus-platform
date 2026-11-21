/**
 * Dialog for authorizing a connector via OAuth 2.0 or API key with least-privilege scope review.
 *
 * Purpose: Explain least-privilege scopes clearly before the user authorizes a connection.
 */

"use client";

import { ShieldAlert } from "lucide-react";
import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import type { ConnectAccountInput, ConnectorCatalogItem } from "@/hooks/use-connectors";

import { ScopeList } from "./ScopeList";

export interface OAuthConnectDialogProps {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly connector: ConnectorCatalogItem | null;
  readonly onConfirm: (input: ConnectAccountInput) => Promise<void> | void;
  readonly loading?: boolean;
}

/** Modal dialog that explains least-privilege scopes and collects optional label / API key. */
export function OAuthConnectDialog({
  open,
  onOpenChange,
  connector,
  onConfirm,
  loading = false,
}: OAuthConnectDialogProps) {
  const [label, setLabel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [error, setError] = useState<string | null>(null);

  const labelId = useId();
  const apiKeyId = useId();

  if (!connector) return null;

  const isApiKey = connector.auth_type === "api_key";
  const scopes = connector.scopes ?? [];

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (isApiKey && !apiKey.trim()) {
      setError("API key is required.");
      return;
    }
    try {
      await onConfirm({
        connector_id: connector.id,
        label: label.trim() || undefined,
        credentials: isApiKey ? { api_key: apiKey.trim() } : undefined,
      });
      setLabel("");
      setApiKey("");
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect account.");
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={`Connect ${connector.name}`}
      description={`Authorize ${connector.provider} using least-privilege permissions.`}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-lg border border-border bg-surface-elevated p-3 text-xs text-text-muted">
          <div className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
            <p>
              <span className="font-semibold text-text">Least-privilege access:</span> This
              integration only requests the minimum scopes needed to perform its actions. You can
              revoke access at any time.
            </p>
          </div>
        </div>

        <div className="space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Permissions requested
          </h3>
          <ScopeList scopes={scopes} />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={labelId} className="block text-sm font-medium text-text">
            Account label (optional)
          </label>
          <input
            id={labelId}
            type="text"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder={`e.g. Work ${connector.name}`}
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          />
        </div>

        {isApiKey && (
          <div className="space-y-1.5">
            <label htmlFor={apiKeyId} className="block text-sm font-medium text-text">
              API key
            </label>
            <input
              id={apiKeyId}
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="Enter API key"
              className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            />
          </div>
        )}

        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={loading}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={loading}>
            {isApiKey ? "Save & Connect" : "Authorize & Connect"}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
