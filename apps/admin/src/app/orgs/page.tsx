"use client";

import { useEffect, useState } from "react";
import { Alert, SearchInput, Table } from "@agent/ui";
import { adminApi, type AdminOrg } from "../../lib/admin-api";
import { formatDateTime, formatNumber, formatUsd } from "../../lib/format";

export default function AdminOrgsPage() {
  const [query, setQuery] = useState("");
  const [orgs, setOrgs] = useState<AdminOrg[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listOrgs(query)
      .then((res) => {
        if (active) setOrgs(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load organizations");
      });
    return () => {
      active = false;
    };
  }, [query]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-text">Organizations</h1>
          <p className="text-xs text-text-muted">Inspect enterprise workspaces, seat counts, and monthly spend.</p>
        </div>
        <SearchInput
          value={query}
          onChange={setQuery}
          placeholder="Search organizations..."
          aria-label="Search organizations"
          className="w-72"
        />
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Table
        data={orgs.map((o) => ({ ...o }))}
        getRowKey={(row) => row.id}
        emptyMessage="No organizations found"
        columns={[
          { key: "id", header: "Org ID", accessor: (r) => <span className="font-mono text-xs">{r.id}</span> },
          { key: "name", header: "Name", accessor: (r) => r.name },
          { key: "plan", header: "Plan", accessor: (r) => r.plan },
          { key: "members", header: "Members", align: "right", accessor: (r) => formatNumber(r.member_count) },
          { key: "spend", header: "Monthly Spend", align: "right", accessor: (r) => formatUsd(r.monthly_spend_usd) },
          { key: "created", header: "Created", accessor: (r) => formatDateTime(r.created_at) },
        ]}
      />
    </div>
  );
}
