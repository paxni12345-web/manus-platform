/**
 * Filterable gallery grid of task templates.
 *
 * Purpose: Display category filter buttons and TemplateCard items with loading/empty states.
 */

"use client";

import { useMemo } from "react";

import { Button } from "@/components/ui/Button";
import type { TemplateSummary } from "@/hooks/use-templates";
import type { Locale } from "@/i18n/config";

import { TemplateCard } from "./TemplateCard";

export interface TemplateGalleryProps {
  readonly templates: readonly TemplateSummary[];
  readonly selectedCategory?: string;
  readonly onCategoryChange?: (category: string) => void;
  readonly isLoading?: boolean;
  readonly locale?: Locale;
}

/** Responsive template gallery with category filtering. */
export function TemplateGallery({
  templates,
  selectedCategory = "",
  onCategoryChange,
  isLoading = false,
  locale = "th",
}: TemplateGalleryProps) {
  const isTh = locale === "th";

  const categories = useMemo(() => {
    const set = new Set<string>();
    for (const item of templates) {
      if (item.category) set.add(item.category);
    }
    return Array.from(set);
  }, [templates]);

  const filtered = useMemo(
    () =>
      selectedCategory
        ? templates.filter((item) => item.category === selectedCategory)
        : templates,
    [templates, selectedCategory],
  );

  if (isLoading) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true">
        {[1, 2, 3].map((i) => (
          <div
            key={i}
            className="h-40 animate-pulse rounded-xl border border-border bg-surface-elevated"
          />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {onCategoryChange && categories.length > 0 && (
        <div className="flex flex-wrap gap-2">
          <Button
            variant={selectedCategory === "" ? "primary" : "outline"}
            size="sm"
            onClick={() => onCategoryChange("")}
          >
            {isTh ? "ทั้งหมด" : "All"}
          </Button>
          {categories.map((cat) => (
            <Button
              key={cat}
              variant={selectedCategory === cat ? "primary" : "outline"}
              size="sm"
              onClick={() => onCategoryChange(cat)}
            >
              {cat}
            </Button>
          ))}
        </div>
      )}

      {filtered.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border bg-surface p-8 text-center">
          <p className="text-sm text-text-muted">
            {isTh ? "ไม่พบเทมเพลต" : "No templates found."}
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((item) => (
            <TemplateCard key={item.id} template={item} locale={locale} />
          ))}
        </div>
      )}
    </div>
  );
}
