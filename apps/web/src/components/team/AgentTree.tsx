/**
 * Hierarchical agent execution tree showing status, cost, and node details.
 */

"use client";

import { Bot, ChevronRight } from "lucide-react";

export type AgentRunStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export interface AgentTreeNode {
  readonly id: string;
  readonly parentId: string | null;
  readonly role: string;
  readonly state: AgentRunStatus;
  readonly costUsd: string;
  readonly startedAt?: string | null;
  readonly endedAt?: string | null;
}

export interface AgentTreeProps {
  readonly nodes: readonly AgentTreeNode[];
  readonly selectedAgentId?: string | null;
  readonly onSelectAgent?: (node: AgentTreeNode) => void;
}

const STATE_BADGE: Record<AgentRunStatus, string> = {
  pending: "bg-surface-muted text-text-muted",
  running: "bg-blue-500/10 text-blue-500",
  completed: "bg-emerald-500/10 text-emerald-500",
  failed: "bg-red-500/10 text-red-500",
  cancelled: "bg-amber-500/10 text-amber-500",
};

function TreeBranch({
  node,
  childrenByParent,
  depth,
  selectedAgentId,
  onSelectAgent,
}: {
  readonly node: AgentTreeNode;
  readonly childrenByParent: ReadonlyMap<string | null, readonly AgentTreeNode[]>;
  readonly depth: number;
  readonly selectedAgentId?: string | null;
  readonly onSelectAgent?: (node: AgentTreeNode) => void;
}) {
  const children = childrenByParent.get(node.id) ?? [];
  const isSelected = selectedAgentId === node.id;

  return (
    <li className="space-y-1.5" style={{ paddingLeft: depth > 0 ? 16 : 0 }}>
      <button
        type="button"
        onClick={() => onSelectAgent?.(node)}
        aria-pressed={isSelected}
        className={`flex w-full items-center justify-between rounded-md border px-3 py-2 text-left transition ${
          isSelected
            ? "border-primary bg-primary/5"
            : "border-border bg-surface hover:bg-surface-muted"
        }`}
      >
        <span className="flex items-center gap-2">
          {depth > 0 && (
            <ChevronRight className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
          )}
          <Bot className="h-4 w-4 text-text-muted" aria-hidden="true" />
          <span className="text-sm font-medium text-text">{node.role}</span>
          <span className="text-xs text-text-muted">{node.id}</span>
        </span>
        <span className="flex items-center gap-2">
          <span className="font-mono text-xs text-text-muted">${node.costUsd}</span>
          <span
            className={`rounded-full px-2 py-0.5 text-xs font-medium ${STATE_BADGE[node.state]}`}
          >
            {node.state}
          </span>
        </span>
      </button>

      {children.length > 0 && (
        <ul className="space-y-1.5 border-l border-border pl-2">
          {children.map((child) => (
            <TreeBranch
              key={child.id}
              node={child}
              childrenByParent={childrenByParent}
              depth={depth + 1}
              selectedAgentId={selectedAgentId}
              onSelectAgent={onSelectAgent}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

/** Displays a multi-agent execution tree with per-node status and cost. */
export function AgentTree({
  nodes,
  selectedAgentId,
  onSelectAgent,
}: AgentTreeProps) {
  const nodeIds = new Set(nodes.map((n) => n.id));
  const childrenByParent = new Map<string | null, AgentTreeNode[]>();

  for (const node of nodes) {
    const parentKey =
      node.parentId && nodeIds.has(node.parentId) ? node.parentId : null;
    const list = childrenByParent.get(parentKey) ?? [];
    list.push(node);
    childrenByParent.set(parentKey, list);
  }

  const roots = childrenByParent.get(null) ?? [];
  const selectedNode = nodes.find((n) => n.id === selectedAgentId) ?? null;

  return (
    <section aria-label="Agent execution tree" className="space-y-3">
      {roots.length === 0 ? (
        <p className="text-sm text-text-muted">No agent runs recorded.</p>
      ) : (
        <ul className="space-y-2">
          {roots.map((root) => (
            <TreeBranch
              key={root.id}
              node={root}
              childrenByParent={childrenByParent}
              depth={0}
              selectedAgentId={selectedAgentId}
              onSelectAgent={onSelectAgent}
            />
          ))}
        </ul>
      )}

      {selectedNode && (
        <div
          aria-label="Selected agent details"
          className="rounded-md border border-border bg-surface-muted p-3 text-xs text-text"
        >
          <p className="font-semibold">
            {selectedNode.role} ({selectedNode.id})
          </p>
          <p className="text-text-muted">
            Status: {selectedNode.state} · Cost: ${selectedNode.costUsd}
          </p>
        </div>
      )}
    </section>
  );
}
