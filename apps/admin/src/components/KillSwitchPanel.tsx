"use client";

import { useState } from "react";
import { AlertTriangle, Power } from "lucide-react";
import { Alert, Button, Dialog, Switch, Textarea } from "@agent/ui";

export interface KillSwitchPanelProps {
  killSwitchEnabled: boolean;
  maintenanceEnabled: boolean;
  onToggleKillSwitch: (nextEnabled: boolean, reason: string) => Promise<void> | void;
  onToggleMaintenance: (nextEnabled: boolean) => Promise<void> | void;
}

export function KillSwitchPanel({
  killSwitchEnabled,
  maintenanceEnabled,
  onToggleKillSwitch,
  onToggleMaintenance,
}: KillSwitchPanelProps) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [pendingState, setPendingState] = useState(false);
  const [reason, setReason] = useState("");
  const [confirmPhrase, setConfirmPhrase] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const expectedPhrase = pendingState ? "ENABLE KILL SWITCH" : "DISABLE KILL SWITCH";
  const canConfirm = reason.trim().length >= 5 && confirmPhrase.trim() === expectedPhrase;

  const openConfirmation = (nextState: boolean) => {
    setPendingState(nextState);
    setReason("");
    setConfirmPhrase("");
    setConfirmOpen(true);
  };

  const handleConfirm = async () => {
    if (!canConfirm) return;
    setSubmitting(true);
    try {
      await onToggleKillSwitch(pendingState, reason.trim());
      setConfirmOpen(false);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-4 rounded-lg border border-border bg-surface-elevated p-4 shadow-panel">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Power className="h-4 w-4 text-danger" />
            <h3 className="text-base font-semibold text-text">Global Execution Kill Switch</h3>
          </div>
          <p className="text-xs text-text-muted">
            Immediately halts all new task dispatches and active agent loops across the cluster.
          </p>
        </div>
        <Button
          variant={killSwitchEnabled ? "secondary" : "danger"}
          onClick={() => openConfirmation(!killSwitchEnabled)}
        >
          {killSwitchEnabled ? "Disable Kill Switch" : "Activate Kill Switch"}
        </Button>
      </div>

      {killSwitchEnabled ? (
        <Alert variant="danger" title="Kill switch is ACTIVE">
          All agent executions are currently paused.
        </Alert>
      ) : null}

      <div className="flex items-center justify-between gap-4">
        <Switch
          checked={maintenanceEnabled}
          onChange={(checked) => void onToggleMaintenance(checked)}
          label="Maintenance Mode"
          description="Display maintenance banner and reject new user sign-ins."
        />
      </div>

      <Dialog
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title={pendingState ? "Confirm Global Kill Switch" : "Confirm Kill Switch Deactivation"}
        description="Two-step verification is required for cluster-wide execution controls."
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirmOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              disabled={!canConfirm}
              loading={submitting}
              onClick={() => void handleConfirm()}
            >
              Confirm Action
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <Alert variant="warning" icon={<AlertTriangle className="h-4 w-4" />}>
            Type <strong>{expectedPhrase}</strong> and provide an audit reason to proceed.
          </Alert>
          <Textarea
            label="Audit Reason"
            value={reason}
            onChange={setReason}
            placeholder="Incident reference or operational justification..."
            required
          />
          <label className="block space-y-1 text-sm">
            <span className="font-medium text-text">Confirmation Phrase</span>
            <input
              type="text"
              value={confirmPhrase}
              onChange={(e) => setConfirmPhrase(e.target.value)}
              placeholder={expectedPhrase}
              className="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-text"
            />
          </label>
        </div>
      </Dialog>
    </div>
  );
}
