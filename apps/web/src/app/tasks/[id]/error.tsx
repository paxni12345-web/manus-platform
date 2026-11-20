/**
 * Client error boundary recovery screen for task workspace route (`/tasks/[id]`).
 *
 * Purpose: Surface task loading/runtime errors cleanly with localized Retry and Tasks links.
 * Constraints: Zero `any`, Thai/English i18n, < 65 LOC.
 */

"use client";

import { AlertTriangle, ListTodo, RotateCcw } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/Button";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface TaskWorkspaceErrorProps {
  readonly error: Error & { readonly digest?: string };
  readonly reset: () => void;
}

/** Accessible client ErrorBoundary recovery view with retry action. */
export default function TaskWorkspaceError({ error, reset }: TaskWorkspaceErrorProps) {
  const locale = useUiStore((s) => s.locale);

  return (
    <section
      role="alert"
      className="mx-auto flex min-h-[65vh] max-w-md flex-col items-center justify-center px-6 py-12 text-center"
    >
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full border border-danger/40 bg-danger/10 text-danger">
        <AlertTriangle className="h-6 w-6" aria-hidden="true" />
      </div>

      <h1 className="text-lg font-semibold text-text">
        {t("task.errors.loadFailed", locale)}
      </h1>

      <p className="mt-2 break-words text-xs text-text-muted">
        {error.message || t("common.unknownError", locale)}
      </p>

      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <Button
          variant="primary"
          onClick={reset}
          leftIcon={<RotateCcw className="h-4 w-4" aria-hidden="true" />}
        >
          {t("common.retry", locale)}
        </Button>

        <Link
          href="/tasks"
          className="inline-flex h-9 items-center gap-2 rounded-md border border-border bg-surface px-4 text-sm font-medium text-text hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <ListTodo className="h-4 w-4" aria-hidden="true" />
          <span>{t("nav.tasks", locale)}</span>
        </Link>
      </div>
    </section>
  );
}
