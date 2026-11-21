/**
 * Form for registering a new remote MCP server with strict https:// URL validation.
 *
 * Purpose: Enforce secure https:// endpoints and clean validation feedback when adding MCP servers.
 */

"use client";

import { Plus } from "lucide-react";
import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import type { CreateMcpServerInput } from "@/hooks/use-connectors";

export interface McpServerFormProps {
  readonly onSubmit: (input: CreateMcpServerInput) => Promise<void> | void;
  readonly loading?: boolean;
}

/** Validate that a URL string is a well-formed https:// URL. */
export function validateHttpsUrl(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed) {
    return "Server URL is required.";
  }
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "https:") {
      return "MCP server URL must use https://.";
    }
    if (!parsed.hostname) {
      return "MCP server URL must include a valid hostname.";
    }
    return null;
  } catch {
    return "Enter a valid https:// URL.";
  }
}

/** Form component to add an MCP server with https:// validation. */
export function McpServerForm({ onSubmit, loading = false }: McpServerFormProps) {
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);

  const nameId = useId();
  const urlId = useId();

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmedName = name.trim();
    if (!trimmedName) {
      setError("Server name is required.");
      return;
    }
    const urlError = validateHttpsUrl(url);
    if (urlError) {
      setError(urlError);
      return;
    }

    setError(null);
    try {
      await onSubmit({ name: trimmedName, url: url.trim() });
      setName("");
      setUrl("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add MCP server.");
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="rounded-xl border border-border bg-surface p-5 shadow-panel space-y-4"
    >
      <h2 className="text-base font-semibold text-text">Add MCP Server</h2>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <label htmlFor={nameId} className="block text-sm font-medium text-text">
            Server name
          </label>
          <input
            id={nameId}
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Internal Docs MCP"
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={urlId} className="block text-sm font-medium text-text">
            Server URL (https://)
          </label>
          <input
            id={urlId}
            type="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://mcp.example.com/sse"
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          />
        </div>
      </div>

      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}

      <div className="flex justify-end">
        <Button type="submit" loading={loading} leftIcon={<Plus className="h-4 w-4" />}>
          Add Server
        </Button>
      </div>
    </form>
  );
}
