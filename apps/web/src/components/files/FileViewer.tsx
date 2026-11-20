/**
 * File preview dispatcher selecting Markdown, Code, PDF, Image, Text, or Binary download views.
 *
 * Purpose: Inspect FileRef MIME/extension via lib/file-icons.ts and mount the matching safe viewer.
 * Constraints: Zero `any`, validates image/PDF URLs via isSafeUrl, < 170 LOC.
 */

"use client";

import type { FileRef, SignedUrl } from "@agent/contracts";
import { clsx } from "clsx";
import { FileQuestion } from "lucide-react";

import { CodeViewer, type CodeHighlighter } from "@/components/files/CodeViewer";
import { DownloadButton } from "@/components/files/DownloadButton";
import { MarkdownViewer } from "@/components/files/MarkdownViewer";
import { PdfViewer } from "@/components/files/PdfViewer";
import { Skeleton } from "@/components/ui/Skeleton";
import type { Locale } from "@/i18n/config";
import { getFileIconInfo, type ViewerKind } from "@/lib/file-icons";
import { formatBytes } from "@/lib/format";
import { t } from "@/lib/i18n";
import { isSafeUrl } from "@/lib/markdown";
import { useUiStore } from "@/stores/ui-store";

export interface FileViewerProps {
  readonly file: FileRef | null;
  readonly content?: string | null;
  readonly contentUrl?: string | null;
  readonly isLoading?: boolean;
  readonly error?: string | null;
  readonly signedUrl?: SignedUrl | null;
  readonly fetchSignedUrl?: (fileId: string) => Promise<SignedUrl>;
  readonly onDownload?: (url: string, filename?: string) => void;
  readonly highlighter?: CodeHighlighter;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Resolve ViewerKind deterministically for a given FileRef via lib/file-icons.ts. */
export function resolveViewerKind(file: FileRef): ViewerKind {
  return getFileIconInfo(file.path, file.mime).viewerKind;
}

/** Dispatching preview panel for workspace files and deliverables with header metadata and download. */
export function FileViewer({
  file,
  content = null,
  contentUrl = null,
  isLoading = false,
  error = null,
  signedUrl = null,
  fetchSignedUrl,
  onDownload,
  highlighter,
  locale: localeProp,
  className,
}: FileViewerProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  if (!file) {
    return (
      <div
        className={clsx(
          "flex min-h-[240px] flex-col items-center justify-center gap-2 rounded-lg border border-border bg-surface p-6 text-center",
          className,
        )}
      >
        <FileQuestion className="h-8 w-8 text-text-muted" aria-hidden="true" />
        <p className="text-sm text-text-muted">{t("computer.files.previewEmpty", locale)}</p>
      </div>
    );
  }

  const info = getFileIconInfo(file.path, file.mime);
  const Icon = info.icon;
  const filename = file.path.split("/").pop() || file.path;
  const previewUrl = contentUrl ?? signedUrl?.url ?? null;
  const safeImageUrl = previewUrl && isSafeUrl(previewUrl) ? previewUrl : null;

  const renderBody = () => {
    if (isLoading) {
      return <Skeleton variant="text" lines={5} label={t("common.loading", locale)} />;
    }
    if (error) {
      return (
        <div role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-4 text-sm text-danger">
          {error}
        </div>
      );
    }

    switch (info.viewerKind) {
      case "markdown":
        return <MarkdownViewer content={content ?? ""} title={filename} locale={locale} />;
      case "code":
        return (
          <CodeViewer
            code={content ?? ""}
            filename={file.path}
            language={info.language}
            highlighter={highlighter}
            locale={locale}
          />
        );
      case "text":
        return <CodeViewer code={content ?? ""} filename={file.path} language="plaintext" locale={locale} />;
      case "pdf":
        return <PdfViewer url={previewUrl} title={filename} locale={locale} />;
      case "image":
        if (safeImageUrl) {
          return (
            <div className="flex justify-center rounded-lg border border-border bg-surface-elevated p-4">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={safeImageUrl}
                alt={filename}
                className="max-h-[480px] max-w-full rounded object-contain"
              />
            </div>
          );
        }
        return (
          <div className="rounded-lg border border-border bg-surface p-6 text-center text-sm text-text-muted">
            {t("computer.files.unsupportedBinary", locale)}
          </div>
        );
      case "binary":
        return (
          <div className="flex flex-col items-center justify-center gap-3 rounded-lg border border-border bg-surface p-8 text-center">
            <Icon className={clsx("h-8 w-8", info.colorClass)} aria-hidden="true" />
            <p className="text-sm text-text-muted">{t("computer.files.unsupportedBinary", locale)}</p>
          </div>
        );
    }
  };

  return (
    <section aria-label={filename} className={clsx("flex flex-col gap-3", className)}>
      <header className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-elevated px-3.5 py-2.5">
        <div className="flex min-w-0 items-center gap-2.5">
          <Icon className={clsx("h-4 w-4 shrink-0", info.colorClass)} aria-hidden="true" />
          <div className="min-w-0">
            <h2 className="truncate text-sm font-medium text-text">{filename}</h2>
            <p className="truncate font-mono text-xs text-text-muted">
              {file.path} · {formatBytes(file.size, locale)} · {file.mime}
            </p>
          </div>
        </div>
        <DownloadButton
          fileId={file.id}
          filename={filename}
          signedUrl={signedUrl}
          fetchSignedUrl={fetchSignedUrl}
          onDownload={onDownload}
          locale={locale}
        />
      </header>

      {renderBody()}
    </section>
  );
}
