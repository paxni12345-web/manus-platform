/**
 * Outbound webhook subscriptions settings page gated by the `webhooks` feature flag.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, Webhook } from "lucide-react";
import { useId, useState, type FormEvent } from "react";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { apiClient } from "@/lib/api-client";

interface WebhookEndpoint {
  readonly id: string;
  readonly url: string;
  readonly events: readonly string[];
  readonly active: boolean;
}

/** Webhook endpoints management page. */
export default function WebhooksSettingsPage() {
  const enabled = useFeatureFlag("webhooks");
  const queryClient = useQueryClient();
  const [url, setUrl] = useState("");
  const urlId = useId();

  const webhooksQuery = useQuery({
    queryKey: ["webhooks"],
    queryFn: () => apiClient.request<WebhookEndpoint[]>("/v1/webhooks"),
    enabled,
  });

  const createMutation = useMutation({
    mutationFn: (endpointUrl: string) =>
      apiClient.request<WebhookEndpoint>("/v1/webhooks", {
        method: "POST",
        body: { url: endpointUrl, events: ["task.completed", "task.failed"] },
      }),
    onSuccess: () => {
      setUrl("");
      void queryClient.invalidateQueries({ queryKey: ["webhooks"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<void>(`/v1/webhooks/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["webhooks"] });
    },
  });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10">
        <NotFoundState
          title="Webhooks unavailable"
          description="Outbound webhooks are currently disabled."
        />
      </main>
    );
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!url.trim()) return;
    void createMutation.mutateAsync(url.trim());
  };

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Webhooks</h1>
        <p className="text-sm text-text-muted">
          Receive signed HTTP callbacks when agent tasks complete or fail.
        </p>
      </div>

      {webhooksQuery.error && (
        <ErrorBoundaryCard
          error={webhooksQuery.error}
          onRetry={() => void webhooksQuery.refetch()}
        />
      )}

      <form
        onSubmit={handleSubmit}
        className="flex flex-wrap items-end gap-3 rounded-lg border border-border bg-surface p-5"
      >
        <div className="min-w-60 flex-1">
          <label htmlFor={urlId} className="mb-1 block text-xs font-medium text-text">
            Endpoint URL
          </label>
          <input
            id={urlId}
            type="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://example.com/webhooks/manus"
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text"
          />
        </div>
        <Button
          type="submit"
          loading={createMutation.isPending}
          leftIcon={<Plus className="h-4 w-4" />}
        >
          Add endpoint
        </Button>
      </form>

      <div className="divide-y divide-border rounded-lg border border-border bg-surface">
        {(webhooksQuery.data ?? []).length === 0 ? (
          <p className="p-6 text-center text-sm text-text-muted">No webhook endpoints configured.</p>
        ) : (
          (webhooksQuery.data ?? []).map((hook) => (
            <div key={hook.id} className="flex items-center justify-between gap-4 p-4">
              <div className="flex items-center gap-2.5 min-w-0">
                <Webhook className="h-4 w-4 shrink-0 text-text-muted" aria-hidden="true" />
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium text-text">{hook.url}</div>
                  <div className="text-xs text-text-muted">{hook.events.join(", ")}</div>
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                onClick={() => void deleteMutation.mutateAsync(hook.id)}
              >
                Remove
              </Button>
            </div>
          ))
        )}
      </div>
    </main>
  );
}
