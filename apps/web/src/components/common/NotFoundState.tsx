/**
 * Reusable 404 / missing-resource state card with navigation link.
 *
 * Purpose: Provide a consistent, accessible not-found experience across gated or dynamic pages.
 */

"use client";

import { ArrowLeft, FileQuestion } from "lucide-react";
import Link from "next/link";

export interface NotFoundStateProps {
  readonly title?: string;
  readonly description?: string;
  readonly backHref?: string;
  readonly backLabel?: string;
}

/** Accessible empty/not-found state card with a return link. */
export function NotFoundState({
  title = "Page not found",
  description = "The page or feature you requested is unavailable or does not exist.",
  backHref = "/",
  backLabel = "Back to home",
}: NotFoundStateProps) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center rounded-xl border border-border bg-surface p-8 text-center shadow-sm">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-surface-elevated text-text-muted">
        <FileQuestion className="h-6 w-6" aria-hidden="true" />
      </div>
      <h1 className="text-lg font-semibold text-text">{title}</h1>
      <p className="mt-2 text-sm text-text-muted">{description}</p>
      <Link
        href={backHref}
        className="mt-6 inline-flex h-9 items-center gap-2 rounded-md border border-border bg-surface-elevated px-4 text-sm font-medium text-text transition-colors hover:bg-border/60"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        {backLabel}
      </Link>
    </div>
  );
}
