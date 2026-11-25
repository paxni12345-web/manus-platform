"use client";

import { useEffect, useState } from "react";
import { Alert } from "@agent/ui";
import { DlqTable } from "../../components/DlqTable";
import { KillSwitchPanel } from "../../components/KillSwitchPanel";
import { adminApi, type DlqEntry } from "../../lib/admin-api";

export default function AdminSystemPage() {
  const [killSwitchEnabled, setKillSwitchEnabled] = useState(false);
  const [maintenanceEnabled, setMaintenanceEnabled] = useState(false);
  const [dlqEntries, setDlqEntries] = useState<DlqEntry[]>([]);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listDlq()
      .then((res) => {
        if (active) setDlqEntries(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load DLQ entries");
      });
    return () => {
      active = false;
    };
  }, []);

  const handleToggleKillSwitch = async (nextEnabled: boolean, reason: string) => {
    const res = await adminApi.setKillSwitch(nextEnabled, reason);
    setKillSwitchEnabled(res.enabled);
    setStatusMessage(`Kill switch ${res.enabled ? "activated" : "deactivated"}.`);
  };

  const handleToggleMaintenance = async (nextEnabled: boolean) => {
    const res = await adminApi.setMaintenanceMode(nextEnabled);
    setMaintenanceEnabled(res.enabled);
    setStatusMessage(`Maintenance mode ${res.enabled ? "enabled" : "disabled"}.`);
  };

  const handleReplay = async (entryId: string) => {
    await adminApi.replayDlq(entryId);
    setDlqEntries((prev) => prev.filter((e) => e.id !== entryId));
    setStatusMessage(`Replayed DLQ entry ${entryId}.`);
  };

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-xl font-bold text-text">System Controls & DLQ</h1>
        <p className="text-xs text-text-muted">
          Cluster-wide emergency kill switch, maintenance mode, and dead-letter queue replay.
        </p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {statusMessage ? <Alert variant="info">{statusMessage}</Alert> : null}

      <KillSwitchPanel
        killSwitchEnabled={killSwitchEnabled}
        maintenanceEnabled={maintenanceEnabled}
        onToggleKillSwitch={handleToggleKillSwitch}
        onToggleMaintenance={handleToggleMaintenance}
      />

      <section className="space-y-2">
        <h2 className="text-base font-semibold text-text">Dead-Letter Queue</h2>
        <DlqTable entries={dlqEntries} onReplay={handleReplay} />
      </section>
    </div>
  );
}
