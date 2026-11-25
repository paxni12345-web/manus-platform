"use client";

import { useEffect, useState } from "react";
import { Alert } from "@agent/ui";
import { CostChart } from "../../components/CostChart";
import { adminApi, type AdminCostPoint } from "../../lib/admin-api";

export default function AdminCostsPage() {
  const [costs, setCosts] = useState<AdminCostPoint[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .getCosts()
      .then((res) => {
        if (active) setCosts(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load cost metrics");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Cost & Anomaly Explorer</h1>
        <p className="text-xs text-text-muted">
          Daily LLM and tool spend by model with automated anomaly detection.
        </p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <CostChart data={costs} title="Daily Spend by Model" />
    </div>
  );
}
