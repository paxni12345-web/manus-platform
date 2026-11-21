/**
 * Prompt card requesting user OAuth/API authorization for an external connector.
 *
 * Purpose: Let the user authorize or dismiss a connector permission request inline in chat.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { KeyRound, ShieldCheck } from "lucide-react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export interface ConnectorAuthPromptProps {
  readonly connectorName: string;
  readonly provider?: string;
  readonly reason?: string;
  readonly scopes?: readonly string[];
  readonly loading?: boolean;
  readonly onAuthorize: () => void | Promise<void>;
  readonly onDismiss?: () => void;
  readonly className?: string;
}

/** Inline card prompting the user to authorize a third-party connector. */
export function ConnectorAuthPrompt({
  connectorName,
  provider,
  reason,
  scopes = [],
  loading = false,
  onAuthorize,
  onDismiss,
  className,
}: ConnectorAuthPromptProps) {
  return (
    <section
      aria-label={`Authorize ${connectorName}`}
      className={twMerge(
        clsx(
          "rounded-xl border border-primary/30 bg-surface p-4 text-text shadow-panel",
          className,
        ),
      )}
    >
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <KeyRound className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold">
              Connect {connectorName}
            </h3>
            {provider && (
              <span className="rounded bg-surface-elevated px-1.5 py-0.5 text-[11px] text-text-muted">
                {provider}
              </span>
            )}
          </div>
          {reason && (
            <p className="text-xs text-text-muted">{reason}</p>
          )}
          {scopes.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <ShieldCheck className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
              {scopes.map((scope) => (
                <span
                  key={scope}
                  className="rounded-md border border-border bg-bg px-1.5 py-0.5 font-mono text-[11px] text-text-muted"
                >
                  {scope}
                </span>
              ))}
            </div>
          )}
          <div className="flex items-center gap-2 pt-2">
            <Button
              variant="primary"
              size="sm"
              loading={loading}
              onClick={() => void onAuthorize()}
            >
              Authorize {connectorName}
            </Button>
            {onDismiss && (
              <Button
                variant="ghost"
                size="sm"
                disabled={loading}
                onClick={onDismiss}
              >
                Dismiss
              </Button>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
