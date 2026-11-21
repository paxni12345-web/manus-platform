import { describe, expect, it } from "vitest";
import { canAssignRole, getRolePermissions, hasPermission } from "./permissions";

describe("permissions", () => {
  it("grants full permissions to owner and restricts viewer", () => {
    expect(hasPermission("owner", "policies:write")).toBe(true);
    expect(hasPermission("owner", "privacy:delete")).toBe(true);
    expect(hasPermission("viewer", "org:read")).toBe(true);
    expect(hasPermission("viewer", "policies:write")).toBe(false);
    expect(hasPermission(null, "org:read")).toBe(false);
  });

  it("checks role assignment hierarchy", () => {
    expect(canAssignRole("owner", "admin")).toBe(true);
    expect(canAssignRole("owner", "owner")).toBe(true);
    expect(canAssignRole("admin", "member")).toBe(true);
    expect(canAssignRole("admin", "owner")).toBe(false);
    expect(canAssignRole("member", "viewer")).toBe(false);
  });

  it("returns permission list for role", () => {
    expect(getRolePermissions("admin")).toContain("members:invite");
    expect(getRolePermissions("viewer")).not.toContain("members:invite");
  });
});
