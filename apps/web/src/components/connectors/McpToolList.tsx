/**
 * List of tools exposed by an MCP server with per-tool enable/disable toggles.
 *
 * Purpose: Allow users to inspect and toggle individual MCP server tools safely.
 */

"use client";

import { Wrench } from "lucide-react";

import type { McpToolConfig } from "@/hooks/use-connectors";

export interface McpToolListProps {
  readonly serverId: string;
  readonly tools: readonly McpToolConfig[];
  readonly onToggleTool: (serverId: string, toolName: string, nextEnabled: boolean) => void;
  readonly disabled?: boolean;
}

/** Displays MCP tools with accessible switch controls to enable or disable each tool. */
export function McpToolList({
  serverId,
  tools,
  onToggleTool,
  disabled = false,
}: McpToolListProps) {
  if (tools.length === 0) {
    return <p className="text-sm text-text-muted">No tools reported by this server.</p>;
  }

  return (
    <ul aria-label="MCP tools" className="divide-y divide-border rounded-lg border border-border">
      {tools.map((tool) => (
        <li key={tool.name} className="flex items-center justify-between gap-4 px-3.5 py-2.5">
          <div className="flex min-w-0 items-start gap-2.5">
            <Wrench className="mt-0.5 h-4 w-4 shrink-0 text-text-muted" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-mono text-xs font-semibold text-text">{tool.name}</p>
              {tool.description && (
                <p className="text-xs text-text-muted">{tool.description}</p>
              )}
            </div>
          </div>

          <button
            type="button"
            role="switch"
            aria-checked={tool.enabled}
            aria-label={`Toggle ${tool.name}`}
            disabled={disabled}
            onClick={() => onToggleTool(serverId, tool.name, !tool.enabled)}
            className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border border-transparent transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:cursor-not-allowed disabled:opacity-50 ${
              tool.enabled ? "bg-primary" : "bg-border"
            }`}
          >
            <span
              className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
                tool.enabled ? "translate-x-4" : "translate-x-0.5"
              }`}
            />
          </button>
        </li>
      ))}
    </ul>
  );
}
