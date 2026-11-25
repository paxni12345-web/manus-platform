"use client";

import { useState } from "react";
import { ShieldAlert } from "lucide-react";
import { Alert, Button, Dialog, Textarea } from "@agent/ui";

export interface BreakGlassDialogProps {
  open: boolean;
  targetUserId: string;
  onClose: () => void;
  onSubmit: (userId: string, reason: string) => Promise<void> | void;
}

export function BreakGlassDialog({
  open,
  targetUserId,
  onClose,
  onSubmit,
}: BreakGlassDialogProps) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const trimmed = reason.trim();
  const isValid = trimmed.length >= 10;

  const handleSubmit = async () => {
    if (!isValid) {
      setError("Audit reason is mandatory (minimum 10 characters).");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit(targetUserId, trimmed);
      setReason("");
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Break-Glass PII & Prompt Access"
      description={`Requesting temporary unmasked access for user ${targetUserId}.`}
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="danger"
            disabled={!isValid}
            loading={submitting}
            icon={<ShieldAlert className="h-4 w-4" />}
            onClick={() => void handleSubmit()}
          >
            Grant Break-Glass Access
          </Button>
        </div>
      }
    >
      <div className="space-y-3">
        <Alert variant="warning">
          Every break-glass access is permanently logged to the immutable admin audit trail and
          triggers security notification.
        </Alert>
        <Textarea
          label="Audit Reason"
          value={reason}
          onChange={setReason}
          placeholder="Ticket/incident ID and justification (min 10 chars)..."
          required
          error={error ?? undefined}
        />
      </div>
    </Dialog>
  );
}
