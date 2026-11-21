/**
 * Error boundary fallback card displaying normalized error message and request_id for support.
 *
 * Purpose: Surface actionable error details including server request_id and retry trigger.
 */

"use client";

import { AlertOctagon, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { isApiClientError } from "@/lib/api-client";

export interface ErrorBoundaryCardProps {
  readonly title?: string;
  readonly message?: string;
  readonly request_id?: string | null;
  readonly requestId?: string | null;
  readonly error?: unknown;
  readonly onRetry?: () => void;
}

function resolveRequestId(
  request_id?: string | null,
  requestId?: string | null,
  error?: unknown,
): string | null {
  if (request_id) return request_id;
  if (requestId) return requestId;
  if (isApiClientError(error) && error.requestId) return error.requestId;
  if (typeof error === "object" && error !== null) {
    const candidate = error as { request_id?: unknown; requestId?: unknown };
    if (typeof candidate.request_id === "string" && candidate.request_id) {
      return candidate.request_id;
    }
    if (typeof candidate.requestId === "string" && candidate.requestId) {
      return candidate.requestId;
    }
  }
  return null;
}

/** Accessible error card surfacing message, optional request_id, and retry button. */
export function ErrorBoundaryCard({
  title = "Something went wrong",
  message,
  request_id,
  requestId,
  error,
  onRetry,
}: ErrorBoundaryCardProps) {
  const resolvedMessage =
    message ??
    (error instanceof Error ? error.message : "An unexpected error occurred. Please try again.");
  const resolvedRequestId = resolveRequestId(request_id, requestId, error);

  return (
    <div
      role="alert"
      className="rounded-xl border border-danger/40 bg-surface p-6 shadow-sm"
    >
      <div className="flex items-start gap-3">
        <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden="true" />
        <div className="min-w-0 flex-1 space-y-2">
          <h2 className="text-base font-semibold text-text">{title}</h2>
          <p className="text-sm text-text-muted">{resolvedMessage}</p>
          {resolvedRequestId && (
            <p className="text-xs text-text-muted">
              request_id:{" "}
              <code
                data-testid="error-request-id"
                className="rounded bg-surface-elevated px-1.5 py-0.5 font-mono text-text"
              >
                {resolvedRequestId}
              </code>
            </p>
          )}
          {onRetry && (
            <div className="pt-2">
              <Button
                variant="outline"
                size="sm"
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
                onClick={onRetry}
              >
                Try again
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
