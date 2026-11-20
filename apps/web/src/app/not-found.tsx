/**
 * Localized 404 Not Found boundary page for unknown routes or missing resources.
 *
 * Purpose: Render accessible error guidance with navigation links back to Home and Tasks.
 * Constraints: Zero `any`, localized Thai/English labels, < 70 LOC.
 */

"use client";

import { FileQuestion, Home, ListTodo } from "lucide-react";
import Link from "next/link";

import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

/** Accessible localized 404 Not Found view. */
export default function NotFoundPage() {
  const locale = useUiStore((state) => state.locale);

  return (
    <section
      aria-labelledby="not-found-heading"
      className="mx-auto flex min-h-[70vh] max-w-lg flex-col items-center justify-center px-6 py-16 text-center"
    >
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-border bg-surface text-text-muted">
        <FileQuestion className="h-7 w-7" aria-hidden="true" />
      </div>

      <p className="font-mono text-xs font-semibold uppercase tracking-widest text-text-muted">
        404
      </p>

      <h1 id="not-found-heading" className="mt-2 text-2xl font-semibold text-text">
        {t("task.errors.notFound", locale)}
      </h1>

      <p className="mt-2 text-sm text-text-muted">
        {t("errors.NOT_FOUND_TASK", locale)}
      </p>

      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <Link
          href="/"
          className="inline-flex h-9 items-center gap-2 rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground shadow-sm transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <Home className="h-4 w-4" aria-hidden="true" />
          <span>{t("nav.home", locale)}</span>
        </Link>

        <Link
          href="/tasks"
          className="inline-flex h-9 items-center gap-2 rounded-md border border-border bg-surface px-4 text-sm font-medium text-text transition-colors hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <ListTodo className="h-4 w-4" aria-hidden="true" />
          <span>{t("nav.tasks", locale)}</span>
        </Link>
      </div>
    </section>
  );
}
