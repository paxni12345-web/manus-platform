/**
 * Accessible Toast notification primitive re-exported and adapted from @agent/ui.
 */

"use client";

import {
  ToastProvider as UiToastProvider,
  useToast as useUiToast,
  type ToastVariant as UiToastVariant,
} from "@agent/ui";
import { useCallback, type ReactNode } from "react";

export type ToastVariant = "info" | "success" | "warning" | "error";

export interface ToastInput {
  readonly id?: string;
  readonly title: string;
  readonly description?: string;
  readonly variant?: ToastVariant;
  readonly durationMs?: number;
}

export interface ToastItem extends ToastInput {
  readonly id: string;
  readonly variant: ToastVariant;
}

export interface ToastContextValue {
  readonly toasts: readonly ToastItem[];
  readonly toast: (input: ToastInput) => string;
  readonly dismiss: (id: string) => void;
  readonly clear: () => void;
}

export interface ToastProps {
  readonly item: ToastItem;
  readonly onDismiss?: (id: string) => void;
  readonly closeLabel?: string;
  readonly className?: string;
}

/** Single toast card for standalone rendering. */
export function Toast({ item, onDismiss, closeLabel = "Dismiss", className }: ToastProps) {
  return (
    <div
      role="status"
      className={[
        "flex items-start justify-between gap-2 rounded-lg border border-border bg-surface p-3 text-sm text-text shadow-md",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <div>
        <p className="font-medium">{item.title}</p>
        {item.description && <p className="text-xs text-text-muted">{item.description}</p>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={() => onDismiss(item.id)}
          aria-label={closeLabel}
          className="text-xs text-text-muted hover:text-text"
        >
          ×
        </button>
      )}
    </div>
  );
}

/** ToastProvider backed by @agent/ui. */
export function ToastProvider({ children }: { readonly children: ReactNode }) {
  return <UiToastProvider>{children}</UiToastProvider>;
}

/** Hook returning toast dispatcher adapted for @agent/web callers. */
export function useToast(): ToastContextValue {
  const ctx = useUiToast();

  const toast = useCallback(
    (input: ToastInput): string => {
      const mappedVariant: UiToastVariant =
        input.variant === "error" ? "danger" : (input.variant ?? "info");
      return ctx.toast({
        title: input.title,
        description: input.description,
        variant: mappedVariant,
        duration: input.durationMs,
      });
    },
    [ctx],
  );

  const mappedToasts: ToastItem[] = ctx.toasts.map((t) => ({
    id: t.id,
    title: typeof t.title === "string" ? t.title : String(t.title ?? ""),
    description: typeof t.description === "string" ? t.description : undefined,
    variant: t.variant === "danger" ? "error" : t.variant,
  }));

  return {
    toasts: mappedToasts,
    toast,
    dismiss: ctx.dismiss,
    clear: () => {
      for (const item of ctx.toasts) {
        ctx.dismiss(item.id);
      }
    },
  };
}
