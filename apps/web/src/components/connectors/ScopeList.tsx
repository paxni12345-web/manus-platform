/**
 * Renders requested OAuth or API scopes with human-readable descriptions.
 *
 * Purpose: Help users audit least-privilege permissions before authorizing a connector.
 */

"use client";

import { ShieldCheck } from "lucide-react";

export interface ScopeListProps {
  readonly scopes: readonly string[];
  readonly emptyText?: string;
  readonly className?: string;
}

const SCOPE_DESCRIPTIONS: Readonly<Record<string, string>> = {
  read: "Read-only access to basic resources",
  write: "Create and update resources on your behalf",
  "repo:read": "Read repository metadata and source files",
  "repo:write": "Push commits and manage repository contents",
  "user:email": "Read your primary email address",
  "drive.readonly": "View and download files in your Drive",
  "calendar.readonly": "View your calendar events and availability",
  "mail.send": "Send emails from your account",
};

function describeScope(scope: string): string {
  if (SCOPE_DESCRIPTIONS[scope]) {
    return SCOPE_DESCRIPTIONS[scope];
  }
  const normalized = scope.toLowerCase();
  if (normalized.includes("read") || normalized.includes("view")) {
    return "Read-only access to this resource";
  }
  if (normalized.includes("write") || normalized.includes("admin")) {
    return "Modify or manage this resource";
  }
  return "Requested connector permission";
}

/** Accessible list of OAuth scopes with least-privilege descriptions. */
export function ScopeList({
  scopes,
  emptyText = "No additional permissions requested.",
  className,
}: ScopeListProps) {
  if (scopes.length === 0) {
    return <p className="text-sm text-text-muted">{emptyText}</p>;
  }

  return (
    <ul aria-label="Requested scopes" className={className ?? "space-y-2"}>
      {scopes.map((scope) => (
        <li
          key={scope}
          className="flex items-start gap-2.5 rounded-lg border border-border bg-surface-elevated px-3 py-2 text-sm"
        >
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
          <div className="min-w-0">
            <code className="font-mono text-xs font-semibold text-text">{scope}</code>
            <p className="text-xs text-text-muted">{describeScope(scope)}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}
