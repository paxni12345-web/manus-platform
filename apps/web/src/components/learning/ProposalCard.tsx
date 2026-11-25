/**
 * Proposal card component showing diff/source runs and approve/edit/reject controls.
 */

"use client";

import { useState } from "react";
import { Check, Pencil, Trash2, X } from "lucide-react";

import { Button } from "@/components/ui/Button";

export interface LearningProposalItem {
  readonly proposalId: string;
  readonly kind: "skill" | "playbook" | "lesson" | "macro";
  readonly title: string;
  readonly summary: string;
  readonly status: string;
  readonly evalDelta: number;
  readonly sourceRuns: readonly string[];
  readonly diffPreview?: string;
}

export interface ProposalCardProps {
  readonly proposal: LearningProposalItem;
  readonly onApprove: (proposalId: string) => void;
  readonly onEdit: (proposalId: string, nextSummary: string) => void;
  readonly onReject: (proposalId: string) => void;
  readonly onDelete?: (proposalId: string) => void;
}

/** Review card for an offline-distilled learning proposal. */
export function ProposalCard({
  proposal,
  onApprove,
  onEdit,
  onReject,
  onDelete,
}: ProposalCardProps) {
  const [editing, setEditing] = useState(false);
  const [draftSummary, setDraftSummary] = useState(proposal.summary);

  const handleSaveEdit = () => {
    onEdit(proposal.proposalId, draftSummary);
    setEditing(false);
  };

  return (
    <article
      aria-label={`Proposal ${proposal.title}`}
      className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-5"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <span className="text-xs font-medium uppercase tracking-wide text-text-muted">
            {proposal.kind} · {proposal.status}
          </span>
          <h2 className="text-sm font-semibold text-text">{proposal.title}</h2>
        </div>
        <span className="rounded-full bg-surface-muted px-2 py-0.5 text-xs font-medium text-text">
          Eval {proposal.evalDelta >= 0 ? `+${proposal.evalDelta.toFixed(2)}` : proposal.evalDelta.toFixed(2)}
        </span>
      </div>

      {editing ? (
        <div className="flex flex-col gap-2">
          <textarea
            aria-label="Edit proposal summary"
            className="w-full rounded border border-border bg-bg p-2 text-xs text-text"
            rows={3}
            value={draftSummary}
            onChange={(e) => setDraftSummary(e.target.value)}
          />
          <div className="flex gap-2">
            <Button size="sm" variant="primary" onClick={handleSaveEdit}>
              Save Edit
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <p className="text-xs text-text-muted">{proposal.summary}</p>
      )}

      {proposal.diffPreview && (
        <pre className="overflow-x-auto rounded bg-surface-muted p-2 text-xs text-text">
          {proposal.diffPreview}
        </pre>
      )}

      <p className="text-xs text-text-muted">
        Source runs: {proposal.sourceRuns.length > 0 ? proposal.sourceRuns.join(", ") : "None"}
      </p>

      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          variant="primary"
          leftIcon={<Check className="h-3.5 w-3.5" />}
          onClick={() => onApprove(proposal.proposalId)}
        >
          Approve
        </Button>
        <Button
          size="sm"
          variant="ghost"
          leftIcon={<Pencil className="h-3.5 w-3.5" />}
          onClick={() => setEditing(true)}
        >
          Edit
        </Button>
        <Button
          size="sm"
          variant="ghost"
          leftIcon={<X className="h-3.5 w-3.5" />}
          onClick={() => onReject(proposal.proposalId)}
        >
          Reject
        </Button>
        {onDelete && (
          <Button
            size="sm"
            variant="ghost"
            leftIcon={<Trash2 className="h-3.5 w-3.5" />}
            onClick={() => onDelete(proposal.proposalId)}
          >
            Delete
          </Button>
        )}
      </div>
    </article>
  );
}
