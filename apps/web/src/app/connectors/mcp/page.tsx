/**
 * MCP Servers management page for adding https:// MCP endpoints and toggling tools.
 *
 * Purpose: Manage remote Model Context Protocol servers and their exposed tools.
 */

"use client";

import { ArrowLeft, Power, Server, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { McpServerForm } from "@/components/connectors/McpServerForm";
import { McpToolList } from "@/components/connectors/McpToolList";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { useConnectors, type CreateMcpServerInput } from "@/hooks/use-connectors";
import { useFeatureFlag } from "@/hooks/use-feature-flag";

/** MCP servers page gated behind the default-OFF `connectors` feature flag. */
export default function McpServersPage() {
  const enabled = useFeatureFlag("connectors");
  const { toast } = useToast();
  const {
    mcpServers,
    isLoading,
    error,
    createMcpServer,
    updateMcpServer,
    deleteMcpServer,
    toggleMcpTool,
  } = useConnectors({ enabled });

  const [busy, setBusy] = useState(false);

  if (!enabled) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center space-y-4">
        <Server className="mx-auto h-10 w-10 text-text-muted" aria-hidden="true" />
        <h1 className="text-xl font-semibold text-text">MCP Servers are not enabled</h1>
        <Link href="/" className="inline-block text-sm font-medium text-primary hover:underline">
          Back to home
        </Link>
      </div>
    );
  }

  const handleCreate = async (input: CreateMcpServerInput) => {
    setBusy(true);
    try {
      await createMcpServer(input);
      toast({ title: `Added MCP server ${input.name}`, variant: "success" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <div className="space-y-2">
        <Link
          href="/connectors"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-text-muted hover:text-text"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to connectors
        </Link>
        <h1 className="text-2xl font-semibold text-text">MCP Servers</h1>
        <p className="text-sm text-text-muted">
          Register HTTPS Model Context Protocol servers and control tool availability.
        </p>
      </div>

      <McpServerForm onSubmit={handleCreate} loading={busy} />

      {error && (
        <div role="alert" className="rounded-lg border border-danger/30 bg-danger/10 p-4 text-sm text-danger">
          {error.message}
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-border bg-surface p-8 text-center text-sm text-text-muted">
          Loading MCP servers...
        </div>
      ) : mcpServers.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-text-muted">
          No MCP servers configured yet.
        </div>
      ) : (
        <div className="space-y-4">
          {mcpServers.map((server) => (
            <section
              key={server.id}
              className="rounded-xl border border-border bg-surface p-5 shadow-panel space-y-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="text-base font-semibold text-text">{server.name}</h2>
                  <p className="truncate font-mono text-xs text-text-muted">{server.url}</p>
                </div>

                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant={server.enabled ? "secondary" : "primary"}
                    disabled={busy}
                    leftIcon={<Power className="h-3.5 w-3.5" />}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await updateMcpServer(server.id, { enabled: !server.enabled });
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    {server.enabled ? "Disable" : "Enable"}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={busy}
                    leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await deleteMcpServer(server.id);
                        toast({ title: `Removed ${server.name}`, variant: "success" });
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    Remove
                  </Button>
                </div>
              </div>

              <McpToolList
                serverId={server.id}
                tools={server.tools}
                disabled={busy || !server.enabled}
                onToggleTool={async (serverId, toolName, nextEnabled) => {
                  setBusy(true);
                  try {
                    await toggleMcpTool(serverId, toolName, nextEnabled);
                  } finally {
                    setBusy(false);
                  }
                }}
              />
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
