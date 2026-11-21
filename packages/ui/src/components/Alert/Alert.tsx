import type { HTMLAttributes, ReactNode } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";

export type AlertVariant = "info" | "success" | "warning" | "danger";

export interface AlertProps extends Omit<HTMLAttributes<HTMLDivElement>, "title"> {
  variant?: AlertVariant;
  title?: ReactNode;
  icon?: ReactNode;
  urgent?: boolean;
  dismissible?: boolean;
  onDismiss?: () => void;
}

const VARIANT_CLASSES: Record<AlertVariant, string> = {
  info: "bg-info/10 border-info/30 text-text",
  success: "bg-success/10 border-success/30 text-text",
  warning: "bg-warning/10 border-warning/30 text-text",
  danger: "bg-danger/10 border-danger/30 text-text",
};

const ICON_CLASSES: Record<AlertVariant, string> = {
  info: "text-info",
  success: "text-success",
  warning: "text-warning",
  danger: "text-danger",
};

const DEFAULT_ICONS: Record<AlertVariant, ReactNode> = {
  info: <Info className="h-4 w-4" aria-hidden="true" />,
  success: <CheckCircle2 className="h-4 w-4" aria-hidden="true" />,
  warning: <AlertTriangle className="h-4 w-4" aria-hidden="true" />,
  danger: <AlertCircle className="h-4 w-4" aria-hidden="true" />,
};

export function Alert({
  variant = "info",
  title,
  icon,
  urgent,
  dismissible = false,
  onDismiss,
  role,
  className,
  children,
  ...rest
}: AlertProps) {
  // Use role="alert" only when urgent or danger; otherwise use polite status semantics.
  const resolvedRole = role ?? (urgent || variant === "danger" ? "alert" : "status");

  return (
    <div
      role={resolvedRole}
      className={cn(
        "flex items-start gap-3 rounded-lg border px-4 py-3 text-sm",
        VARIANT_CLASSES[variant],
        className,
      )}
      {...rest}
    >
      <span className={cn("mt-0.5 shrink-0", ICON_CLASSES[variant])}>
        {icon ?? DEFAULT_ICONS[variant]}
      </span>
      <div className="flex-1 min-w-0">
        {title && <div className="font-semibold text-text leading-snug">{title}</div>}
        {children && <div className="text-text-muted leading-relaxed">{children}</div>}
      </div>
      {dismissible && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss alert"
          className={cn(
            "shrink-0 rounded-md p-1 text-text-muted hover:text-text hover:bg-surface-elevated transition-colors",
            focusRingClass,
          )}
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
