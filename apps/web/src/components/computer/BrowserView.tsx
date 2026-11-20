/**
 * Read-only live browser viewport displaying latest `browser_frame` screenshot and URL bar.
 *
 * Purpose: Show real-time browser screenshots without flicker or layout jumps when frames update.
 * Constraints: Zero `any`, read-only URL input, safe image URL normalization, < 130 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Globe, Lock } from "lucide-react";

import type { Locale } from "@/i18n/config";
import type { BrowserFrameEntry } from "@/lib/event-reducer";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface BrowserViewProps {
  readonly frame?: BrowserFrameEntry | null;
  readonly locale?: Locale;
  readonly className?: string;
}

function resolveImageSrc(imageRef: string): string {
  const trimmed = imageRef.trim();
  if (
    trimmed.startsWith("data:image/") ||
    trimmed.startsWith("https://") ||
    trimmed.startsWith("http://") ||
    trimmed.startsWith("/")
  ) {
    return trimmed;
  }
  return `/${trimmed}`;
}

/** Live browser viewport showing a read-only URL bar and stable flicker-free screenshot image. */
export function BrowserView({ frame: frameProp, locale: localeProp, className }: BrowserViewProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const storeFrame = useTaskStore((s) => s.execution.latestBrowserFrame);
  const locale = localeProp ?? storeLocale;
  const frame = frameProp !== undefined ? frameProp : storeFrame;

  return (
    <section
      aria-label={t("computer.tabs.browser", locale)}
      className={clsx("flex h-full flex-col overflow-hidden rounded-md border border-border bg-surface", className)}
    >
      <header className="flex items-center gap-2 border-b border-border bg-surface-elevated px-3 py-2">
        <Lock className="h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />
        <input
          type="url"
          readOnly
          aria-label={t("computer.browser.readOnlyUrl", locale)}
          value={frame?.url ?? ""}
          placeholder={t("computer.browser.readOnlyUrl", locale)}
          className="h-7 min-w-0 flex-1 rounded border border-border bg-bg px-2.5 font-mono text-xs text-text focus:outline-none focus:ring-2 focus:ring-accent"
        />
        {frame && (
          <span className="hidden max-w-[180px] truncate text-xs text-text-muted sm:inline" title={frame.title}>
            {frame.title}
          </span>
        )}
      </header>

      <div className="relative flex flex-1 items-center justify-center overflow-auto bg-zinc-950/90 p-2">
        {frame ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={resolveImageSrc(frame.imageRef)}
            alt={frame.title || frame.url || t("computer.tabs.browser", locale)}
            decoding="sync"
            className="max-h-full max-w-full rounded border border-border/50 object-contain shadow-sm"
          />
        ) : (
          <div className="flex flex-col items-center gap-2 p-6 text-center text-xs text-text-muted">
            <Globe className="h-6 w-6 opacity-60" aria-hidden="true" />
            <span>{t("computer.browser.empty", locale)}</span>
          </div>
        )}
      </div>
    </section>
  );
}
