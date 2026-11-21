/**
 * Card displaying a task template summary with category, mode badge, and detail link.
 *
 * Purpose: Render an individual template item inside TemplateGallery.
 */

"use client";

import Link from "next/link";

import type { TemplateSummary } from "@/hooks/use-templates";
import type { Locale } from "@/i18n/config";

export interface TemplateCardProps {
  readonly template: TemplateSummary;
  readonly locale?: Locale;
}

/** Clickable card linking to a template's variable instantiation page. */
export function TemplateCard({ template, locale = "th" }: TemplateCardProps) {
  const isTh = locale === "th";

  return (
    <Link
      href={`/templates/${template.id}`}
      data-testid={`template-card-${template.id}`}
      className="flex flex-col justify-between gap-3 rounded-xl border border-border bg-surface p-5 transition-colors hover:border-primary/60 hover:bg-surface-elevated/40"
    >
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="rounded-full bg-surface-elevated px-2.5 py-0.5 text-xs font-medium text-text-muted">
            {template.category}
          </span>
          <span className="rounded-full bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
            {template.mode}
          </span>
        </div>
        <h3 className="text-base font-semibold text-text">{template.title}</h3>
        <p className="line-clamp-2 text-sm text-text-muted">{template.description}</p>
      </div>
      <span className="text-xs font-medium text-primary">
        {isTh ? "ใช้เทมเพลตนี้ →" : "Use template →"}
      </span>
    </Link>
  );
}
