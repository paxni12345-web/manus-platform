/**
 * XSS-safe Markdown document viewer utilizing DOMPurify sanitization from lib/markdown.ts.
 *
 * Purpose: Render Markdown files (reports, notes, READMEs) with hardened external links and clean typography.
 * Security invariant: Never injects unsanitized HTML; strips scripts, event handlers, and unsafe protocols.
 */

"use client";

import { clsx } from "clsx";
import { useMemo } from "react";

import type { Locale } from "@/i18n/config";
import { renderMarkdown } from "@/lib/markdown";
import { useUiStore } from "@/stores/ui-store";

export interface MarkdownViewerProps {
  readonly content: string;
  readonly title?: string;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Sanitized Markdown preview component safe against untrusted file/web XSS payloads. */
export function MarkdownViewer({
  content,
  title,
  locale: localeProp,
  className,
}: MarkdownViewerProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  const sanitizedHtml = useMemo(() => renderMarkdown(content), [content]);

  if (!content.trim()) {
    return (
      <div
        className={clsx(
          "rounded-lg border border-border bg-surface p-6 text-center text-sm text-text-muted",
          className,
        )}
      >
        {locale === "en" ? "Empty Markdown document" : "ไฟล์ Markdown ว่างเปล่า"}
      </div>
    );
  }

  return (
    <article
      aria-label={title ?? "Markdown document"}
      className={clsx(
        "rounded-lg border border-border bg-surface p-5 text-sm leading-relaxed text-text",
        "[&_h1]:mb-3 [&_h1]:text-xl [&_h1]:font-semibold",
        "[&_h2]:mb-2 [&_h2]:mt-5 [&_h2]:text-lg [&_h2]:font-semibold",
        "[&_h3]:mb-2 [&_h3]:mt-4 [&_h3]:text-base [&_h3]:font-semibold",
        "[&_p]:mb-3 [&_ul]:mb-3 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:mb-3 [&_ol]:list-decimal [&_ol]:pl-5",
        "[&_code]:rounded [&_code]:bg-surface-elevated [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:font-mono [&_code]:text-xs",
        "[&_pre]:mb-3 [&_pre]:overflow-x-auto [&_pre]:rounded-md [&_pre]:bg-surface-elevated [&_pre]:p-3",
        "[&_pre_code]:bg-transparent [&_pre_code]:p-0",
        "[&_blockquote]:mb-3 [&_blockquote]:border-l-2 [&_blockquote]:border-primary [&_blockquote]:pl-3 [&_blockquote]:text-text-muted",
        "[&_table]:mb-3 [&_table]:w-full [&_table]:border-collapse [&_th]:border [&_th]:border-border [&_th]:bg-surface-elevated [&_th]:px-2.5 [&_th]:py-1.5 [&_th]:text-left [&_td]:border [&_td]:border-border [&_td]:px-2.5 [&_td]:py-1.5",
        "[&_a]:text-primary [&_a]:underline [&_a]:underline-offset-2",
        className,
      )}
    >
      <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />
    </article>
  );
}
