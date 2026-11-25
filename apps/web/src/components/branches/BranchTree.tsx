/**
 * Interactive branch tree displaying forked execution status, scores, and selection.
 */

"use client";

import { CheckCircle2, GitBranch } from "lucide-react";

import { Button } from "@/components/ui/Button";

export interface BranchNode {
  readonly branch_id: string;
  readonly parent_id?: string | null;
  readonly label: string;
  readonly state: string;
  readonly score: number;
  readonly spent_usd?: string | number;
}

export interface BranchTreeProps {
  readonly branches: readonly BranchNode[];
  readonly selectedBranchId?: string | null;
  readonly onSelectBranch: (branchId: string) => void;
}

/** Renders forked sandbox branches with state badges, scores, and selection controls. */
export function BranchTree({
  branches,
  selectedBranchId,
  onSelectBranch,
}: BranchTreeProps) {
  if (branches.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-4 text-xs text-text-muted">
        No branches forked yet.
      </div>
    );
  }

  return (
    <ul aria-label="Sandbox branch tree" className="space-y-2">
      {branches.map((branch) => {
        const isSelected =
          selectedBranchId === branch.branch_id || branch.state === "selected";
        const indentClass = branch.parent_id ? "ml-6" : "";
        return (
          <li
            key={branch.branch_id}
            className={`flex items-center justify-between gap-3 rounded-lg border border-border bg-surface p-3 ${indentClass}`}
          >
            <div className="flex items-center gap-2.5">
              <GitBranch className="h-4 w-4 text-text-muted" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-text">
                  {branch.label || branch.branch_id}
                </p>
                <p className="text-xs text-text-muted">
                  State: {branch.state} · Score: {(branch.score * 100).toFixed(0)}%
                </p>
              </div>
            </div>

            <Button
              size="sm"
              variant={isSelected ? "primary" : "ghost"}
              aria-pressed={isSelected}
              leftIcon={isSelected ? <CheckCircle2 className="h-3.5 w-3.5" /> : undefined}
              onClick={() => onSelectBranch(branch.branch_id)}
            >
              {isSelected ? "Selected" : "Select"}
            </Button>
          </li>
        );
      })}
    </ul>
  );
}
