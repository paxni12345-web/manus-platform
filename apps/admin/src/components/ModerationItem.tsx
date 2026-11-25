"use client";

import { useState } from "react";
import { Check, X } from "lucide-react";
import { Alert, Badge, Button, Textarea } from "@agent/ui";
import type { ModerationCase } from "../lib/admin-api";
import { formatDateTime } from "../lib/format";

export interface ModerationItemProps {
  item: ModerationCase;
  onDecide: (
    caseId: string,
    decision: "approved" | "rejected",
    reason: string,
  ) => Promise<{ audit_id?: string } | void>;
}

const SEVERITY_VARIANT: Record<ModerationCase["severity"], "neutral" | "warning" | "danger"> = {
  low: "neutral",
  medium: "warning",
  high: "danger",
  critical: "danger",
};

export function ModerationItem({ item, onDecide }: ModerationItemProps) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [auditId, setAuditId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleDecision = async (decision: "approved" | "rejected") => {
    if (reason.trim().length < 3) {
      setError("A moderation reason (min 3 characters) is required for the audit log.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const res = await onDecide(item.id, decision, reason.trim());
      if (res && typeof res.audit_id === "string") {
        setAuditId(res.audit_id);
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface-elevated p-4 shadow-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge variant={SEVERITY_VARIANT[item.severity]} size="sm">
            {item.severity}
          </Badge>
          <span className="font-mono text-xs text-text-muted">
            Case {item.id} · Task {item.task_id}
          </span>
        </div>
        <span className="text-xs text-text-muted">{formatDateTime(item.created_at)}</span>
      </div>

      <p className="text-sm font-medium text-text">{item.reason}</p>
      <pre className="max-h-32 overflow-auto rounded border border-border bg-surface p-2.5 font-mono text-xs text-text">
        {item.excerpt}
      </pre>

      <Textarea
        label="Decision Reason (Audit)"
        value={reason}
        onChange={setReason}
        placeholder="Explain policy decision for audit trail..."
        required
      />

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {auditId ? (
        <Alert variant="success">Decision recorded in audit log ({auditId}).</Alert>
      ) : null}

      <div className="flex justify-end gap-2">
        <Button
          size="sm"
          variant="secondary"
          disabled={submitting}
          icon={<Check className="h-3.5 w-3.5" />}
          onClick={() => void handleDecision("approved")}
        >
          Approve
        </Button>
        <Button
          size="sm"
          variant="danger"
          disabled={submitting}
          icon={<X className="h-3.5 w-3.5" />}
          onClick={() => void handleDecision("rejected")}
        >
          Reject
        </Button>
      </div>
    </div>
  );
}
