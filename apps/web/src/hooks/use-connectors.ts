/**
 * Connectors and MCP servers management hook backed by TanStack Query and apiClient.request.
 *
 * Purpose: Fetch connector catalog & connected accounts, connect/disconnect/reauth accounts,
 * and perform MCP server CRUD plus tool enable/disable toggles.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export interface ConnectorCatalogItem {
  readonly id: string;
  readonly name: string;
  readonly provider: string;
  readonly description: string;
  readonly auth_type: "oauth2" | "api_key";
  readonly scopes?: readonly string[];
}

export interface ConnectedAccount {
  readonly id: string;
  readonly connector_id: string;
  readonly provider: string;
  readonly label: string;
  readonly status: "connected" | "expired" | "error";
  readonly connected_at: string;
}

export interface ConnectAccountInput {
  readonly connector_id: string;
  readonly label?: string;
  readonly credentials?: Readonly<Record<string, string>>;
}

export interface McpToolConfig {
  readonly name: string;
  readonly description?: string;
  readonly enabled: boolean;
}

export interface McpServer {
  readonly id: string;
  readonly name: string;
  readonly url: string;
  readonly enabled: boolean;
  readonly tools: readonly McpToolConfig[];
}

export interface CreateMcpServerInput {
  readonly name: string;
  readonly url: string;
  readonly headers?: Readonly<Record<string, string>>;
}

export interface UpdateMcpServerInput {
  readonly name?: string;
  readonly url?: string;
  readonly enabled?: boolean;
}

export interface UseConnectorsOptions {
  readonly enabled?: boolean;
}

const enc = encodeURIComponent;

/** Manage connector catalog, connected accounts, and MCP servers/tools. */
export function useConnectors(options: UseConnectorsOptions = {}) {
  const { enabled = true } = options;
  const queryClient = useQueryClient();

  const catalogQuery = useQuery({
    queryKey: ["connectors", "catalog"],
    queryFn: () => apiClient.request<ConnectorCatalogItem[]>("/v1/connectors/catalog"),
    enabled,
  });

  const accountsQuery = useQuery({
    queryKey: ["connectors", "accounts"],
    queryFn: () => apiClient.request<ConnectedAccount[]>("/v1/connectors/accounts"),
    enabled,
  });

  const mcpQuery = useQuery({
    queryKey: ["mcp", "servers"],
    queryFn: () => apiClient.request<McpServer[]>("/v1/mcp/servers"),
    enabled,
  });

  const invalidateAccounts = () =>
    queryClient.invalidateQueries({ queryKey: ["connectors", "accounts"] });
  const invalidateMcp = () =>
    queryClient.invalidateQueries({ queryKey: ["mcp", "servers"] });

  const connectMutation = useMutation({
    mutationFn: (input: ConnectAccountInput) =>
      apiClient.request<ConnectedAccount>("/v1/connectors/accounts", {
        method: "POST",
        body: input,
      }),
    onSuccess: invalidateAccounts,
  });

  const disconnectMutation = useMutation({
    mutationFn: (accountId: string) =>
      apiClient.request<void>(`/v1/connectors/accounts/${enc(accountId)}`, {
        method: "DELETE",
      }),
    onSuccess: invalidateAccounts,
  });

  const reauthMutation = useMutation({
    mutationFn: (accountId: string) =>
      apiClient.request<ConnectedAccount>(`/v1/connectors/accounts/${enc(accountId)}/reauth`, {
        method: "POST",
      }),
    onSuccess: invalidateAccounts,
  });

  const createMcpMutation = useMutation({
    mutationFn: (input: CreateMcpServerInput) =>
      apiClient.request<McpServer>("/v1/mcp/servers", {
        method: "POST",
        body: input,
      }),
    onSuccess: invalidateMcp,
  });

  const updateMcpMutation = useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateMcpServerInput }) =>
      apiClient.request<McpServer>(`/v1/mcp/servers/${enc(id)}`, {
        method: "PATCH",
        body: input,
      }),
    onSuccess: invalidateMcp,
  });

  const deleteMcpMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<void>(`/v1/mcp/servers/${enc(id)}`, { method: "DELETE" }),
    onSuccess: invalidateMcp,
  });

  const toggleMcpToolMutation = useMutation({
    mutationFn: ({
      serverId,
      toolName,
      enabled: toolEnabled,
    }: {
      serverId: string;
      toolName: string;
      enabled: boolean;
    }) =>
      apiClient.request<McpServer>(
        `/v1/mcp/servers/${enc(serverId)}/tools/${enc(toolName)}`,
        { method: "PATCH", body: { enabled: toolEnabled } },
      ),
    onSuccess: invalidateMcp,
  });

  return {
    catalog: catalogQuery.data ?? [],
    accounts: accountsQuery.data ?? [],
    mcpServers: mcpQuery.data ?? [],
    isLoading: catalogQuery.isLoading || accountsQuery.isLoading || mcpQuery.isLoading,
    error:
      ((catalogQuery.error ?? accountsQuery.error ?? mcpQuery.error) as
        | ApiClientError
        | Error
        | null) ?? null,
    connectAccount: (input: ConnectAccountInput) => connectMutation.mutateAsync(input),
    disconnectAccount: (accountId: string) => disconnectMutation.mutateAsync(accountId),
    reauthAccount: (accountId: string) => reauthMutation.mutateAsync(accountId),
    createMcpServer: (input: CreateMcpServerInput) => createMcpMutation.mutateAsync(input),
    updateMcpServer: (id: string, input: UpdateMcpServerInput) =>
      updateMcpMutation.mutateAsync({ id, input }),
    deleteMcpServer: (id: string) => deleteMcpMutation.mutateAsync(id),
    toggleMcpTool: (serverId: string, toolName: string, toolEnabled: boolean) =>
      toggleMcpToolMutation.mutateAsync({ serverId, toolName, enabled: toolEnabled }),
  };
}
