import type { HTMLAttributes, ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export type BannerVariant = "info" | "warning" | "danger" | "success";

export interface BannerProps extends Omit<HTMLAttributes<HTMLDivElement>, "title"> {
  variant?: BannerVariant;
  title?: ReactNode;
  children: ReactNode;
  action?: ReactNode;
  dismissible?: boolean;
  dismissed?: boolean;
  defaultDismissed?: boolean;
  onDismiss?: () => void;
  storageKey?: string;
  dismissLabel?: string;
}

const VARIANT_STYLES: Record<BannerVariant, string> = {
  info: "bg-info/10 border-info/30 text-text",
  warning: "bg-warning/10 border-warning/30 text-text",
  danger: "bg-danger/10 border-danger/30 text-text",
  success: "bg-success/10 border-success/30 text-text",
};

const ICON_COLORS: Record<BannerVariant, string> = {
  info: "text-info",
  warning: "text-warning",
  danger: "text-danger",
  success: "text-success",
};

const VARIANT_ICONS: Record<BannerVariant, ReactNode> = {
  info: <Info className="h-5 w-5" />,
  warning: <AlertTriangle className="h-5 w-5" />,
  danger: <XCircle className="h-5 w-5" />,
  success: <CheckCircle2 className="h-5 w-5" />,
};

function readStoredDismissed(storageKey?: string): boolean {
  if (!storageKey || typeof window === "undefined") return false;
  try {
    return window.localStorage.getItem(storageKey) === "dismissed";
  } catch {
    return false;
  }
}

function writeStoredDismissed(storageKey?: string): void {
  if (!storageKey || typeof window === "undefined") return;
  try {
    window.localStorage.setItem(storageKey, "dismissed");
  } catch {
    // Ignore storage quota or privacy-mode errors
  }
}

/**
 * Full-width system announcement or warning bar with optional persistent dismissal.
 */
export function Banner({
  variant = "info",
  title,
  children,
  action,
  dismissible = true,
  dismissed,
  defaultDismissed,
  onDismiss,
  storageKey,
  dismissLabel = "Dismiss banner",
  className,
  ...rest
}: BannerProps) {
  const [isDismissed, setIsDismissed] = useControllable({
    value: dismissed,
    defaultValue: defaultDismissed ?? readStoredDismissed(storageKey),
    onChange: (next) => {
      if (next) {
        writeStoredDismissed(storageKey);
        onDismiss?.();
      }
    },
  });

  if (isDismissed) return null;

  const role = variant === "danger" || variant === "warning" ? "alert" : "status";

  return (
    <div
      role={role}
      data-variant={variant}
      className={cn(
        "flex w-full items-start gap-3 rounded-lg border px-4 py-3 font-sans text-sm",
        VARIANT_STYLES[variant],
        className,
      )}
      {...rest}
    >
      <span aria-hidden="true" className={cn("mt-0.5 shrink-0", ICON_COLORS[variant])}>
        {VARIANT_ICONS[variant]}
      </span>
      <div className="min-w-0 flex-1">
        {title && <div className="font-semibold leading-5">{title}</div>}
        <div className="text-text-muted leading-5">{children}</div>
      </div>
      {action && <div className="shrink-0 self-center">{action}</div>}
      {dismissible && (
        <button
          type="button"
          aria-label={dismissLabel}
          onClick={() => setIsDismissed(true)}
          className={cn(
            "shrink-0 rounded-md p-1 text-text-muted hover:bg-surface hover:text-text",
            focusRingClass,
          )}
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
