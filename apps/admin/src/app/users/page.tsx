"use client";

import { useEffect, useState } from "react";
import { Alert, Badge, Button, SearchInput, Table } from "@agent/ui";
import { BreakGlassDialog } from "../../components/BreakGlassDialog";
import { UserDrawer } from "../../components/UserDrawer";
import { adminApi, type AdminUser } from "../../lib/admin-api";
import { formatUsd, maskEmail } from "../../lib/format";

export default function AdminUsersPage() {
  const [query, setQuery] = useState("");
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [selectedUser, setSelectedUser] = useState<AdminUser | null>(null);
  const [breakGlassUser, setBreakGlassUser] = useState<AdminUser | null>(null);
  const [grantedIds, setGrantedIds] = useState<Record<string, boolean>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listUsers(query)
      .then((res) => {
        if (active) setUsers(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load users");
      });
    return () => {
      active = false;
    };
  }, [query]);

  const handleBreakGlassSubmit = async (userId: string, reason: string) => {
    await adminApi.requestBreakGlass(userId, reason);
    setGrantedIds((prev) => ({ ...prev, [userId]: true }));
  };

  const handleSuspend = async (user: AdminUser) => {
    await adminApi.suspendUser(user.id, "Suspended via admin console");
    setUsers((prev) =>
      prev.map((u) => (u.id === user.id ? { ...u, status: "suspended" } : u)),
    );
    setSelectedUser(null);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-text">Users</h1>
          <p className="text-xs text-text-muted">Search users, inspect plans/credits, or suspend accounts.</p>
        </div>
        <SearchInput
          value={query}
          onChange={setQuery}
          placeholder="Search by user ID or email..."
          aria-label="Search users"
          className="w-72"
        />
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Table
        data={users.map((u) => ({ ...u }))}
        getRowKey={(row) => row.id}
        emptyMessage="No users found"
        columns={[
          { key: "id", header: "User ID", accessor: (r) => <span className="font-mono text-xs">{r.id}</span> },
          { key: "email", header: "Email (Masked)", accessor: (r) => maskEmail(r.email) },
          { key: "plan", header: "Plan", accessor: (r) => r.plan },
          { key: "credits", header: "Credits", align: "right", accessor: (r) => formatUsd(r.credits_usd) },
          {
            key: "status",
            header: "Status",
            accessor: (r) => (
              <Badge variant={r.status === "active" ? "success" : "danger"} size="sm">
                {r.status}
              </Badge>
            ),
          },
          {
            key: "actions",
            header: "Actions",
            align: "right",
            accessor: (r) => (
              <Button size="sm" variant="secondary" onClick={() => setSelectedUser(r)}>
                Inspect
              </Button>
            ),
          },
        ]}
      />

      <UserDrawer
        user={selectedUser}
        open={selectedUser !== null}
        onClose={() => setSelectedUser(null)}
        breakGlassGranted={selectedUser ? Boolean(grantedIds[selectedUser.id]) : false}
        onRequestBreakGlass={(user) => setBreakGlassUser(user)}
        onSuspendUser={(user) => void handleSuspend(user)}
      />

      <BreakGlassDialog
        open={breakGlassUser !== null}
        targetUserId={breakGlassUser?.id ?? ""}
        onClose={() => setBreakGlassUser(null)}
        onSubmit={handleBreakGlassSubmit}
      />
    </div>
  );
}
