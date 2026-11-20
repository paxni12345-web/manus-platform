/**
 * Artifact deliverable summary card displaying icon, path, description, size, MIME, and actions.
 *
 * Purpose: Present agent-produced deliverable files clearly in chat results and artifact lists.
 * Constraints: Zero `any`, localized Thai/English metadata formatting, < 110 LOC.
 */

"use client";

import type { FileRef, SignedUrl } from "@agent/contracts";
import { clsx } from "clsx";
import { Eye } from "lucide-react";

import { DownloadButton } from "@/components/files/DownloadButton";
import { Button } from "@/components/ui/Button";
import type { Locale } from "@/i18n/config";
import { getFileIconInfo } from "@/lib/file-icons";
import { formatBytes } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface DeliverableCardProps {
  readonly file: FileRef;
  readonly description?: string;
  readonly signedUrl?: SignedUrl | null;
  readonly fetchSignedUrl?: (fileId: string) => Promise<SignedUrl>;
  readonly onDownload?: (url: string, filename?: string) => void;
  readonly onPreview?: (file: FileRef) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Card summary for a single task deliverable with metadata badges, preview trigger, and download button. */
export function DeliverableCard({
  file,
  description,
  signedUrl = null,
  fetchSignedUrl,
  onDownload,
  onPreview,
  locale: localeProp,
  className,
}: DeliverableCardProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  const info = getFileIconInfo(file.path, file.mime);
  const Icon = info.icon;
  const filename = file.path.split("/").pop() || file.path;

  return (
    <article
      aria-label={filename}
      className={clsx(
        "flex flex-col gap-3 rounded-lg border border-border bg-surface p-3.5 shadow-sm sm:flex-row sm:items-center sm:justify-between",
        className,
      )}
    >
      <div className="flex min-w-0 items-start gap-3">
        <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-surface-elevated">
          <Icon className={clsx("h-4 w-4", info.colorClass)} aria-hidden="true" />
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="truncate text-sm font-medium text-text" title={file.path}>
            {filename}
          </h3>
          <p className="truncate font-mono text-xs text-text-muted" title={file.path}>
            {file.path}
          </p>
          {description && (
            <p className="mt-1 line-clamp-2 text-xs text-text-muted">{description}</p>
          )}
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-text-muted">
            <span className="rounded bg-surface-elevated px-1.5 py-0.5 font-mono">
              {formatBytes(file.size, locale)}
            </span>
            <span className="rounded bg-surface-elevated px-1.5 py-0.5 font-mono">
              {file.mime}
            </span>
          </div>
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-2">
        {onPreview && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            leftIcon={<Eye className="h-3.5 w-3.5" />}
            onClick={() => onPreview(file)}
          >
            {t("common.open", locale)}
          </Button>
        )}
        <DownloadButton
          fileId={file.id}
          filename={filename}
          signedUrl={signedUrl}
          fetchSignedUrl={fetchSignedUrl}
          onDownload={onDownload}
          locale={locale}
        />
      </div>
    </article>
  );
}
