/**
 * Profile vault secrets management page gated by the `privacy` feature flag.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Plus, Trash2 } from "lucide-react";
import { useId, useState, type FormEvent } from "react";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { apiClient } from "@/lib/api-client";

interface VaultEntry {
  readonly id: string;
  readonly label: string;
  readonly created_at: string;
}

/** Encrypted personal profile vault page for storing reusable credentials. */
export default function ProfileVaultPage() {
  const enabled = useFeatureFlag("privacy");
  const queryClient = useQueryClient();
  const [label, setLabel] = useState("");
  const [secret, setSecret] = useState("");
  const labelId = useId();
  const secretId = useId();

  const vaultQuery = useQuery({
    queryKey: ["profile-vault"],
    queryFn: () => apiClient.request<VaultEntry[]>("/v1/profile-vault"),
    enabled,
  });

  const addMutation = useMutation({
    mutationFn: (input: { label: string; value: string }) =>
      apiClient.request<VaultEntry>("/v1/profile-vault", { method: "POST", body: input }),
    onSuccess: () => {
      setLabel("");
      setSecret("");
      void queryClient.invalidateQueries({ queryKey: ["profile-vault"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<void>(`/v1/profile-vault/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["profile-vault"] });
    },
  });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10">
        <NotFoundState
          title="Profile vault unavailable"
          description="The profile vault feature is currently disabled."
        />
      </main>
    );
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!label.trim() || !secret.trim()) return;
    void addMutation.mutateAsync({ label: label.trim(), value: secret });
  };

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Profile Vault</h1>
        <p className="text-sm text-text-muted">
          Store personal credentials securely for authenticated agent workflows.
        </p>
      </div>

      {vaultQuery.error && (
        <ErrorBoundaryCard error={vaultQuery.error} onRetry={() => void vaultQuery.refetch()} />
      )}

      <form
        onSubmit={handleSubmit}
        className="grid gap-3 rounded-lg border border-border bg-surface p-5 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
      >
        <div>
          <label htmlFor={labelId} className="mb-1 block text-xs font-medium text-text">
            Label
          </label>
          <input
            id={labelId}
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder="GitHub PAT"
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text"
          />
        </div>
        <div>
          <label htmlFor={secretId} className="mb-1 block text-xs font-medium text-text">
            Secret value
          </label>
          <input
            id={secretId}
            type="password"
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
            placeholder="••••••••"
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text"
          />
        </div>
        <Button
          type="submit"
          loading={addMutation.isPending}
          leftIcon={<Plus className="h-4 w-4" />}
        >
          Add secret
        </Button>
      </form>

      <div className="divide-y divide-border rounded-lg border border-border bg-surface">
        {(vaultQuery.data ?? []).length === 0 ? (
          <p className="p-6 text-center text-sm text-text-muted">No vault entries stored.</p>
        ) : (
          (vaultQuery.data ?? []).map((entry) => (
            <div key={entry.id} className="flex items-center justify-between gap-4 p-4">
              <div className="flex items-center gap-2.5">
                <KeyRound className="h-4 w-4 text-text-muted" aria-hidden="true" />
                <div>
                  <div className="text-sm font-medium text-text">{entry.label}</div>
                  <div className="text-xs text-text-muted">
                    Added {new Date(entry.created_at).toLocaleDateString()}
                  </div>
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                onClick={() => void deleteMutation.mutateAsync(entry.id)}
              >
                Delete
              </Button>
            </div>
          ))
        )}
      </div>
    </main>
  );
}
