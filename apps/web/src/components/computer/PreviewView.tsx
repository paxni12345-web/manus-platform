/**
 * Strictly sandboxed web preview panel rendering exposed sandbox service ports safely inside an iframe.
 *
 * Purpose: Display preview URL from `expose_port` inside a restricted iframe (`sandbox="allow-scripts allow-forms"`).
 * Constraints: Zero `any`, never allow `allow-same-origin` or javascript:/data: URLs, < 150 LOC.
 */

"use client";

import { clsx } from "clsx";
import { ExternalLink, Globe, RefreshCw, ShieldAlert } from "lucide-react";
import { useMemo, useState } from "react";

import type { Locale } from "@/i18n/config";
import type { ToolCallEntry } from "@/lib/event-reducer";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

const URL_MATCH_RE = /https?:\/\/[^\s"'<>]+/;

export const STRICT_IFRAME_SANDBOX = "allow-scripts allow-forms";

export interface PreviewViewProps {
  readonly previewUrl?: string | null;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Validate that a preview URL uses strict http/https transport before assigning iframe src. */
export function normalizeSafePreviewUrl(rawUrl: string | null | undefined): string | null {
  if (!rawUrl) return null;
  const trimmed = rawUrl.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

/** Extract the latest safe http/https URL emitted by completed `expose_port` tool calls. */
export function extractExposedPreviewUrl(toolCalls: readonly ToolCallEntry[]): string | null {
  for (let idx = toolCalls.length - 1; idx >= 0; idx -= 1) {
    const call = toolCalls[idx];
    if (!call || call.tool !== "expose_port" || call.status !== "ok") continue;

    if (call.outputPreview) {
      try {
        const parsed = JSON.parse(call.outputPreview) as Record<string, unknown>;
        const jsonCandidate = typeof parsed.url === "string"
          ? parsed.url
          : typeof parsed.preview_url === "string"
            ? parsed.preview_url
            : null;
        const safeJson = normalizeSafePreviewUrl(jsonCandidate);
        if (safeJson) return safeJson;
      } catch {
        const match = URL_MATCH_RE.exec(call.outputPreview);
        const safeMatch = normalizeSafePreviewUrl(match?.[0]);
        if (safeMatch) return safeMatch;
      }
    }

    const argCandidate = typeof call.argsPreview.url === "string" ? call.argsPreview.url : null;
    const safeArg = normalizeSafePreviewUrl(argCandidate);
    if (safeArg) return safeArg;
  }
  return null;
}

/** Sandboxed live preview viewport with security notice, reload button, and external link. */
export function PreviewView({ previewUrl: previewUrlProp, locale: localeProp, className }: PreviewViewProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const toolCalls = useTaskStore((s) => s.execution.toolCalls);
  const locale = localeProp ?? storeLocale;
  const [reloadKey, setReloadKey] = useState(0);

  const safeUrl = useMemo(() => {
    if (previewUrlProp !== undefined) return normalizeSafePreviewUrl(previewUrlProp);
    return extractExposedPreviewUrl(toolCalls);
  }, [previewUrlProp, toolCalls]);

  return (
    <section
      aria-label={t("computer.tabs.preview", locale)}
      className={clsx("flex h-full flex-col overflow-hidden rounded-md border border-border bg-surface", className)}
    >
      <header className="flex items-center justify-between gap-2 border-b border-border bg-surface-elevated px-3 py-2 text-xs">
        <span className="min-w-0 flex-1 truncate font-mono text-text-muted">
          {safeUrl ?? t("computer.tabs.preview", locale)}
        </span>
        {safeUrl && (
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => setReloadKey((k) => k + 1)}
              aria-label={t("common.retry", locale)}
              title={t("common.retry", locale)}
              className="inline-flex h-7 w-7 items-center justify-center rounded border border-border text-text-muted hover:bg-bg hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
            <a
              href={safeUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-7 items-center gap-1 rounded border border-border px-2 text-[11px] font-medium text-text hover:bg-bg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
              <span>{t("computer.preview.openExternal", locale)}</span>
            </a>
          </div>
        )}
      </header>

      <div className="flex items-center gap-2 border-b border-warning/30 bg-warning/10 px-3 py-1.5 text-[11px] text-warning">
        <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{t("computer.preview.sandboxNotice", locale)}</span>
      </div>

      {safeUrl ? (
        <iframe
          key={`${safeUrl}-${reloadKey}`}
          src={safeUrl}
          title={t("computer.tabs.preview", locale)}
          sandbox={STRICT_IFRAME_SANDBOX}
          referrerPolicy="no-referrer"
          className="flex-1 border-0 bg-white"
        />
      ) : (
        <div className="flex flex-1 flex-col items-center justify-center gap-2 p-6 text-center text-xs text-text-muted">
          <Globe className="h-6 w-6 opacity-60" aria-hidden="true" />
          <span>{t("computer.preview.empty", locale)}</span>
        </div>
      )}
    </section>
  );
}
