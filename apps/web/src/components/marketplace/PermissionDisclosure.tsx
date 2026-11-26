"use client";

import React from "react";

export interface PermissionDisclosureProps {
  readonly permissions: readonly string[];
  readonly title?: string;
}

const PERMISSION_LABELS: Record<string, string> = {
  "files:read": "Read workspace files",
  "files:write": "Create or modify workspace files",
  "network:outbound": "Make outbound HTTP requests",
  "db:read": "Read organization database records",
  "secrets:read": "Access configured connector credentials",
};

/** Displays every requested permission in human-readable form before installation. */
export function PermissionDisclosure({
  permissions,
  title = "Requested Permissions",
}: PermissionDisclosureProps) {
  return (
    <section
      aria-label={title}
      className="rounded-lg border border-border bg-surface p-3 text-sm"
    >
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-text-muted">
        {title}
      </h3>
      {permissions.length === 0 ? (
        <p className="text-xs text-text-muted">No elevated permissions required.</p>
      ) : (
        <ul className="space-y-1.5">
          {permissions.map((perm) => (
            <li key={perm} className="flex items-start justify-between gap-2 text-xs">
              <span className="font-mono font-medium text-text">{perm}</span>
              <span className="text-text-muted">
                {PERMISSION_LABELS[perm] ?? "Custom capability scope"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
