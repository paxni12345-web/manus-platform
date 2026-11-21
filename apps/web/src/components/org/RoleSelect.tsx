/**
 * Accessible organization role selector enforcing RBAC assignment rules.
 *
 * Purpose: Let authorized actors assign org roles while disabling roles prohibited by canAssignRole.
 */

"use client";

import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

import { canAssignRole } from "@/lib/permissions";
import type { OrgRole } from "@/stores/org-store";

const ALL_ROLES: readonly OrgRole[] = ["owner", "admin", "member", "viewer"];

const ROLE_LABELS: Readonly<Record<OrgRole, string>> = {
  owner: "Owner",
  admin: "Admin",
  member: "Member",
  viewer: "Viewer",
};

export interface RoleSelectProps {
  readonly value: OrgRole;
  readonly onChange: (role: OrgRole) => void;
  readonly actorRole: OrgRole;
  readonly disabled?: boolean;
  readonly id?: string;
  readonly ariaLabel?: string;
  readonly className?: string;
}

/** Dropdown selector for organization roles gated by actor assignment permissions. */
export function RoleSelect({
  value,
  onChange,
  actorRole,
  disabled = false,
  id,
  ariaLabel = "Organization role",
  className,
}: RoleSelectProps) {
  return (
    <select
      id={id}
      aria-label={ariaLabel}
      value={value}
      disabled={disabled}
      onChange={(event) => onChange(event.target.value as OrgRole)}
      className={twMerge(
        clsx(
          "h-9 rounded-md border border-border bg-surface px-2.5 text-sm text-text",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
          "disabled:cursor-not-allowed disabled:opacity-50",
          className,
        ),
      )}
    >
      {ALL_ROLES.map((roleOption) => {
        const allowed = canAssignRole(actorRole, roleOption);
        return (
          <option key={roleOption} value={roleOption} disabled={!allowed}>
            {ROLE_LABELS[roleOption]}
          </option>
        );
      })}
    </select>
  );
}
