/**
 * Knowledge document ingestion status list showing chunk counts, errors, and delete actions.
 *
 * Purpose: Display pending, processing, ready, and failed knowledge documents.
 */

"use client";

import { AlertCircle, CheckCircle2, Clock, Loader2, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/Button";
import type { KnowledgeDoc, KnowledgeIngestStatus } from "@/hooks/use-knowledge";
import type { Locale } from "@/i18n/config";

export interface IngestionStatusProps {
  readonly docs: readonly KnowledgeDoc[];
  readonly onDelete?: (docId: string) => Promise<void> | void;
  readonly isLoading?: boolean;
  readonly locale?: Locale;
}

const STATUS_STYLES: Readonly<Record<KnowledgeIngestStatus, string>> = {
  pending: "bg-surface-elevated text-text-muted",
  processing: "bg-primary/10 text-primary",
  ready: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
  failed: "bg-danger/10 text-danger",
};

function StatusIcon({ status }: { readonly status: KnowledgeIngestStatus }) {
  if (status === "ready") return <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />;
  if (status === "failed") return <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />;
  if (status === "processing") return <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />;
  return <Clock className="h-3.5 w-3.5" aria-hidden="true" />;
}

/** Renders uploaded knowledge documents and their current ingestion status. */
export function IngestionStatus({
  docs,
  onDelete,
  isLoading = false,
  locale = "th",
}: IngestionStatusProps) {
  const isTh = locale === "th";

  if (isLoading) {
    return (
      <div className="space-y-3" aria-busy="true">
        {[1, 2].map((i) => (
          <div
            key={i}
            className="h-16 animate-pulse rounded-lg border border-border bg-surface-elevated"
          />
        ))}
      </div>
    );
  }

  if (docs.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border bg-surface p-8 text-center">
        <p className="text-sm text-text-muted">
          {isTh ? "ยังไม่มีเอกสารในคลังความรู้" : "No knowledge documents uploaded yet."}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {docs.map((doc) => (
        <div
          key={doc.id}
          data-testid={`knowledge-doc-${doc.id}`}
          className="flex flex-col justify-between gap-3 rounded-lg border border-border bg-surface p-4 sm:flex-row sm:items-center"
        >
          <div className="min-w-0 flex-1 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="truncate text-sm font-medium text-text">{doc.title}</span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[doc.status]}`}
              >
                <StatusIcon status={doc.status} />
                {doc.status}
              </span>
            </div>
            <p className="text-xs text-text-muted">
              {doc.filename} · {(doc.size_bytes / 1024).toFixed(1)} KB · {doc.chunk_count}{" "}
              {isTh ? "ส่วน" : "chunks"}
            </p>
            {doc.status === "failed" && doc.error_message && (
              <p role="alert" className="text-xs text-danger">
                {doc.error_message}
              </p>
            )}
          </div>

          {onDelete && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => void onDelete(doc.id)}
              leftIcon={<Trash2 className="h-3.5 w-3.5 text-danger" />}
              aria-label={isTh ? `ลบ ${doc.title}` : `Delete ${doc.title}`}
            >
              {isTh ? "ลบ" : "Delete"}
            </Button>
          )}
        </div>
      ))}
    </div>
  );
}
