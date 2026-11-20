/**
 * Lazy-loaded PDF viewer deferring embedded iframe mount until visible or explicitly opened.
 *
 * Purpose: Preview PDF deliverables in-page without eager iframe overhead or unsafe URL schemes.
 * Constraints: Zero `any`, validates URL via isSafeUrl, accessible open/fallback controls, < 130 LOC.
 */

"use client";

import { clsx } from "clsx";
import { ExternalLink, FileText } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { isSafeUrl } from "@/lib/markdown";
import { useUiStore } from "@/stores/ui-store";

export interface PdfViewerProps {
  readonly url: string | null | undefined;
  readonly title?: string;
  readonly lazyLoad?: boolean;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Lazy PDF iframe preview using IntersectionObserver with manual open trigger and safe link fallback. */
export function PdfViewer({
  url,
  title = "PDF document",
  lazyLoad = true,
  locale: localeProp,
  className,
}: PdfViewerProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  const containerRef = useRef<HTMLDivElement>(null);
  const [activated, setActivated] = useState(!lazyLoad);
  const [iframeLoaded, setIframeLoaded] = useState(false);

  const safeUrl = url && isSafeUrl(url) ? url : null;

  useEffect(() => {
    setActivated(!lazyLoad);
    setIframeLoaded(false);
  }, [lazyLoad, safeUrl]);

  useEffect(() => {
    if (!lazyLoad || activated || !safeUrl) return;
    const node = containerRef.current;
    if (!node || typeof IntersectionObserver === "undefined") return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setActivated(true);
          observer.disconnect();
        }
      },
      { rootMargin: "120px" },
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, [activated, lazyLoad, safeUrl]);

  if (!safeUrl) {
    return (
      <div
        className={clsx(
          "flex flex-col items-center justify-center gap-2 rounded-lg border border-border bg-surface p-8 text-center",
          className,
        )}
      >
        <FileText className="h-8 w-8 text-text-muted" aria-hidden="true" />
        <p className="text-sm text-text-muted">
          {locale === "en" ? "PDF preview URL unavailable" : "ยังไม่มีลิงก์สำหรับแสดงตัวอย่าง PDF"}
        </p>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className={clsx("overflow-hidden rounded-lg border border-border bg-surface", className)}
    >
      <div className="flex items-center justify-between border-b border-border bg-surface-elevated px-3 py-2">
        <div className="flex min-w-0 items-center gap-2">
          <FileText className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span className="truncate text-xs font-medium text-text">{title}</span>
        </div>
        <a
          href={safeUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
        >
          <span>{t("computer.preview.openExternal", locale)}</span>
          <ExternalLink className="h-3 w-3" aria-hidden="true" />
        </a>
      </div>

      {!activated ? (
        <div className="flex flex-col items-center justify-center gap-3 p-8 text-center">
          <p className="text-sm text-text-muted">
            {locale === "en" ? "PDF preview deferred until viewed" : "รอโหลดตัวอย่าง PDF เมื่อเปิดดู"}
          </p>
          <Button type="button" variant="outline" size="sm" onClick={() => setActivated(true)}>
            {t("common.open", locale)}
          </Button>
        </div>
      ) : (
        <div className="relative min-h-[420px] w-full bg-bg">
          {!iframeLoaded && (
            <div className="absolute inset-0 p-4">
              <Skeleton
                height="100%"
                label={t("common.loading", locale)}
              />
            </div>
          )}
          <iframe
            title={title}
            src={safeUrl}
            loading="lazy"
            onLoad={() => setIframeLoaded(true)}
            className="h-[480px] w-full border-0"
          />
        </div>
      )}
    </div>
  );
}
