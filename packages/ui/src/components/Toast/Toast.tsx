"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";

export type ToastVariant = "info" | "success" | "warning" | "danger";

export interface ToastOptions {
  id?: string;
  title: ReactNode;
  description?: ReactNode;
  variant?: ToastVariant;
  duration?: number;
}

export interface ToastItem extends Required<Pick<ToastOptions, "id" | "title" | "variant" | "duration">> {
  description?: ReactNode;
}

export interface ToastContextValue {
  toasts: ToastItem[];
  toast: (options: ToastOptions) => string;
  dismiss: (id: string) => void;
  clear: () => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export interface ToastProviderProps {
  children: ReactNode;
  maxVisible?: number;
  defaultDuration?: number;
}

const VARIANT_ICONS: Record<ToastVariant, ReactNode> = {
  info: <Info className="h-4 w-4 text-info shrink-0" aria-hidden="true" />,
  success: <CheckCircle2 className="h-4 w-4 text-success shrink-0" aria-hidden="true" />,
  warning: <AlertTriangle className="h-4 w-4 text-warning shrink-0" aria-hidden="true" />,
  danger: <AlertCircle className="h-4 w-4 text-danger shrink-0" aria-hidden="true" />,
};

export function ToastProvider({
  children,
  maxVisible = 5,
  defaultDuration = 5000,
}: ToastProviderProps) {
  const [queue, setQueue] = useState<ToastItem[]>([]);
  const timersRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());
  const counterRef = useRef(0);

  const dismiss = useCallback((id: string) => {
    const timer = timersRef.current.get(id);
    if (timer !== undefined) {
      clearTimeout(timer);
      timersRef.current.delete(id);
    }
    setQueue((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const clear = useCallback(() => {
    timersRef.current.forEach((timer) => clearTimeout(timer));
    timersRef.current.clear();
    setQueue([]);
  }, []);

  const toast = useCallback(
    (options: ToastOptions): string => {
      counterRef.current += 1;
      const id = options.id ?? `toast-${counterRef.current}`;
      const duration = options.duration ?? defaultDuration;
      const item: ToastItem = {
        id,
        title: options.title,
        description: options.description,
        variant: options.variant ?? "info",
        duration,
      };
      setQueue((prev) => [...prev, item]);
      return id;
    },
    [defaultDuration],
  );

  const visibleToasts = queue.slice(0, maxVisible);

  useEffect(() => {
    for (const item of visibleToasts) {
      if (item.duration > 0 && Number.isFinite(item.duration) && !timersRef.current.has(item.id)) {
        const timer = setTimeout(() => {
          dismiss(item.id);
        }, item.duration);
        timersRef.current.set(item.id, timer);
      }
    }
  }, [visibleToasts, dismiss]);

  useEffect(() => {
    return () => {
      timersRef.current.forEach((timer) => clearTimeout(timer));
      timersRef.current.clear();
    };
  }, []);

  return (
    <ToastContext.Provider value={{ toasts: queue, toast, dismiss, clear }}>
      {children}
      <div
        aria-live="polite"
        aria-relevant="additions removals"
        className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 pointer-events-none"
      >
        {visibleToasts.map((item) => (
          <div
            key={item.id}
            role={item.variant === "danger" ? "alert" : "status"}
            className="pointer-events-auto flex items-start gap-3 rounded-lg border border-border bg-surface-elevated p-3.5 text-sm text-text shadow-popover"
          >
            <span className="mt-0.5">{VARIANT_ICONS[item.variant]}</span>
            <div className="min-w-0 flex-1">
              <div className="font-medium leading-snug">{item.title}</div>
              {item.description && (
                <div className="mt-0.5 text-xs text-text-muted leading-relaxed">
                  {item.description}
                </div>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="Dismiss notification"
              className={cn(
                "shrink-0 rounded-md p-1 text-text-muted hover:bg-surface hover:text-text transition-colors",
                focusRingClass,
              )}
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return ctx;
}
