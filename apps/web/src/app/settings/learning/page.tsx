/**
 * Settings page for managing self-learning consent and reviewing proposals.
 */

"use client";

import { useState } from "react";

import { ConsentToggle } from "@/components/learning/ConsentToggle";
import {
  ProposalCard,
  type LearningProposalItem,
} from "@/components/learning/ProposalCard";

const INITIAL_PROPOSALS: readonly LearningProposalItem[] = [
  {
    proposalId: "prop_demo_1",
    kind: "lesson",
    title: "Verify timezone before scheduling",
    summary: "Always confirm UTC+7 offset when scheduling Thai calendar events.",
    status: "pending",
    evalDelta: 0.08,
    sourceRuns: ["task_01"],
  },
];

/** Self-learning settings and proposal review page. */
export default function LearningSettingsPage() {
  const [enabled, setEnabled] = useState(false);
  const [proposals, setProposals] = useState<readonly LearningProposalItem[]>(
    INITIAL_PROPOSALS,
  );

  const handleToggle = (nextEnabled: boolean) => {
    setEnabled(nextEnabled);
    if (!nextEnabled) {
      setProposals((prev) => prev.filter((p) => p.status !== "pending"));
    }
  };

  const handleApprove = (proposalId: string) => {
    setProposals((prev) =>
      prev.map((p) => (p.proposalId === proposalId ? { ...p, status: "approved" } : p)),
    );
  };

  const handleEdit = (proposalId: string, nextSummary: string) => {
    setProposals((prev) =>
      prev.map((p) =>
        p.proposalId === proposalId ? { ...p, summary: nextSummary, status: "edited" } : p,
      ),
    );
  };

  const handleReject = (proposalId: string) => {
    setProposals((prev) =>
      prev.map((p) => (p.proposalId === proposalId ? { ...p, status: "rejected" } : p)),
    );
  };

  const handleDelete = (proposalId: string) => {
    setProposals((prev) => prev.filter((p) => p.proposalId !== proposalId));
  };

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Self-Learning</h1>
        <p className="text-sm text-text-muted">
          Control whether verified runs may propose skills, playbooks, and lessons.
        </p>
      </div>

      <ConsentToggle enabled={enabled} onToggle={handleToggle} />

      <div className="space-y-4">
        {proposals.map((proposal) => (
          <ProposalCard
            key={proposal.proposalId}
            proposal={proposal}
            onApprove={handleApprove}
            onEdit={handleEdit}
            onReject={handleReject}
            onDelete={handleDelete}
          />
        ))}
      </div>
    </main>
  );
}
