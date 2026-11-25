"use client";

import React from "react";

export interface MultiApprovalItem {
  readonly request_id: string;
  readonly action: string;
  readonly requested_by: string;
  readonly required_approvals: number;
  readonly approvers: readonly string[];
  readonly state: "pending" | "approved" | "rejected" | "expired";
}

interface ApprovalInboxProps {
  readonly currentUserId: string;
  readonly requests: readonly MultiApprovalItem[];
  readonly onApprove: (requestId: string) => void;
}

/** Multi-approver inbox; hides approve button when currentUserId is the requester. */
export function ApprovalInbox({
  currentUserId,
  requests,
  onApprove,
}: ApprovalInboxProps) {
  return (
    <section className="space-y-3 rounded-lg border border-border bg-surface p-5">
      <h2 className="text-base font-semibold text-text">Pending Multi-Approvals</h2>
      {requests.length === 0 ? (
        <p className="text-xs text-text-muted">No pending approval requests.</p>
      ) : (
        <ul className="space-y-2">
          {requests.map((req) => {
            const isRequester = req.requested_by === currentUserId;
            const alreadyApproved = req.approvers.includes(currentUserId);
            const canApprove =
              req.state === "pending" && !isRequester && !alreadyApproved;
            return (
              <li
                key={req.request_id}
                className="flex items-center justify-between rounded border border-border bg-bg p-3 text-sm"
              >
                <div>
                  <div className="font-medium text-text">{req.action}</div>
                  <div className="text-xs text-text-muted">
                    Requested by {req.requested_by} · {req.approvers.length}/
                    {req.required_approvals} approvals ({req.state})
                  </div>
                </div>
                {canApprove && (
                  <button
                    type="button"
                    onClick={() => onApprove(req.request_id)}
                    className="rounded bg-accent px-3 py-1 text-xs font-medium text-white"
                  >
                    Approve
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
