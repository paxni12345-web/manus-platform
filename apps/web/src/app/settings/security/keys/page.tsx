"use client";

import React, { useState } from "react";

import { ApprovalInbox, type MultiApprovalItem } from "@/components/security/ApprovalInbox";
import { KeyRevokeDialog } from "@/components/security/KeyRevokeDialog";
import { apiClient } from "@/lib/api-client";

/** Organization BYOK encryption key management with crypto-shred warning and multi-approval. */
export default function OrgKeysPage() {
  const [orgId] = useState("org-1");
  const [provider, setProvider] = useState("aws_kms");
  const [keyRef, setKeyRef] = useState("arn:aws:kms:ap-southeast-1:123456:key/org-1");
  const [revokeOpen, setRevokeOpen] = useState(false);
  const [approvals, setApprovals] = useState<MultiApprovalItem[]>([]);
  const [status, setStatus] = useState<string | null>(null);

  const handleSaveKey = async () => {
    await apiClient.request(`/v1/orgs/${orgId}/keys`, {
      method: "PUT",
      body: { provider, key_ref: keyRef },
    });
    setStatus("BYOK key configuration saved.");
  };

  const handleConfirmRevoke = async () => {
    const res = await apiClient.request<{ approval_request?: MultiApprovalItem }>(
      `/v1/orgs/${orgId}/keys/revoke`,
      { method: "POST", body: { required_approvals: 2 } }
    );
    if (res.approval_request) {
      setApprovals((prev) => [res.approval_request!, ...prev]);
    }
    setRevokeOpen(false);
    setStatus("Key revocation request submitted for multi-approver sign-off.");
  };

  const handleApprove = async (requestId: string) => {
    await apiClient.request(
      `/v1/orgs/${orgId}/keys/approvals/${requestId}/approve`,
      { method: "POST" }
    );
  };

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <header>
        <h1 className="text-2xl font-semibold text-text">Customer-Managed Keys (BYOK)</h1>
        <p className="text-sm text-text-muted">
          Configure envelope encryption keys. Revoking a key performs irreversible crypto-shredding.
        </p>
      </header>

      {status && <p className="text-xs text-success">{status}</p>}

      <section className="space-y-3 rounded-lg border border-border bg-surface p-5">
        <div className="flex flex-wrap gap-3">
          <select
            aria-label="KMS Provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
          >
            <option value="aws_kms">AWS KMS</option>
            <option value="gcp_kms">GCP Cloud KMS</option>
            <option value="azure_kv">Azure Key Vault</option>
            <option value="vault_transit">HashiCorp Vault Transit</option>
          </select>
          <input
            type="text"
            aria-label="Key Reference"
            value={keyRef}
            onChange={(e) => setKeyRef(e.target.value)}
            className="flex-1 rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
          />
        </div>
        <div className="flex gap-3">
          <button
            type="button"
            onClick={() => void handleSaveKey()}
            className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
          >
            Save Key Configuration
          </button>
          <button
            type="button"
            onClick={() => setRevokeOpen(true)}
            className="rounded border border-danger px-3 py-1.5 text-sm font-medium text-danger"
          >
            Revoke Key (Crypto-Shred)
          </button>
        </div>
      </section>

      <KeyRevokeDialog
        open={revokeOpen}
        orgName={orgId}
        onConfirm={handleConfirmRevoke}
        onCancel={() => setRevokeOpen(false)}
      />

      <ApprovalInbox
        currentUserId="admin-1"
        requests={approvals}
        onApprove={(id) => void handleApprove(id)}
      />
    </main>
  );
}
