"use client";

import { useEffect, useState } from "react";
import { Activity, Box, DollarSign, Layers, AlertOctagon } from "lucide-react";
import { Alert } from "@agent/ui";
import { StatCard } from "../components/StatCard";
import { adminApi, type AdminOverview } from "../lib/admin-api";
import { formatNumber, formatPercent, formatUsd } from "../lib/format";

export default function AdminOverviewPage() {
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .getOverview()
      .then((data) => {
        if (active) setOverview(data);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load overview");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold text-text">Operations Overview</h1>
        <p className="text-sm text-text-muted">
          Live cluster health, execution queue, sandbox utilization, and daily spend.
        </p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          label="Running Tasks"
          value={overview ? formatNumber(overview.running_tasks) : null}
          trend={overview?.trends?.running_tasks}
          icon={<Activity className="h-4 w-4" />}
        />
        <StatCard
          label="Queued Tasks"
          value={overview ? formatNumber(overview.queued_tasks) : null}
          icon={<Layers className="h-4 w-4" />}
        />
        <StatCard
          label="Active Sandboxes"
          value={overview ? formatNumber(overview.active_sandboxes) : null}
          icon={<Box className="h-4 w-4" />}
        />
        <StatCard
          label="Cost Today"
          value={overview ? formatUsd(overview.cost_today_usd) : null}
          trend={overview?.trends?.cost_today}
          icon={<DollarSign className="h-4 w-4" />}
        />
        <StatCard
          label="Error Rate"
          value={overview ? formatPercent(overview.error_rate_percent) : null}
          trend={overview?.trends?.error_rate}
          variant="danger"
          icon={<AlertOctagon className="h-4 w-4" />}
        />
      </section>
    </div>
  );
}
