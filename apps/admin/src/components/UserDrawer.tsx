"use client";

import { Lock, ShieldAlert, UserX } from "lucide-react";
import { Alert, Badge, Button, Drawer } from "@agent/ui";
import type { AdminUser } from "../lib/admin-api";
import { formatDateTime, formatUsd, maskEmail } from "../lib/format";

export interface UserDrawerProps {
  user: AdminUser | null;
  open: boolean;
  onClose: () => void;
  breakGlassGranted?: boolean;
  promptPreview?: string | null;
  onRequestBreakGlass?: (user: AdminUser) => void;
  onSuspendUser?: (user: AdminUser) => void;
}

export function UserDrawer({
  user,
  open,
  onClose,
  breakGlassGranted = false,
  promptPreview = null,
  onRequestBreakGlass,
  onSuspendUser,
}: UserDrawerProps) {
  return (
    <Drawer
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) onClose();
      }}
      title={user ? `User ${user.id}` : "User Details"}
      description="Minimal operational metadata. PII and prompt contents are masked by default."
    >
      {user ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <Badge variant={user.status === "active" ? "success" : "danger"} size="sm">
              {user.status}
            </Badge>
            <span className="text-xs text-text-muted">
              Created {formatDateTime(user.created_at)}
            </span>
          </div>

          <dl className="space-y-2 rounded-lg border border-border bg-surface p-3 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-text-muted">Email</dt>
              <dd className="font-mono text-text" data-testid="user-drawer-email">
                {breakGlassGranted ? user.email : maskEmail(user.email)}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-text-muted">Plan</dt>
              <dd className="font-medium text-text">{user.plan}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-text-muted">Credits</dt>
              <dd className="tabular-nums text-text">{formatUsd(user.credits_usd)}</dd>
            </div>
          </dl>

          <div className="space-y-2 rounded-lg border border-border bg-surface p-3">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-text-muted">
                <Lock className="h-3.5 w-3.5" /> Prompt Content
              </span>
              {!breakGlassGranted && onRequestBreakGlass ? (
                <Button
                  size="sm"
                  variant="secondary"
                  icon={<ShieldAlert className="h-3.5 w-3.5" />}
                  onClick={() => onRequestBreakGlass(user)}
                >
                  Request Break-Glass
                </Button>
              ) : null}
            </div>

            {breakGlassGranted ? (
              <pre className="max-h-40 overflow-auto rounded bg-surface-elevated p-2 font-mono text-xs text-text">
                {promptPreview ?? "No recent prompt content available."}
              </pre>
            ) : (
              <Alert variant="info">
                PII and prompt content hidden. Break-glass authorization with audit reason required.
              </Alert>
            )}
          </div>

          {onSuspendUser && user.status === "active" ? (
            <div className="flex justify-end pt-2">
              <Button
                variant="danger"
                size="sm"
                icon={<UserX className="h-3.5 w-3.5" />}
                onClick={() => onSuspendUser(user)}
              >
                Suspend Account
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}
    </Drawer>
  );
}
