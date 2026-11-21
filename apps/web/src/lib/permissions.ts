/**
 * Role permission helpers synced with server RBAC.
 *
 * Purpose: Provide deterministic client-side capability checks for org roles
 * (owner, admin, member, viewer) without duplicating server authorization.
 */

import type { OrgRole } from "@/stores/org-store";

export type Permission =
  | "org:read"
  | "org:write"
  | "members:invite"
  | "members:manage"
  | "policies:write"
  | "connectors:manage"
  | "skills:manage"
  | "schedules:manage"
  | "privacy:export"
  | "privacy:delete";

const ROLE_PERMISSIONS: Readonly<Record<OrgRole, readonly Permission[]>> = {
  owner: [
    "org:read",
    "org:write",
    "members:invite",
    "members:manage",
    "policies:write",
    "connectors:manage",
    "skills:manage",
    "schedules:manage",
    "privacy:export",
    "privacy:delete",
  ],
  admin: [
    "org:read",
    "org:write",
    "members:invite",
    "members:manage",
    "policies:write",
    "connectors:manage",
    "skills:manage",
    "schedules:manage",
    "privacy:export",
  ],
  member: [
    "org:read",
    "connectors:manage",
    "skills:manage",
    "schedules:manage",
    "privacy:export",
    "privacy:delete",
  ],
  viewer: ["org:read", "privacy:export"],
};

const ROLE_RANK: Readonly<Record<OrgRole, number>> = {
  owner: 4,
  admin: 3,
  member: 2,
  viewer: 1,
};

/** Return the list of permissions granted to an organization role. */
export function getRolePermissions(role: OrgRole): readonly Permission[] {
  return ROLE_PERMISSIONS[role] ?? [];
}

/** Check whether a role has a specific permission. */
export function hasPermission(
  role: OrgRole | null | undefined,
  permission: Permission,
): boolean {
  if (!role) return false;
  return ROLE_PERMISSIONS[role]?.includes(permission) ?? false;
}

/** Check whether an actor role can assign or change a member to targetRole. */
export function canAssignRole(actorRole: OrgRole, targetRole: OrgRole): boolean {
  if (actorRole === "owner") return true;
  if (actorRole === "admin") {
    return ROLE_RANK[targetRole] < ROLE_RANK.owner;
  }
  return false;
}
