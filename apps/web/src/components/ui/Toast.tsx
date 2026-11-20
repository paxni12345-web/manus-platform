/**
 * Accessible Toast notification primitive and ToastProvider context.
 *
 * Purpose: Display transient status, warning, success, and error notifications across the app.
 * Constraints: Zero `any`, ARIA live regions, safe fallback outside provider, < 200 LOC.
 */

"use client";

import { clsx } from "clsx";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { twMerge } from "tailwind-merge";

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

const DEFAULT_DURATION_MS = 5000;

const VARIANT_STYLES: Readonly<Record<ToastVariant, string>> = {
  info: "border-info/40 bg-surface text-text",
  success: "border-success/40 bg-surface text-text",
  warning: "border-warning/40 bg-surface text-text",
  error: "border-danger/50 bg-surface text-text",
};

const VARIANT_ICONS: Readonly<Record<ToastVariant, typeof Info>> = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  error: XCircle,
};

const ICON_COLORS: Readonly<Record<ToastVariant, string>> = {
  info: "text-info",
  success: "text-success",
  warning: "text-warning",
  error: "text-danger",
};

const ToastContext = createContext<ToastContextValue>({
  toasts: [],
  toast: (input) => input.id ?? "toast-noop",
  dismiss: () => undefined,
  clear: () => undefined,
});

export interface ToastProps {
  readonly item: ToastItem;
  readonly onDismiss?: (id: string) => void;
  readonly closeLabel?: string;
  readonly className?: string;
}

/** Single accessible Toast notification card. */
export function Toast({ item, onDismiss, closeLabel = "Dismiss", className }: ToastProps) {
  const Icon = VARIANT_ICONS[item.variant];
  const isAlert = item.variant === "error" || item.variant === "warning";

  return (
    <div
      role={isAlert ? "alert" : "status"}
      aria-live={isAlert ? "assertive" : "polite"}
      className={twMerge(
        clsx(
          "pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg border p-3.5 shadow-popover",
          VARIANT_STYLES[item.variant],
          className,
        ),
      )}
    >
      <Icon className={clsx("mt-0.5 h-4 w-4 shrink-0", ICON_COLORS[item.variant])} aria-hidden="true" />
      <div className="min-w-0 flex-1 space-y-0.5">
        <p className="text-sm font-medium leading-snug">{item.title}</p>
        {item.description && (
          <p className="text-xs text-text-muted leading-relaxed">{item.description}</p>
        )}
      </div>
      {onDismiss && (
        <button
          type="button"
          aria-label={closeLabel}
          onClick={() => onDismiss(item.id)}
          className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-text-muted hover:bg-surface-elevated hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <X className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

/** Application provider managing toast queue, auto-dismiss timers, and viewport stack. */
export function ToastProvider({ children }: { readonly children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const timersRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());
  const seqRef = useRef(0);

  const dismiss = useCallback((id: string) => {
    const timer = timersRef.current.get(id);
    if (timer) {
      clearTimeout(timer);
      timersRef.current.delete(id);
    }
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const clear = useCallback(() => {
    for (const timer of timersRef.current.values()) {
      clearTimeout(timer);
    }
    timersRef.current.clear();
    setToasts([]);
  }, []);

  const toast = useCallback(
    (input: ToastInput): string => {
      seqRef.current += 1;
      const id = input.id ?? `toast-${seqRef.current}`;
      const nextItem: ToastItem = {
        ...input,
        id,
        variant: input.variant ?? "info",
      };
      setToasts((prev) => [...prev.filter((t) => t.id !== id), nextItem]);

      const duration = input.durationMs ?? DEFAULT_DURATION_MS;
      if (duration > 0) {
        const existing = timersRef.current.get(id);
        if (existing) clearTimeout(existing);
        const timer = setTimeout(() => dismiss(id), duration);
        timersRef.current.set(id, timer);
      }
      return id;
    },
    [dismiss],
  );

  useEffect(() => clear, [clear]);

  const contextValue = useMemo<ToastContextValue>(
    () => ({ toasts, toast, dismiss, clear }),
    [toasts, toast, dismiss, clear],
  );

  return (
    <ToastContext.Provider value={contextValue}>
      {children}
      <div
        aria-label="Notifications"
        className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0"
      >
        {toasts.map((item) => (
          <Toast key={item.id} item={item} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

/** Hook returning toast queue controls from ToastProvider. */
export function useToast(): ToastContextValue {
  return useContext(ToastContext);
}
